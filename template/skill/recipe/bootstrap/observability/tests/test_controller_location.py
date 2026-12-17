import json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/'observability-secrets.py'
class ControllerLocation(unittest.TestCase):
 def test_renamed_checkout_and_preserved_credentials(self):
  with tempfile.TemporaryDirectory() as name:
   root=Path(name);repo=root/'Renamed platform';script=repo/'bootstrap/observability/observability-secrets.py';script.parent.mkdir(parents=True);shutil.copyfile(SCRIPT,script)
   unrelated=root/'other-cwd';unrelated.mkdir();home=root/'other-home';home.mkdir()
   env=dict(os.environ,HOME=str(home),USERPROFILE=str(home))
   path=repo/'.local/observability/credentials.json'
   subprocess.run([sys.executable,str(script)],cwd=unrelated,env=env,check=True,capture_output=True)
   values=json.loads(path.read_text());self.assertEqual(set(values),{'admin_password','operator_password','secret_key'})
   original=path.read_bytes()
   subprocess.run([sys.executable,str(script)],cwd=unrelated,env=env,check=True,capture_output=True)
   self.assertEqual(path.read_bytes(),original);self.assertFalse((home/'nail-soup').exists())
   selected=root/'chosen state/credentials.json'
   result=subprocess.run([sys.executable,str(script),'--path',str(selected)],cwd=unrelated,env=env,check=True,capture_output=True,text=True)
   self.assertTrue(selected.is_file())
   for value in json.loads(selected.read_text()).values():self.assertNotIn(value,result.stdout+result.stderr)
if __name__=='__main__':unittest.main()
