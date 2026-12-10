# Generation providers

The final step (Seedance video generation) is pluggable. The provider is chosen with one variable in `.env`:

```bash
SEEDANCE_PROVIDER=higgsfield   # default
SEEDANCE_PROVIDER=enhancor     # built-in alternative
SEEDANCE_PROVIDER=my_provider  # your own module: my_provider.py next to workflow.py
```

Everything before generation (audio separation, depth, SAM 3 masks, face mesh, review gate, media hosting) and everything after it (original-audio restoration, HD approval) is shared by all providers.

## Built-in providers

| Provider | Module | Keys in `.env` | Notes |
|---|---|---|---|
| Higgsfield (default) | `higgsfield.py` | `HIGGSFIELD_API_KEY` (`KEY_ID:KEY_SECRET`) or `HIGGSFIELD_API_KEY_ID` + `HIGGSFIELD_API_KEY_SECRET` | Polling only, no webhook. Draft at `HIGGSFIELD_DRAFT_RESOLUTION` (480p); HD is a **new billed run** at `HIGGSFIELD_HD_RESOLUTION` (1080p). Keys: [console.higgsfield.ai](https://console.higgsfield.ai) |
| Enhancor | inside `seedance_bridge.py` | `ENHANCOR_API_KEY`, `ENHANCOR_WEBHOOK_URL` (auto via cloudflared) | Requires a webhook; HD completes the accepted draft. See [ENHANCOR-API.md](ENHANCOR-API.md) |

## Adding your own provider

Create `my_provider.py` at the project root (lowercase letters, digits and `_` only) with four functions. `higgsfield.py` is a complete, ~90-line reference implementation.

```python
"""my_provider: Seedance (or any video-edit model) through ACME's API."""
from pathlib import Path
import json
from config import credential, setting

REQUIRED_KEYS = ('ACME_API_KEY',)          # optional: doctor.py checks these

def check_credentials():
    """Raise ValueError if keys are missing. Never print key values."""
    credential('ACME_API_KEY')

def submit(folder, request, status=print):
    """Submit the draft. Return the provider request id.

    `request` is the provider-neutral payload built by seedance_bridge:
      mode         'edit' (image reference) or 'multi_reference' (video identity reference)
      prompt       final prompt text
      videos       [prepared_video_url] or [prepared_video_url, identity_video_url]
      images       character reference image URLs
      duration, aspect_ratio   only for multi_reference
    Must write, in `folder`:
      seedance-request.json   what you sent (used by submit_hd)
      seedance-response.json  with a "requestId" key (used to resume after restart)
      generation.json         {"request_id", "prompt", "video": "seedance-result.mp4", "mode", "provider"}
    """

def wait(folder, request_id, status=print):
    """Poll until done and save the result as folder/'seedance-result.mp4'.
    Raise on failure; raise TimeoutError (do NOT resubmit) if still pending."""

def submit_hd(folder):
    """Start the full-quality version of an approved draft. Return its request id.
    Write folder/'hd'/'response.json' with "requestId" and copy upload.mp4 into folder/'hd'."""
```

Then set `SEEDANCE_PROVIDER=my_provider`, add your keys to `.env` and run `.venv/bin/python doctor.py --require-keys`. The UI shows the configured provider name automatically.

Rules every provider must keep:

- **Never auto-retry a paid request.** Save the request id before anything else can fail; use an idempotency key if the API supports one.
- **Never log or return credentials.**
- Media reaches the provider as public HTTPS URLs from `media_host.py` (Tmpfiles/Catbox). If your provider accepts direct uploads instead, upload inside `submit`.

Add a test in `tests/` that mocks the HTTP calls (see `tests/test_higgsfield.py`).
