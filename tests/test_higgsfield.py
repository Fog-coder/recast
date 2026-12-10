import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch,Mock
import seedance_bridge,higgsfield

def ok(data):
 r=Mock();r.ok=True;r.json.return_value=data;return r

class HiggsfieldTests(unittest.TestCase):
 def setUp(self):
  for target,value in [('seedance_bridge.provider','higgsfield'),('higgsfield.credential','test'),('seedance_bridge.credential','test')]:
   p=patch(target,return_value=value);p.start();self.addCleanup(p.stop)

 def test_image_reference_uses_video_edit_at_draft_resolution(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'audio-manifest.json').write_text('{}')
   with patch('mask_review.require_approved'),patch('seedance_bridge.upload',return_value='https://example.org/media'),patch('audio_workflow.prepare_seedance_video',return_value=p/'seedance-input.mp4'),patch('higgsfield.requests.post',return_value=ok({'request_id':'hf-1','status':'queued'})) as post:
    self.assertEqual(seedance_bridge.submit(p,'Replace one subject','reference.png'),'hf-1')
    self.assertTrue(post.call_args.args[0].endswith('/bytedance/seedance-2.5/video-edit'))
    body=post.call_args.kwargs['json']
    self.assertEqual(body['resolution'],'480p');self.assertEqual(body['video_url'],'https://example.org/media');self.assertEqual(body['image_urls'],['https://example.org/media'])
    self.assertNotIn('duration',body);self.assertNotIn('webhook_url',body)
    self.assertTrue(post.call_args.kwargs['headers']['Authorization'].startswith('Key '))
    self.assertEqual(json.loads((p/'seedance-response.json').read_text())['requestId'],'hf-1')

 def test_video_identity_reference_uses_reference_to_video(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)
   payload={'mode':'multi_reference','prompt':'x','videos':['a','b'],'images':[],'duration':'7','aspect_ratio':'9:16'}
   endpoint,body=higgsfield.convert(payload,'480p')
   self.assertEqual(endpoint,higgsfield.REFERENCE);self.assertEqual(body['video_urls'],['a','b']);self.assertEqual(body['duration'],7);self.assertNotIn('image_urls',body)

 def test_idempotency_key_reused_on_retry(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)
   with patch('higgsfield.requests.post',return_value=ok({'request_id':'a'})) as post:
    higgsfield.post(p,'e',{});higgsfield.post(p,'e',{})
    keys=[c.kwargs['headers']['Idempotency-Key'] for c in post.call_args_list];self.assertEqual(keys[0],keys[1])

 def test_collection_downloads_and_restores(self):
  with tempfile.TemporaryDirectory() as d:
   status=Mock();status.json.return_value={'status':'completed','video':{'url':'https://example.org/r.mp4'}}
   media=Mock();media.content=b'video'
   with patch('higgsfield.requests.get',side_effect=[status,media]),patch('seedance_bridge.finish_preview') as restore:
    seedance_bridge.wait_and_finish(d,'hf-1')
    self.assertEqual((Path(d)/'seedance-result.mp4').read_bytes(),b'video');restore.assert_called_once()

 def test_hd_reruns_same_request_at_1080p_once(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)
   for name in ['upload.mp4','final-preview.mp4']:(p/name).write_bytes(b'test')
   (p/'seedance-request.json').write_text(json.dumps({'endpoint':higgsfield.EDIT,'body':{'prompt':'x','video_url':'u','resolution':'480p'}}))
   with patch('higgsfield.requests.post',return_value=ok({'request_id':'hd-1'})) as post:
    self.assertEqual(seedance_bridge.submit_hd(p),'hd-1')
    self.assertEqual(post.call_args.kwargs['json']['resolution'],'1080p')
    with self.assertRaises(ValueError):seedance_bridge.submit_hd(p)

 def test_combined_key_accepted_and_validated(self):
  with patch('higgsfield.setting',return_value='id:secret'):self.assertEqual(higgsfield.auth_pair(),'id:secret')
  with patch('higgsfield.setting',return_value='nocolon'):
   with self.assertRaises(ValueError):higgsfield.auth_pair()

 def test_failed_generation_raises(self):
  with tempfile.TemporaryDirectory() as d:
   status=Mock();status.json.return_value={'status':'failed','error':'boom'}
   with patch('higgsfield.requests.get',return_value=status):
    with self.assertRaises(RuntimeError):higgsfield.wait(d,'x')
