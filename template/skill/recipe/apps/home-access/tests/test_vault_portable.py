"""Synthetic portable-format, offline custody, safe restore and age interoperability checks."""
import base64
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import vault_portable as portable


def archive():
    record_id = str(uuid.uuid4())
    return dict(format='home-access-secrets', schema=1, archiveId=str(uuid.uuid4()), sourceVaultId=str(uuid.uuid4()),
        createdAt=datetime.now(timezone.utc).isoformat(), profile='handoff', clusterId='synthetic-cluster', records=[{
            'id': record_id, 'revision': 1, 'payload': dict(kind='secret-file', title='Synthetic binary', username='', password='', note='', url='',
                material={'data': base64.b64encode(bytes([0, 255, 13, 10, 1])).decode(), 'name': 'synthetic.key', 'format': 'raw', 'unlockRecordId': None},
                context=None, custodyReference=None)}], offlineRecords=None)


class PortableTests(unittest.TestCase):
    def test_strict_schema_rejects_duplicate_members_unknown_types_and_missing_dependencies(self):
        with self.assertRaises(ValueError):
            portable.loads(b'{"schema":1,"schema":1}')
        document = archive(); document['commands'] = ['execute']
        with self.assertRaises(ValueError): portable.validate(document)
        document = archive(); document['records'][0]['payload']['kind'] = 'future-type'
        with self.assertRaises(ValueError): portable.validate(document)
        document = archive(); document['records'][0]['payload']['material']['unlockRecordId'] = str(uuid.uuid4())
        with self.assertRaises(ValueError): portable.validate(document)

    def test_file_boundaries_encoding_and_cross_cluster_are_validated(self):
        document = archive(); portable.validate(document)
        for invalid in ('../key', '/key', 'a\\key', '..'):
            document['records'][0]['payload']['material']['name'] = invalid
            with self.assertRaises(ValueError): portable.validate(document)
        document = archive(); document['records'][0]['payload']['material']['data'] = base64.b64encode(bytes(65537)).decode()
        with self.assertRaises(ValueError): portable.validate(document)
        document = archive(); document['records'][0]['payload']['context'] = dict(clusterId='wrong-cluster', purpose='test')
        with self.assertRaises(ValueError): portable.validate(document)

    def test_offline_material_is_preserved_in_file_and_never_sent_to_service(self):
        material = archive()['records'][0]
        document = archive()
        document['records'] = [dict(material, payload=dict(material['payload'], kind='offline-reference', material=None,
            custodyReference='Synthetic offline custody'))]
        document['offlineRecords'] = [material]
        document = portable.assemble(dict(document, offlineRecords=None), document)
        self.assertEqual(bytes([0, 255, 13, 10, 1]), portable.record_bytes(document['offlineRecords'][0]))
        online = portable.online(document)
        self.assertIsNone(online['offlineRecords'])
        self.assertIsNone(online['records'][0]['payload']['material'])
        self.assertNotIn(material['payload']['material']['data'], portable.encode(online).decode())

    def test_no_existing_output_is_replaced(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'existing.secrets.age'; path.write_bytes(b'preserved encrypted fixture')
            with self.assertRaises(FileExistsError): portable.private_new(path, b'replacement')
            self.assertEqual(b'preserved encrypted fixture', path.read_bytes())
            self.assertEqual(['existing.secrets.age'], [p.name for p in Path(temporary).iterdir()])

    def test_assembly_resolves_remapped_vault_ids_and_offline_unlocking_dependencies(self):
        source = archive(); key = source['records'][0]
        password = dict(id=str(uuid.uuid4()), revision=1, payload=dict(kind='token', title='Offline unlock', username='',
            password='synthetic offline passphrase', note='', url='', material=None, context=None, custodyReference=None))
        key['payload']['material']['unlockRecordId'] = password['id']
        source['records'] = [dict(record, payload=dict(record['payload'], kind='offline-reference', password='', note='',
            material=None, custodyReference='Synthetic custody ' + record['id'])) for record in (key, password)]
        source['offlineRecords'] = [key, password]
        target = dict(source, sourceVaultId=str(uuid.uuid4()), offlineRecords=None,
            records=[dict(record, id=str(uuid.uuid4())) for record in source['records']])
        assembled = portable.assemble(target, source)
        self.assertEqual(target['records'][0]['id'], assembled['offlineRecords'][0]['id'])
        self.assertEqual(target['records'][1]['id'], assembled['offlineRecords'][0]['payload']['material']['unlockRecordId'])
        self.assertEqual(assembled['offlineRecords'], portable.assemble(assembled, source)['offlineRecords'])
        incompatible = portable.loads(portable.encode(source))
        incompatible['offlineRecords'][1]['payload']['password'] = 'another synthetic value'
        with self.assertRaises(ValueError): portable.assemble(assembled, incompatible)

    @unittest.skipUnless(os.name == 'posix', 'Private-file restore is intentionally Linux/WSL-only.')
    def test_restore_preserves_bytes_permissions_and_never_uses_embedded_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            document = archive(); root = Path(temporary) / 'controller'; record_id = document['records'][0]['id']
            self.assertEqual(1, portable.restore(document, {record_id: 'ssh/selected.key'}, root))
            self.assertEqual(bytes([0, 255, 13, 10, 1]), (root / 'ssh/selected.key').read_bytes())
            self.assertEqual(0o600, (root / 'ssh/selected.key').stat().st_mode & 0o777)
            self.assertEqual(0o700, root.stat().st_mode & 0o777)
            with self.assertRaises(ValueError): portable.restore(document, {record_id: 'key'}, root)
            for name in ('../escape', '/absolute', 'folder/../escape', 'a\\key'):
                with self.assertRaises(ValueError): portable.restore(document, {record_id: name}, Path(temporary) / 'invalid')
                self.assertFalse((Path(temporary) / 'invalid').exists())
            writable = Path(temporary) / 'writable'; writable.mkdir(); writable.chmod(0o777)
            with self.assertRaises(ValueError): portable.restore(document, {record_id: 'key'}, writable / 'unsafe')
            self.assertFalse((writable / 'unsafe').exists())

    def test_ciphertext_requires_passphrase_mode_and_bounded_work_factor(self):
        for header in (b'not age', b'age-encryption.org/v1\n-> X25519 key\nABC\n--- xyz\n',
                       b'age-encryption.org/v1\n-> scrypt ABC 99\nABC\n--- xyz\n'):
            with self.assertRaises(ValueError): portable.password_ciphertext(header)

    def test_unreviewed_age_version_is_refused(self):
        from unittest.mock import patch
        import subprocess
        with patch.object(portable.subprocess, 'run', return_value=subprocess.CompletedProcess(['age'], 0, b'1.1.1\n', b'')):
            with self.assertRaises(portable.PortableError): portable.age_binary()

def reviewed_age_available():
    try:
        portable.age_binary()
        return True
    except (ValueError, OSError):
        return False


@unittest.skipUnless(os.name == 'posix' and reviewed_age_available(), 'Real age interoperability requires Linux/WSL and tools/setup-age.py.')
class AgeInteropTests(unittest.TestCase):
    @staticmethod
    def terminal(code, directory, passphrase=b'Synthetic archive passphrase 9471'):
        import pty
        import re
        import select
        import time
        child, master = pty.fork()
        if child == 0:
            os.chdir(directory)
            os.execl(sys.executable, sys.executable, '-c', code)
        output = b''; sent = 0; deadline = time.monotonic() + 55
        try:
            while time.monotonic() < deadline:
                readable, _, _ = select.select([master], [], [], 0.2)
                if readable:
                    try: data = os.read(master, 8192)
                    except OSError: break
                    if not data: break
                    output += data
                    prompts = len(re.findall(rb'(?:Enter|Confirm) passphrase[^:\r\n]*:', output))
                    while sent < prompts:
                        os.write(master, passphrase + b'\n'); sent += 1
                done, status = os.waitpid(child, os.WNOHANG)
                if done:
                    return os.waitstatus_to_exitcode(status), output
            done, status = os.waitpid(child, os.WNOHANG)
            if not done:
                os.kill(child, 9); os.waitpid(child, 0)
                raise AssertionError('age terminal interaction timed out; no secret output emitted')
            return os.waitstatus_to_exitcode(status), output
        finally:
            os.close(master)

    def test_actual_age_encrypt_decrypt_tamper_and_independent_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            tools = str(Path(portable.__file__).parent)
            document = archive()
            code = ('import sys;sys.path.insert(0,' + repr(tools) + ');import vault_portable as p;from pathlib import Path;'
                    'd=p.loads(' + repr(portable.encode(document)) + ');p.encrypt(d,Path("fixture.secrets.age"));'
                    'r=p.decrypt(Path("fixture.secrets.age"));assert p.encode(r)==p.encode(d);'
                    'p.restore(r,{r["records"][0]["id"]:"ssh/key"},Path("restored"));print("INTEROP_OK")')
            status, output = self.terminal(code, temporary)
            self.assertEqual(0, status, 'age round trip failed; terminal contents withheld')
            self.assertIn(b'INTEROP_OK', output)
            encrypted = (Path(temporary) / 'fixture.secrets.age').read_bytes()
            self.assertNotIn(b'Synthetic binary', encrypted)
            wrong = 'import sys;sys.path.insert(0,' + repr(tools) + ');import vault_portable as p;p.decrypt("fixture.secrets.age")'
            status, _ = self.terminal(wrong, temporary, b'Wrong synthetic archive passphrase 9471')
            self.assertNotEqual(0, status)
            damaged = bytearray(encrypted); damaged[-1] ^= 1
            (Path(temporary) / 'damaged.secrets.age').write_bytes(damaged)
            bad = 'import sys;sys.path.insert(0,' + repr(tools) + ');import vault_portable as p;p.decrypt("damaged.secrets.age")'
            status, _ = self.terminal(bad, temporary)
            self.assertNotEqual(0, status)
            self.assertEqual(bytes([0, 255, 13, 10, 1]), (Path(temporary) / 'restored/ssh/key').read_bytes())


if __name__ == '__main__':
    unittest.main()
