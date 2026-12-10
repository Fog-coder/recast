"""Higgsfield Seedance 2.5 client. Polling only; no webhook or tunnel needed."""
from pathlib import Path
import json,time,uuid,requests
from config import credential,setting

BASE='https://api.higgsfield.ai'
EDIT='bytedance/seedance-2.5/video-edit'
REFERENCE='bytedance/seedance-2.5/reference-to-video'

def auth_pair():
    """'ID:SECRET' from HIGGSFIELD_API_KEY (combined) or from the separate ID and SECRET variables."""
    combined=setting('HIGGSFIELD_API_KEY').strip()
    if combined:
        if ':' not in combined:raise ValueError('HIGGSFIELD_API_KEY must look like KEY_ID:KEY_SECRET (with a colon). Or set HIGGSFIELD_API_KEY_ID and HIGGSFIELD_API_KEY_SECRET.')
        return combined
    return credential('HIGGSFIELD_API_KEY_ID')+':'+credential('HIGGSFIELD_API_KEY_SECRET')

REQUIRED_KEYS=('HIGGSFIELD_API_KEY_ID','HIGGSFIELD_API_KEY_SECRET')

def check_credentials():
    """Provider hook: raise ValueError when keys are missing or malformed. Never print them."""
    auth_pair()

def headers(idempotency=None):
    h={'Authorization':'Key '+auth_pair(),'Content-Type':'application/json'}
    if idempotency:h['Idempotency-Key']=idempotency
    return h

def convert(p,resolution):
    """Translate the Enhancor-shaped request built by seedance_bridge into a Higgsfield body."""
    if p['mode']=='multi_reference':
        body={'prompt':p['prompt'],'video_urls':p['videos'],'duration':int(p['duration']),'aspect_ratio':p['aspect_ratio'],'resolution':resolution}
        if p.get('images'):body['image_urls']=p['images']
        return REFERENCE,body
    body={'prompt':p['prompt'],'video_url':p['videos'][0],'resolution':resolution}
    if p.get('images'):body['image_urls']=p['images']
    return EDIT,body

def post(folder,endpoint,body):
    """Submit once. The idempotency key is saved so a retry after a timeout cannot double-charge."""
    folder=Path(folder);key_file=folder/'higgsfield-idempotency.txt'
    key=key_file.read_text().strip() if key_file.exists() else str(uuid.uuid4());key_file.write_text(key)
    r=requests.post(f'{BASE}/{endpoint}',headers=headers(key),json=body,timeout=90)
    if not r.ok:
        (folder/'submission-error.json').write_text(r.text)
        raise ValueError(f'Higgsfield rejected submission ({r.status_code}): {r.text[:500]}')
    j=r.json();ident=j.get('request_id')
    if not ident:raise ValueError('Higgsfield did not return a request ID.')
    return {**j,'requestId':ident}

def submit(folder,p,status=print):
    folder=Path(folder)
    endpoint,body=convert(p,setting('HIGGSFIELD_DRAFT_RESOLUTION','480p'))
    (folder/'seedance-request.json').write_text(json.dumps({'provider':'higgsfield','endpoint':endpoint,'body':body,'is_draft':True,'mode':p['mode']},indent=2))
    j=post(folder,endpoint,body)
    (folder/'seedance-response.json').write_text(json.dumps(j))
    (folder/'generation.json').write_text(json.dumps({'request_id':j['requestId'],'prompt':p['prompt'],'video':'seedance-result.mp4','mode':p['mode'],'provider':'higgsfield','endpoint':endpoint}))
    status('Seedance draft submitted to Higgsfield: '+j['requestId'])
    return j['requestId']

def submit_hd(folder):
    """No draft-finalize endpoint is documented: re-run the same request at HD. This is a new billed generation."""
    folder=Path(folder)
    if (folder/'hd/response.json').exists():raise ValueError('HD already submitted. Resume its saved request.')
    saved=json.loads((folder/'seedance-request.json').read_text())
    if not (folder/'final-preview.mp4').exists():raise ValueError('A completed draft is required before generating 1080p.')
    body={**saved['body'],'resolution':setting('HIGGSFIELD_HD_RESOLUTION','1080p')}
    hd=folder/'hd';hd.mkdir(exist_ok=True)
    source=hd/'upload.mp4'
    if not source.exists():__import__('shutil').copy2(folder/'upload.mp4',source)
    (hd/'request.json').write_text(json.dumps({'endpoint':saved['endpoint'],'body':body},indent=2))
    j=post(hd,saved['endpoint'],body)
    (hd/'response.json').write_text(json.dumps(j))
    return j['requestId']

def wait(folder,request_id,status=print):
    folder=Path(folder)
    for _ in range(360):
        r=requests.get(f'{BASE}/requests/{request_id}/status',headers=headers(),timeout=30);r.raise_for_status();j=r.json()
        (folder/'provider-status.json').write_text(json.dumps(j,indent=2))
        state=j.get('status')
        if state=='completed':
            url=(j.get('video') or {}).get('url')
            if not isinstance(url,str) or not url.startswith('https://'):raise ValueError('Higgsfield result URL missing.')
            r=requests.get(url,timeout=180);r.raise_for_status();(folder/'seedance-result.mp4').write_bytes(r.content)
            return folder/'seedance-result.mp4'
        if state in ['failed','nsfw','canceled']:raise RuntimeError('Seedance failed: '+str(j.get('error') or state))
        time.sleep(10)
    raise TimeoutError('Seedance is still pending. Request ID saved; do not resubmit automatically.')
