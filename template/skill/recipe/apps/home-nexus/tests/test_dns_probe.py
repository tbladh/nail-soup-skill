import socket
import struct
import unittest
from unittest.mock import patch
import dns_probe


class Socket:
    def __init__(self, flags=0x8180, answer=True, tcp=False):
        self.flags, self.answer, self.tcp = flags, answer, tcp
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def settimeout(self, _): pass
    def connect(self, _): pass
    def send(self, packet): self.make(packet)
    def sendall(self, packet): self.make(packet[2:])
    def make(self, packet):
        reply = packet[:2]+struct.pack('!5H', self.flags, 1, int(self.answer), 0, 0)+packet[12:]
        if self.answer:
            reply += b'\xc0\x0c'+struct.pack('!HHIH', 1, 1, 60, 4)+socket.inet_aton('192.0.2.10')
        self.data = struct.pack('!H', len(reply))+reply if self.tcp else reply
    def recv(self, n):
        # TCP can split headers and bodies into multiple reads.
        count = min(n, 3) if self.tcp else n
        data, self.data = self.data[:count], self.data[count:]
        return data


class DNSProbe(unittest.TestCase):
    def test_compressed_answers_over_udp_and_fragmented_tcp(self):
        for tcp in (False, True):
            with patch.object(dns_probe.socket, 'socket', return_value=Socket(tcp=tcp)):
                self.assertEqual(dns_probe.query('192.0.2.11', tcp=tcp)['answers'], ['192.0.2.10'])

    def test_empty_aaaa_and_nxdomain_keep_response_semantics(self):
        for flags, code in ((0x8180, 0), (0x8183, 3)):
            with patch.object(dns_probe.socket, 'socket', return_value=Socket(flags, False)):
                result = dns_probe.query('192.0.2.11', qtype=28)
                self.assertEqual((result['rcode'], result['answers']), (code, []))

    def test_truncated_reply_is_not_a_healthy_answer(self):
        with patch.object(dns_probe.socket, 'socket', return_value=Socket(0x8380)):
            with self.assertRaises(ValueError): dns_probe.query('192.0.2.11')
        with patch.object(dns_probe, 'query', side_effect=TimeoutError):
            self.assertEqual(dns_probe.checks('192.0.2.11', '192.0.2.10'),
                             {'udp':False, 'tcp':False, 'publicLookup':False})


if __name__ == '__main__': unittest.main()
