"""Portable secret records and private file handling; no cluster or credential-store access."""
import base64
from datetime import datetime, timezone
import json
import os
import platform
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
import uuid

MAX_BYTES = 2 * 1024 * 1024
MAX_ENCRYPTED = 4 * 1024 * 1024
class PortableError(ValueError):
    """An operator-facing error containing no imported values."""


KINDS = {'credential', 'token', 'secure-note', 'key-material', 'secret-file', 'offline-reference'}
NAME = re.compile(r'[A-Za-z0-9._-]{1,100}\Z')


def identifier(value):
    if not isinstance(value, str) or str(uuid.UUID(value)) != value:
        raise PortableError('Invalid record/archive identifier.')
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PortableError('Duplicate JSON member.')
        result[key] = value
    return result


def loads(data):
    if len(data) > MAX_BYTES:
        raise PortableError('Portable document exceeds the size limit.')
    return json.loads(data, object_pairs_hook=unique_object)


def text(value, maximum, required=False):
    if not isinstance(value, str) or len(value) > maximum or required and not value.strip():
        raise PortableError('Invalid typed record field.')


def validate_record(record):
    if not isinstance(record, dict) or set(record) != {'id', 'revision', 'payload'}:
        raise PortableError('Unsupported record schema.')
    identifier(record['id'])
    if type(record['revision']) is not int or record['revision'] < 1:
        raise PortableError('Invalid revision.')
    payload = record['payload']
    if not isinstance(payload, dict) or not {'kind', 'title', 'username', 'password', 'note', 'url'} <= payload.keys() or payload.keys() - {
            'kind', 'title', 'username', 'password', 'note', 'url', 'material', 'context', 'custodyReference'}:
        raise PortableError('Unsupported payload schema.')
    kind = payload['kind']
    if kind not in KINDS:
        raise PortableError('Unsupported record type; update the tool before importing.')
    for field, size in [('title', 160), ('username', 256), ('password', 4096), ('note', 32768), ('url', 2048)]:
        text(payload[field], size, field == 'title')
    if kind != 'credential' and (payload['username'] or payload['url']):
        raise PortableError('Fields do not match type.')
    if kind in {'credential', 'token'}:
        text(payload['password'], 4096, True)
    elif payload['password']:
        raise PortableError('Fields do not match type.')
    if kind == 'secure-note':
        text(payload['note'], 32768, True)
    if kind == 'offline-reference':
        text(payload.get('custodyReference'), 512, True)
        if payload['note']:
            raise PortableError('Offline references cannot contain secret notes.')
    elif payload.get('custodyReference') is not None:
        raise PortableError('Unexpected offline custody reference.')
    context = payload.get('context')
    if context is not None:
        if not isinstance(context, dict) or set(context) != {'clusterId', 'purpose'}:
            raise PortableError('Unsupported context.')
        text(context['clusterId'], 128, True)
        text(context['purpose'], 512)
    material = payload.get('material')
    if kind in {'key-material', 'secret-file'}:
        if not isinstance(material, dict) or not {'data', 'name', 'format'} <= material.keys() or material.keys() - {'data', 'name', 'format', 'unlockRecordId'}:
            raise PortableError('Invalid material schema.')
        text(material['data'], 87384, True)
        data = base64.b64decode(material['data'], validate=True)
        if not 0 < len(data) <= 65536 or base64.b64encode(data).decode() != material['data']:
            raise PortableError('Material is not bounded canonical base64.')
        if not NAME.fullmatch(material['name']) or material['name'] in {'.', '..'} or material['format'] not in {'raw', 'utf8', 'pem', 'openssh', 'der', 'json'}:
            raise PortableError('Invalid material name or format.')
        if material.get('unlockRecordId') is not None:
            identifier(material['unlockRecordId'])
    elif material is not None:
        raise PortableError('Unexpected material payload.')


def validate(document):
    if not isinstance(document, dict) or not {'format', 'schema', 'archiveId', 'sourceVaultId', 'createdAt', 'profile', 'clusterId', 'records'} <= document.keys() or document.keys() - {
            'format', 'schema', 'archiveId', 'sourceVaultId', 'createdAt', 'profile', 'clusterId', 'records', 'offlineRecords'}:
        raise PortableError('Unsupported portable format.')
    if document['format'] != 'home-access-secrets' or type(document['schema']) is not int or document['schema'] != 1 or document['profile'] not in {'transfer', 'handoff'}:
        raise PortableError('Unsupported portable format/profile.')
    identifier(document['archiveId']); identifier(document['sourceVaultId'])
    text(document['clusterId'], 128, True)
    date = datetime.fromisoformat(document['createdAt'].replace('Z', '+00:00'))
    if date.tzinfo is None or date.timestamp() > datetime.now(timezone.utc).timestamp() + 300:
        raise PortableError('Invalid archive timestamp.')
    records = document['records']
    offline = document.get('offlineRecords') or []
    if not isinstance(records, list) or not 1 <= len(records) <= 128 or not isinstance(offline, list) or len(offline) > 128:
        raise PortableError('Invalid record count.')
    for collection in (records, offline):
        seen = set()
        for record in collection:
            validate_record(record)
            if record['id'] in seen:
                raise PortableError('Duplicate record identity.')
            seen.add(record['id'])
            context = record['payload'].get('context')
            if context and context['clusterId'] != document['clusterId']:
                raise PortableError('Mixed cluster selection.')
    by_id = {r['id']: r for r in records}
    for record in offline:
        if record['id'] not in by_id or by_id[record['id']]['payload']['kind'] != 'offline-reference' or record['payload']['kind'] == 'offline-reference':
            raise PortableError('Offline payload lacks its catalogue custody reference.')
    for record in records + offline:
        dependency = (record['payload'].get('material') or {}).get('unlockRecordId')
        if dependency:
            target = next((r for r in offline + records if r['id'] == dependency and r['payload']['kind'] in {'credential', 'token'}), None)
            if target is None:
                raise PortableError('Missing unlocking credential.')
    if len(encode(document)) > MAX_BYTES:
        raise PortableError('Portable document exceeds the size limit.')
    return document


def encode(document):
    return json.dumps(document, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def age(arguments, contents):
    binary = age_binary()
    if arguments == ['--decrypt']:
        password_ciphertext(contents)
    # age obtains passphrases directly from the controlling terminal; stdin carries data.
    # No passphrase arguments/environment variables or plaintext temporary files.
    result = subprocess.run([binary, *arguments], input=contents, stdout=subprocess.PIPE)
    if result.returncode:
        raise PortableError('age failed or was cancelled; no output replaced.')
    if len(result.stdout) > MAX_ENCRYPTED:
        raise PortableError('age output exceeds the size limit.')
    return result.stdout


def age_binary():
    app = Path(__file__).resolve().parents[1]
    pin = json.loads((app / 'tools/age.json').read_text())
    system = platform.system().lower()
    machine = {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(platform.machine().lower())
    local = app / '.local/age' / pin['version'] / (system + '-' + str(machine)) / ('age.exe' if os.name == 'nt' else 'age')
    binary = str(local) if local.is_file() else shutil.which('age')
    if not binary:
        raise PortableError('Run python tools/setup-age.py to install the reviewed age CLI on this controller.')
    result = subprocess.run([binary, '--version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    if result.returncode or result.stdout.decode('ascii', errors='replace').strip().lstrip('v') != pin['version']:
        raise PortableError('age version does not match the reviewed pin; run python tools/setup-age.py.')
    return binary


def password_ciphertext(data):
    header = data[:4096].split(b'\n--- ', 1)[0]
    match = re.fullmatch(rb'age-encryption.org/v1\n-> scrypt [A-Za-z0-9+/]+ ([0-9]+)\n[A-Za-z0-9+/]+', header)
    if not match or not 1 <= int(match[1]) <= 20:
        raise PortableError('Expected a bounded age passphrase-encrypted file.')


def decrypt(path):
    data = read_bounded(path, MAX_ENCRYPTED)
    password_ciphertext(data)
    return validate(loads(age(['--decrypt'], data)))


def read_bounded(path, limit=MAX_BYTES):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise PortableError('Input exceeds the size limit.')
    return data


def private_new(path, data):
    path = Path(path).absolute()
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise PortableError('Choose an existing protected output directory.')
    # Publish a complete fsynced file without overwriting an existing destination.
    fd, temporary = tempfile.mkstemp(prefix='.vault-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        os.unlink(temporary)


def encrypt(document, output):
    plaintext = encode(validate(document))
    print('Bundle passphrase: type and confirm your own, or press Enter at the first prompt to generate and display one immediately. '
          'Save it privately, then enter it to verify the bundle.', flush=True)
    encrypted = age(['--passphrase'], plaintext)
    password_ciphertext(encrypted)
    if age(['--decrypt'], encrypted) != plaintext:
        raise PortableError('Encryption verification failed; no output written.')
    private_new(output, encrypted)


def online(document):
    # Never upload offline-held payloads to the service, including on preview.
    result = dict(document, offlineRecords=None)
    return result


def record_bytes(record):
    payload = record['payload']
    if payload['kind'] == 'offline-reference':
        raise PortableError('Offline payload is not present in this archive.')
    if payload.get('material'):
        return base64.b64decode(payload['material']['data'], validate=True)
    return (payload['note'] if payload['kind'] == 'secure-note' else payload['password']).encode('utf-8')


def restore(document, mapping, destination, allow_offline=False):
    validate(document)
    if os.name != 'posix':
        raise PortableError('Restore secret files under Linux/WSL with owner-only permissions.')
    if not isinstance(mapping, dict) or not mapping:
        raise PortableError('Supply an explicit record-ID to relative-path mapping.')
    records = {r['id']: r for r in document['records']}
    if allow_offline:
        records.update({r['id']: r for r in document.get('offlineRecords') or []})
    writes = []
    paths = set()
    for record_id, name in mapping.items():
        if record_id not in records or not isinstance(name, str):
            raise PortableError('Unknown mapped record.')
        parts = PurePosixPath(name).parts
        if not parts or PurePosixPath(name).is_absolute() or any(not NAME.fullmatch(p) or p in {'.', '..'} for p in parts) or str(PurePosixPath(name)) != name:
            raise PortableError('Restore paths must be explicit safe relative paths.')
        if name in paths:
            raise PortableError('Two records cannot restore to the same path.')
        paths.add(name); writes.append((name, record_bytes(records[record_id])))
    if any(a != b and b.startswith(a + '/') for a in paths for b in paths):
        raise PortableError('Restore paths conflict.')
    root = Path(destination).absolute()
    if root.exists() or root.is_symlink() or root.parent.resolve() != root.parent or not root.parent.is_dir():
        raise PortableError('Restore requires a new directory under an existing non-symlink parent.')
    if root.parent.stat().st_mode & 0o022:
        raise PortableError('Use a protected Linux directory whose parent is not group/world writable.')
    root.mkdir(mode=0o700)
    if root.stat().st_mode & 0o077 or root.stat().st_uid != os.geteuid():
        raise PortableError('This filesystem did not enforce owner-only custody; use Linux controller storage, not a permissive mounted drive.')
    # No commands, credential-store changes, SSH, network calls or automatic fallback.
    # Partial I/O failure leaves a private directory for explicit review; never overwrite/retry in it.
    for name, data in writes:
        target = root.joinpath(*PurePosixPath(name).parts)
        current = root
        for part in PurePosixPath(name).parts[:-1]:
            current = current / part
            current.mkdir(mode=0o700, exist_ok=True)
        private_new(target, data)
    return len(writes)


def assemble(document, supplement):
    """Resolve selected custody references locally, including IDs remapped by vault import."""
    validate(document); validate(supplement)
    if document['clusterId'] != supplement['clusterId']:
        raise PortableError('Offline supplement belongs to another cluster.')
    references = [r for r in document['records'] if r['payload']['kind'] == 'offline-reference']
    source_refs = [r for r in supplement['records'] if r['payload']['kind'] == 'offline-reference']
    payloads = {r['id']: r for r in supplement.get('offlineRecords') or []}
    resolved, remap = {}, {}
    existing = {r['id']: r for r in document.get('offlineRecords') or []}
    for reference in references:
        matches = [r for r in source_refs if r['payload']['custodyReference'] == reference['payload']['custodyReference']]
        if len(matches) != 1 or matches[0]['id'] not in payloads:
            if reference['id'] in existing:
                continue
            raise PortableError('A selected offline reference lacks one unambiguous supplement payload.')
        source_id = matches[0]['id']
        if source_id in remap:
            raise PortableError('Two custody references resolve to the same offline record.')
        remap[source_id] = reference['id']; resolved[reference['id']] = payloads[source_id]
    result = dict(existing)
    for record_id, source in resolved.items():
        payload = dict(source['payload'])
        material = payload.get('material')
        if material and material.get('unlockRecordId'):
            dependency = material['unlockRecordId']
            if dependency not in remap:
                raise PortableError('Offline unlocking dependency must also be selected and resolved.')
            payload['material'] = dict(material, unlockRecordId=remap[dependency])
        item = dict(source, id=record_id, payload=payload)
        if record_id in existing and existing[record_id] != item:
            raise PortableError('Offline holdings conflict; reconcile before assembly.')
        result[record_id] = item
    return validate(dict(document, archiveId=str(uuid.uuid4()), createdAt=datetime.now(timezone.utc).isoformat(), offlineRecords=list(result.values())))
