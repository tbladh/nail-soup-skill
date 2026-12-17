"""Download a signed Ubuntu Pi image and customize its FAT seed offline."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import shutil
import struct
import subprocess
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
PRIVATE=ROOT/'.local/pi-dns'
BASE='https://cdimage.ubuntu.com/ubuntu/releases/26.04.1/release/'
SIGNER='843938DF228D22F7B3742BC0D94AA3F0EFE21092'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def download():
    PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    for name in ('SHA256SUMS','SHA256SUMS.gpg'):
        with urllib.request.urlopen(BASE+name,timeout=60) as response:
            (PRIVATE/name).write_bytes(response.read())
    result=subprocess.run(['gpgv','--status-fd','1','--keyring','/usr/share/keyrings/ubuntu-archive-keyring.gpg',
                           str(PRIVATE/'SHA256SUMS.gpg'),str(PRIVATE/'SHA256SUMS')],capture_output=True,text=True,check=True)
    if '[GNUPG:] VALIDSIG '+SIGNER+' ' not in result.stdout:
        raise ValueError('Unexpected image-checksum signing key')
    choices={line.split()[1].lstrip('*'):line.split()[0] for line in (PRIVATE/'SHA256SUMS').read_text().splitlines()}
    name=next(n for n in ('ubuntu-26.04.1-preinstalled-server-arm64+raspi.img.xz','ubuntu-26.04-preinstalled-server-arm64+raspi.img.xz') if n in choices)
    target=PRIVATE/name
    if not target.exists() or sha(target)!=choices[name]:
        temporary=target.with_suffix('.download')
        with urllib.request.urlopen(BASE+name,timeout=120) as response, temporary.open('wb') as stream:
            shutil.copyfileobj(response,stream,1024*1024)
        if sha(temporary)!=choices[name]:raise ValueError('Image checksum mismatch')
        temporary.replace(target)
    (PRIVATE/'download-receipt.json').write_text(json.dumps({'url':BASE+name,'file':name,'sha256':choices[name],'signer':SIGNER,'verified':True},indent=2)+'\n')
    print('Official image checksum and Ubuntu signing key verified.',flush=True)


def build():
    import yaml
    receipt=json.loads((PRIVATE/'download-receipt.json').read_text())
    source=PRIVATE/receipt['file']
    if sha(source)!=receipt['sha256']:raise ValueError('Downloaded image changed')
    target=PRIVATE/'prepared.img'
    with lzma.open(source,'rb') as compressed, target.open('wb') as stream:
        target.chmod(0o600)
        shutil.copyfileobj(compressed,stream,4*1024*1024)
    with target.open('rb') as stream:
        mbr=stream.read(512)
    if mbr[510:512]!=b'\x55\xaa':raise ValueError('Unexpected image partition table')
    first=mbr[446:462]
    offset=struct.unpack_from('<I',first,8)[0]*512
    if first[4] not in (0x0b,0x0c,0x0e):raise ValueError('First partition is not FAT')
    drive=str(target)+'@@'+str(offset)
    for name in ('user-data','network-config','meta-data'):
        data=(PRIVATE/'seed'/name).read_bytes()
        subprocess.run(['mcopy','-o','-i',drive,str(PRIVATE/'seed'/name),'::'+name],check=True)
        check=subprocess.check_output(['mtype','-i',drive,'::'+name])
        if check!=data:raise ValueError('Customized seed read-back differs')
        yaml.safe_load(check)
    # The uncompressed image now contains credentials; keep it private.
    output={'source':receipt['url'],'sourceSha256':receipt['sha256'],'imageSha256':sha(target),
            'imageBytes':target.stat().st_size,'bootPartitionOffset':offset,'seedReadbackVerified':True,
            'purpose':'Headless Wi-Fi and pinned bootstrap SSH only; DNS deferred'}
    (PRIVATE/'image-receipt.json').write_text(json.dumps(output,indent=2)+'\n')
    print('Customized image built; all three cloud-init files verified by read-back.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['download','build'])
    args=parser.parse_args()
    download() if args.command=='download' else build()
