"""Synthetic installation-media checks. Never boot an installer or access real disks/networks."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from installer_network import inspect_media,validate_wifi,wifi_network
spec=importlib.util.spec_from_file_location('installer_builder',HERE/'build-installer.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
spec=importlib.util.spec_from_file_location('installer_prepare',HERE/'prepare-install.py')
prepare=importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)


def seed():return dict(schema=1,ssid='Synthetic WiFi # å',password='Synthetic-only password 9471',auth='psk',hidden=False)
def settings():return builder.build_config(None,'ssh-ed25519 synthetic-public-key','synthetic-password-hash','us','Etc/UTC')


class InstallerTests(unittest.TestCase):
    def test_existing_media_wifi_assessment_checks_format_without_leaking_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(inspect_media(root)['wifi_seed'], 'unverified')
            (root / 'casper').mkdir()
            self.assertEqual(inspect_media(root)['wifi_seed'], 'absent')
            payload = dict(seed(), auth='sae', hidden=True)
            seed_file = root / 'nail-soup-wifi.json'
            seed_file.write_text(json.dumps(payload), encoding='utf-8')
            inspection = inspect_media(root)
            self.assertEqual(inspection, {'wifi_seed': 'present', 'credential_currency': 'unverified',
                                          'wifi_auth': 'sae', 'hidden': True})
            self.assertNotIn(payload['ssid'], str(inspection))
            self.assertNotIn(payload['password'], str(inspection))
            seed_file.write_text(json.dumps(dict(payload, password='')), encoding='utf-8')
            self.assertEqual(inspect_media(root)['wifi_seed'], 'unverified')

    def test_seed_validation_preserves_special_characters_without_echoing_invalid_secrets(self):
        value=seed();self.assertEqual(value,validate_wifi(value))
        for field,bad in [('ssid','x'*33),('ssid','a\nb'),('password','short'),('password','wrong\nsecret'),('auth','eap')]:
            invalid=dict(value,**{field:bad})
            with self.assertRaises(ValueError) as error:validate_wifi(invalid)
            self.assertNotIn(bad,str(error.exception))
        validate_wifi(dict(value,password='a'*64))
        with self.assertRaises(ValueError):validate_wifi(dict(value,password='a'*64,auth='sae'))

    def test_observed_interface_names_are_used_instead_of_assuming_wlan0(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'wlp0s20f3/wireless').mkdir(parents=True);(root/'wlx123/phy80211').mkdir(parents=True);(root/'eth0').mkdir()
            config=wifi_network(dict(seed(),auth='sae',hidden=True),root)
            self.assertEqual({'wlp0s20f3','wlx123'},set(config['wifis']))
            for entry in config['wifis'].values():
                self.assertEqual('sae',entry['access-points'][seed()['ssid']]['auth']['key-management'])
                self.assertTrue(entry['access-points'][seed()['ssid']]['hidden'])
                self.assertTrue(entry['dhcp4'])

    def test_missing_wifi_and_unsafe_disk_targets_fail_before_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'No wireless interface'):wifi_network(seed(),Path(temporary))
        disks=[dict(path='/dev/installer',type='disk',size=999,ro=False,rm=False,rota=False,tran='sata'),
               dict(path='/dev/usb',type='disk',size=9999,ro=False,rm=False,rota=False,tran='usb'),
               dict(path='/dev/ssd',type='disk',size=500,ro=False,rm=False,rota=False,tran='nvme'),
               dict(path='/dev/hdd',type='disk',size=1000,ro=False,rm=False,rota=True,tran='sata')]
        self.assertEqual('/dev/ssd',prepare.select_disk(disks,{'/dev/installer'}))
        with self.assertRaises(SystemExit):prepare.select_disk(disks[:2],{'/dev/installer'})
        self.assertEqual('/dev/ssd',prepare.select_serial(disks,{'/dev/installer'},'approved-ssd',lambda path:{'ID_SERIAL':'approved-ssd' if path=='/dev/ssd' else 'other'}))
        with self.assertRaises(SystemExit):prepare.select_serial(disks,{'/dev/installer'},'usb-serial',lambda path:{'ID_SERIAL':'other'})

    def test_authoring_failure_does_not_publish_or_print_credentials_and_cleans_staging(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);output=root/'synthetic.iso'
            def fake(command,**kwargs):
                if '-extract' in command:
                    grub=Path(command[command.index('-extract')+2]);grub.write_text('menuentry "Try or Install Ubuntu Server" {\nlinux  /casper/vmlinuz  ---\n}\ngrub_platform\n')
                    Path(command[-1]).write_text('')
                    return subprocess.CompletedProcess(command,0)
                return subprocess.CompletedProcess(command,1,stdout=seed()['password'].encode(),stderr=seed()['ssid'].encode())
            with patch.object(builder.subprocess,'run',side_effect=fake):
                with self.assertRaises(ValueError) as error:builder.write_installer_iso(root/'base.iso',output,settings(),seed())
            self.assertNotIn(seed()['password'],str(error.exception));self.assertNotIn(seed()['ssid'],str(error.exception))
            self.assertFalse(output.exists());self.assertEqual([],list(root.glob('.home-node-*')))

    @unittest.skipUnless(os.name=='posix' and shutil.which('netplan'),'Netplan validation runs on Linux/WSL.')
    def test_generated_psk_and_sae_networks_pass_native_netplan_validation(self):
        for auth in ('psk','sae'):
            with tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);interfaces=root/'interfaces';(interfaces/'wlp0s20f3/wireless').mkdir(parents=True)
                config=root/'etc/netplan';config.mkdir(parents=True)
                path=config/'wifi.yaml';path.write_text(json.dumps({'network':wifi_network(dict(seed(),auth=auth,hidden=True),interfaces)}));path.chmod(0o600)
                result=subprocess.run(['netplan','generate','--root-dir',str(root)],capture_output=True)
                self.assertEqual(0,result.returncode,'Native Netplan validation failed; output withheld to avoid seed leakage.')

    @unittest.skipUnless(os.name=='posix','Network/log permissions are verified on Linux.')
    def test_installed_credentials_and_installer_log_directories_are_private(self):
        spec=importlib.util.spec_from_file_location('installer_finalize',HERE/'finalize-install.py')
        finalize=importlib.util.module_from_spec(spec);spec.loader.exec_module(finalize)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);network=root/'target/etc/netplan';network.mkdir(parents=True)
            path=network/'wifi.yaml';path.write_text('synthetic private configuration');path.chmod(0o644)
            finalize.protect_network_files(root/'target',root/'live-logs')
            self.assertEqual(0o600,path.stat().st_mode&0o777)
            self.assertEqual('synthetic private configuration',path.read_text())
            self.assertEqual(0o700,(root/'live-logs').stat().st_mode&0o777)
            self.assertEqual(0o700,(root/'target/var/log/installer').stat().st_mode&0o777)


@unittest.skipUnless(shutil.which('xorriso'),'ISO integration needs xorriso; no real Ubuntu ISO or hardware required.')
class IsoTests(unittest.TestCase):
    def test_real_iso_contains_private_wifi_seed_default_entry_and_consistent_checksums(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);tree=root/'tree';(tree/'boot/grub').mkdir(parents=True)
            (tree/'boot/grub/grub.cfg').write_text('set default=0\nmenuentry "Try or Install Ubuntu Server" {\nlinux  /casper/vmlinuz  ---\n}\ngrub_platform\n')
            (tree/'md5sum.txt').write_text('0000  ./boot/grub/grub.cfg\n')
            base=root/'fixture.iso'
            subprocess.run(['xorriso','-as','mkisofs','-o',str(base),str(tree)],check=True,capture_output=True)
            for seeded in (False,True):
                output=root/('seeded.iso' if seeded else 'manual.iso');original=settings();before=copy.deepcopy(original)
                builder.write_installer_iso(base,output,original,seed() if seeded else None)
                self.assertEqual(before,original)
                self.assertEqual(0o600,output.stat().st_mode&0o777)
                extracted=root/('seeded' if seeded else 'manual')
                subprocess.run(['xorriso','-osirrox','on','-indev',str(output),'-extract','/',str(extracted)],check=True,capture_output=True)
                grub=(extracted/'boot/grub/grub.cfg').read_text();wifi=json.loads((extracted/'autoinstall-wifi.yaml').read_text())['autoinstall']
                if seeded:
                    self.assertIn('set default=nail-soup-wifi',grub)
                    self.assertNotIn('interactive-sections',wifi);self.assertIn('--wifi-seed',wifi['early-commands'][0])
                    self.assertEqual(seed(),json.loads((extracted/'nail-soup-wifi.json').read_text()))
                    self.assertIn('network',json.loads((extracted/'autoinstall-wifi-manual.yaml').read_text())['autoinstall']['interactive-sections'])
                else:
                    self.assertIn('network',wifi['interactive-sections']);self.assertFalse((extracted/'nail-soup-wifi.json').exists())
                self.assertIn('wpasupplicant',wifi['packages'])
                for line in (extracted/'md5sum.txt').read_text().splitlines():
                    checksum,name=line.split('  ',1);self.assertEqual(checksum,hashlib.md5((extracted/name).read_bytes()).hexdigest())
                with self.assertRaises(FileExistsError):builder.write_installer_iso(base,output,settings(),seed() if seeded else None)
                self.assertEqual([],list(root.glob('.home-node-*')))


if __name__=='__main__':unittest.main()
