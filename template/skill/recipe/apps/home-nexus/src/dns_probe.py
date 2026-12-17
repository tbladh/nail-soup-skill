"""Bounded DNS A/AAAA observations for explicitly configured LAN resolvers."""
import os
import socket
import struct


def query(address,domain='demo.apps.home.arpa',tcp=False,qtype=1):
    ident=os.urandom(2)
    name=b''.join(bytes([len(p)])+p.encode('ascii') for p in domain.split('.'))+b'\0'
    packet=ident+struct.pack('!5H',0x100,1,0,0,0)+name+struct.pack('!HH',qtype,1)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as sock:
        sock.settimeout(3);sock.connect((address,53))
        if tcp:
            sock.sendall(struct.pack('!H',len(packet))+packet)
            def receive(n):
                result=b''
                while len(result)<n:
                    part=sock.recv(n-len(result))
                    if not part:raise OSError('Truncated DNS response')
                    result+=part
                return result
            data=receive(struct.unpack('!H',receive(2))[0])
        else:
            sock.send(packet);data=sock.recv(4096)
    if len(data)<12 or data[:2]!=ident:raise ValueError('Invalid DNS response')
    _,flags,qd,an,_,_=struct.unpack_from('!6H',data)
    if not flags&0x8000 or flags&0x0200:raise ValueError('Missing or truncated DNS answer')
    pos=12
    def skip(offset):
        while True:
            n=data[offset];offset+=1
            if not n:return offset
            if n&0xc0==0xc0:return offset+1
            offset+=n
    for _ in range(qd):pos=skip(pos)+4
    addresses=[]
    for _ in range(an):
        pos=skip(pos);kind,cls,ttl,length=struct.unpack_from('!HHIH',data,pos);pos+=10
        if kind==1 and cls==1 and length==4:addresses.append(socket.inet_ntoa(data[pos:pos+4]))
        pos+=length
    return {'rcode':flags&15,'answers':addresses,'answerCount':an}


def checks(address,expected,probe_domain='demo.apps.home.arpa'):
    result={}
    for label,domain,tcp in [('udp',probe_domain,False),('tcp',probe_domain,True),('publicLookup','example.com',False)]:
        try:
            response=query(address,domain,tcp)
            result[label]=response['rcode']==0 and (expected in response['answers'] if label!='publicLookup' else bool(response['answers']))
        except (OSError,ValueError,IndexError,struct.error):result[label]=False
    return result
