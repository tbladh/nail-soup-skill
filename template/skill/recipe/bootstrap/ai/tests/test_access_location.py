"""The Windows bridge must treat a chosen WSL file path as data, not shell code."""
import contextlib,io,json,runpy,sys,types,unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT=Path(__file__).resolve().parents[1]/'ai-access.py'
sys.path.insert(0,str(SCRIPT.parents[1]/'controller'))
class AccessLocation(unittest.TestCase):
 def test_explicit_credential_path_is_passed_without_a_shell_or_value_output(self):
  stored=[]
  class Vault:
   def get_password(self,service,label):return None
   def set_password(self,service,label,value):stored.append((service,label,value))
  module=types.ModuleType('keyring.backends.Windows');module.WinVaultKeyring=Vault
  values=dict(chat_password='synthetic-chat',coding_api_key='synthetic-api',litellm_ui_password='synthetic-admin')
  result=types.SimpleNamespace(stdout=json.dumps(values).encode())
  path='/tmp/Renamed platform/$(not-a-command).json';output=io.StringIO()
  with patch.dict(sys.modules,{'keyring.backends.Windows':module}),patch.object(sys,'platform','win32'),patch.object(sys,'argv',[str(SCRIPT),'--site','birch','--origin','https://llm.apps.birch.test','--account','coding-client','--credential','coding','--install-from-controller','--controller-credentials',path,'--distribution','SelectedDistro']),patch('subprocess.run',return_value=result) as run,contextlib.redirect_stdout(output):
   with patch('controller_secrets.site_identity',return_value=dict(siteName='birch',credentialNamespace='a'*32)):
    runpy.run_path(str(SCRIPT),run_name='__main__')
  self.assertEqual(run.call_args.args[0],['wsl','-d','SelectedDistro','--','cat','--',path])
  self.assertEqual(len(stored),1)
  self.assertEqual(stored[0][2], values["coding_api_key"])
  for value in values.values():self.assertNotIn(value,output.getvalue())
if __name__=='__main__':unittest.main()
