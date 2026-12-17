import unittest
import go_buildinfo as g


def encoded(value):
    n=len(value);prefix=bytearray()
    while n>=128:prefix.append((n&127)|128);n>>=7
    prefix.append(n)
    return bytes(prefix)+value


def binary(text):
    return b'\x7fELF'+b'\0'*12+g.MAGIC+bytes([8,2])+b'\0'*16+encoded(b'go1.27.4')+encoded(b'x'*16+text+b'y'*16)


class BuildMetadata(unittest.TestCase):
    def test_reads_toolchain_and_replaced_module_without_build_settings(self):
        data=b'path\texample/main\nmod\texample/main\tv1.0.0\n'+b'dep\tgolang.org/x/oauth2\tv0.22.0\th1:example\n=>\tgolang.org/x/oauth2\tv0.30.0\th1:replacement\nbuild\t-secret=no-output\n'
        result=g.parse(binary(data))
        self.assertEqual(result['goVersion'],'go1.27.4')
        self.assertEqual(result['modules']['golang.org/x/oauth2'],'v0.30.0')
        self.assertTrue(result['modulesComplete'])
        self.assertNotIn('secret',str(result))

    def test_corrupt_or_pointer_based_metadata_remains_unknown(self):
        for data in (b'not-an-executable',binary(b'mod\tx\tv1.0.0\n')[:-5],g.MAGIC+bytes([8,0])+b'\0'*64):
            with self.assertRaises(ValueError):g.parse(data)

    def test_unversioned_replacement_is_not_complete_evidence(self):
        result=g.parse(binary(b'mod\tx\tv1.0.0\ndep\texample/dep\tv1.0.0\n=>\t../local\t(devel)\n'))
        self.assertFalse(result['modulesComplete'])


if __name__=='__main__':unittest.main()
