"""Read modern Go inline build metadata without executing the inspected binary.

Format reference: go.dev/src/debug/buildinfo/buildinfo.go. Unsupported formats
remain unavailable. Only public toolchain/module data is returned, never settings.
"""
import hashlib
import json
import mmap
from pathlib import Path
import re
import subprocess

MAGIC=b'\xff Go buildinf:'


def parse(data):
    def string(pos):
        value=0
        for shift in range(0,70,7):
            byte=data[pos];pos+=1;value|=(byte&127)<<shift
            if byte<128:break
        else:raise ValueError('Invalid Go string length')
        if value>1024*1024 or pos+value>len(data):raise ValueError('Truncated Go metadata')
        return data[pos:pos+value],pos+value
    found=[];start=0
    while True:
        pos=data.find(MAGIC,start)
        if pos<0:break
        start=pos+len(MAGIC)
        if pos%16 or pos+32>len(data) or not data[pos+15]&2:continue
        try:
            go,nextpos=string(pos+32);raw,_=string(nextpos)
            if not re.fullmatch(rb'go\d+\.\d+(?:\.\d+)?',go):continue
            if len(raw)<33 or raw[-17]!=10:continue
            text=raw[16:-16].decode('utf-8');modules={};last=None;complete=True
            for line in text.splitlines():
                parts=line.split('\t')
                if parts[0] in ('mod','dep'):
                    if len(parts)<3:complete=False;continue
                    last=parts[1];modules[last]=parts[2]
                elif parts[0]=='=>':
                    if not last or len(parts)<3:complete=False;continue
                    modules[last]=parts[2]
                    if parts[1]!=last:modules[last]='(replaced by another module)';complete=False
                    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:[-+][\w.-]+)?',parts[2]):complete=False
            if not modules:continue
            found.append({'goVersion':go.decode(),'modules':modules,'modulesComplete':complete,
                          'method':'Read inline Go build info from the actual executable; binary not executed'})
        except (ValueError,IndexError,UnicodeError):continue
    if len(found)!=1:raise ValueError('Go build metadata unavailable or ambiguous')
    return found[0]


def read(path):
    path=Path(path)
    if not 32<=path.stat().st_size<=512*1024*1024:raise ValueError('Unexpected executable size')
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
        with mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as data:result=parse(data)
    return {**result,'binarySha256':digest}


def infrastructure_builds():
    """Fixed Traefik/Tempo container inventory only; never raw pod specs, env or logs."""
    binary=Path('/usr/local/bin/k3s')
    if not binary.exists():return []
    try:
        result=subprocess.run([str(binary),'crictl','ps','-o','json'],capture_output=True,text=True,timeout=10,check=True)
        containers=json.loads(result.stdout).get('containers',[])
    except (OSError,ValueError,subprocess.SubprocessError):return []
    builds=[]
    for container in containers:
        labels=container.get('labels',{});cid=container.get('id','')
        pair=(labels.get('io.kubernetes.pod.namespace'),labels.get('io.kubernetes.container.name'))
        component={('kube-system','traefik'):'traefik',('home-observability','tempo'):'tempo'}.get(pair)
        if not component:continue
        if not re.fullmatch('[a-f0-9]{64}',cid):continue
        root=Path('/run/k3s/containerd/io.containerd.runtime.v2.task/k8s.io')/cid/'rootfs'
        try:
            path=next(p for p in (root/('usr/local/bin/'+component),root/component,root/('usr/bin/'+component)) if p.is_file())
            os_id=None
            try:
                os_id=next((line.split('=',1)[1].strip().strip(chr(34)) for line in (root/'etc/os-release').read_text().splitlines() if line.startswith('ID=')),None)
            except OSError:pass
            image_ids=[container.get('imageRef','')]
            if re.fullmatch(r'sha256:[a-f0-9]{64}',image_ids[0]):
                try:
                    inspected=json.loads(subprocess.check_output([str(binary),'crictl','inspecti',image_ids[0]],text=True,timeout=10))
                    image_ids+=inspected.get('status',{}).get('repoDigests',[])
                except (OSError,ValueError,subprocess.SubprocessError):pass
            builds.append({**read(path),'component':component,'imageOsId':os_id,'pod':labels.get('io.kubernetes.pod.name'),
                           'namespace':pair[0],'imageID':container.get('imageRef'),'imageIDs':image_ids})
        except (OSError,ValueError,StopIteration):continue
    return builds
