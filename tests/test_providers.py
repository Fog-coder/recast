import unittest,tempfile,sys,types
from pathlib import Path
from unittest.mock import patch
import seedance_bridge

class ProviderPluginTests(unittest.TestCase):
 def install(self,name,**functions):
  module=types.ModuleType(name)
  for key,value in functions.items():setattr(module,key,value)
  sys.modules[name]=module;self.addCleanup(sys.modules.pop,name,None)
  return module

 def test_enhancor_uses_builtin_path(self):
  with patch('seedance_bridge.provider',return_value='enhancor'):self.assertIsNone(seedance_bridge.plugin())

 def test_custom_module_is_dispatched(self):
  calls=[]
  self.install('acme_video',check_credentials=lambda:calls.append('check'),submit=lambda f,p,s:'acme-1',wait=lambda f,r,s:calls.append(('wait',r)),submit_hd=lambda f:'acme-hd')
  with tempfile.TemporaryDirectory() as d,patch('seedance_bridge.provider',return_value='acme_video'),patch('seedance_bridge.finish_preview') as restore:
   self.assertEqual(seedance_bridge.submit_hd(d),'acme-hd')
   seedance_bridge.wait_and_finish(d,'acme-1')
   self.assertIn(('wait','acme-1'),calls);restore.assert_called_once()

 def test_incomplete_module_rejected(self):
  self.install('half_provider',submit=lambda f,p,s:'x')
  with patch('seedance_bridge.provider',return_value='half_provider'):
   with self.assertRaisesRegex(ValueError,'missing'):seedance_bridge.plugin()

 def test_unknown_or_unsafe_names_rejected(self):
  for name in ['does_not_exist_provider','../evil','os.path']:
   with patch('seedance_bridge.provider',return_value=name):
    with self.assertRaises(ValueError):seedance_bridge.plugin()

if __name__=='__main__':unittest.main()
