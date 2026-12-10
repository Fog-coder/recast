<h1 align="center">Recast</h1>
<p align="center">Video subject replacement workflow</p>
<p align="center"><b>Your scene. New characters.</b></p>
<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#choose-your-generation-provider">Providers</a> ·
  <a href="docs/SETUP-AGENT.md">Agent setup</a> ·
  <a href="LICENSE">MIT license</a>
</p>

A local web UI and agent-friendly CLI that replaces the people in a video with your own characters while keeping the scene, the camera motion and the **original soundtrack**.

It prepares a guidance video (colored depth + SAM 3 masks, a face mesh, or both), makes you review it, sends it to a Seedance video model as a cheap **draft**, and only after your explicit approval renders the **1080p** version. The final file always carries the untouched original audio, never the generated one.

![The local UI: upload a clip and pick a preparation mode](docs/images/ui-upload.png)

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Choose your generation provider](#choose-your-generation-provider)
- [Configuration reference](#configuration-reference)
- [Example run](#example-run)
- [Using it with a coding agent](#using-it-with-a-coding-agent)
- [CLI and recovery](#cli-and-recovery)
- [Privacy, cost and responsible use](#privacy-cost-and-responsible-use)
- [Project layout](#project-layout)
- [License](#license)

## How it works

```
source clip ──► audio: extract ─► Demucs (vocals / music) ─► vocals +3 semitones (Rubber Band)
            │
            └─► video: normalize to 24 fps, ≤960 px ─► one of three preparation modes
                     • Advanced     colored depth + SAM 3 subject masks
                     • Fast         MediaPipe face mesh on the original video (no depth, no SAM)
                     • Advanced+    depth/SAM composite + face mesh overlay
                                              │
                    mandatory human review (approval bound to file hashes)
                                              │
                    guidance video with embedded pitched vocals + your character reference(s)
                                              │
                    Seedance draft  ─► you approve ─► 1080p  (provider of your choice)
                                              │
                    original source audio restored byte-for-byte ─► final MP4
```

| Mode | Remote calls before generation | Best for |
|---|---|---|
| **Fast · Face mesh** | Demucs only (or none with local Demucs) | One centered speaker, quick tests |
| **Advanced · Depth + SAM** | Demucs, depth model, SAM 3 (Replicate) | Whole-body replacement, multiple people |
| **Advanced + Face mesh** | Same as Advanced | Whole body plus precise lip/expression guidance |

## Quick start

Tested on macOS (Apple Silicon) and Linux. Windows users: use WSL2.

**1. Install the system tools**

```bash
# macOS
brew install python@3.12 rubberband cloudflared
# Ubuntu / Debian / WSL
sudo apt install python3 python3-venv rubberband-cli
```

Python 3.12+ is required. `cloudflared` is only needed for the Enhancor provider (see below).

**2. Install the app**

```bash
git clone https://github.com/Fog-coder/recast.git
cd recast
bash setup.sh                 # creates .venv, installs requirements, creates a blank .env
bash setup-face-mesh.sh       # optional: enables both face-mesh modes (needs python3.12)
bash setup-demucs.sh          # optional: run vocal separation locally instead of on Replicate
```

**3. Add your own keys to `.env`** (never commit this file; it is git-ignored)

```bash
SEEDANCE_PROVIDER=higgsfield
HIGGSFIELD_API_KEY=your_key_id:your_key_secret
REPLICATE_API_TOKEN=            # needed for depth/SAM, and for Demucs unless run locally
```

**4. Run it**

```bash
bash start.command            # or: PORT=8771 bash start.command
```

Open **http://127.0.0.1:8770**, then check readiness in another terminal:

```bash
.venv/bin/python doctor.py --require-keys --mesh
```

`doctor.py` never prints key values and never makes paid calls. Exit code 2 means the UI works but generation is still waiting for keys.

## Choose your generation provider

**This repository ships configured for [Higgsfield](https://higgsfield.ai)**, the API I use for Seedance generation. You don't have to use it: the generation step is a small plug-in, and the rest of the pipeline doesn't care which provider renders the video.

| `SEEDANCE_PROVIDER` | What you need | Notes |
|---|---|---|
| `higgsfield` (default) | `HIGGSFIELD_API_KEY` from [console.higgsfield.ai](https://console.higgsfield.ai) | Polling only, no webhook. The draft runs at 480p; 1080p is a second, separately billed run of the same request. |
| `enhancor` | `ENHANCOR_API_KEY` from [Enhancor](https://app.enhancor.ai/api-dashboard) | Needs a webhook: `start.command` opens a callback-only Cloudflare Quick Tunnel automatically, or set `ENHANCOR_WEBHOOK_URL`. 1080p completes the accepted draft. |
| `your_module` | Whatever your API needs | Drop `your_module.py` next to `workflow.py` with four functions (`check_credentials`, `submit`, `wait`, `submit_hd`). |

Switching is one line in `.env`. The UI shows which provider is active:

![The draft step shows the configured provider](docs/images/ui-draft.png)

To connect another API (fal, Replicate, Runway, your own server…), follow **[docs/PROVIDERS.md](docs/PROVIDERS.md)**: it documents the provider-neutral request you receive, the files you must save so jobs can resume after a restart, and the rule that paid requests are never retried automatically. `higgsfield.py` is a complete reference implementation in about 90 lines.

The preprocessing models are also replaceable: depth can run on Replicate (`lucataco/depth-anything-video`, default; `chenxwh/depth-any-video`) or on a Hugging Face Space, and Demucs can run locally. See [docs/MODELS.md](docs/MODELS.md).

## Configuration reference

All settings live in `.env` (copied from [`.env.example`](.env.example)). Real environment variables take precedence.

| Variable | Default | Purpose |
|---|---|---|
| `SEEDANCE_PROVIDER` | `higgsfield` | Generation provider module |
| `HIGGSFIELD_API_KEY` | | `KEY_ID:KEY_SECRET`, or set `HIGGSFIELD_API_KEY_ID` + `HIGGSFIELD_API_KEY_SECRET` |
| `HIGGSFIELD_DRAFT_RESOLUTION` / `HIGGSFIELD_HD_RESOLUTION` | `480p` / `1080p` | Draft and final quality |
| `ENHANCOR_API_KEY`, `ENHANCOR_BASE_URL`, `ENHANCOR_WEBHOOK_URL` | | Enhancor provider |
| `REPLICATE_API_TOKEN` | | Demucs, depth and SAM 3 on Replicate |
| `HF_TOKEN` | | Optional, Hugging Face depth alternative |
| `MEDIA_HOST` / `MEDIA_HOST_FALLBACKS` | `tmpfiles` / `catbox` | Where media is uploaded so the provider can fetch it ([details](docs/MEDIA-HOSTING.md)) |
| `CATBOX_USERHASH` | | Optional Catbox account |
| `DEMUCS_LOCAL` | `1` | Set `0` to force Replicate even when `.venv-demucs` exists |
| `MESH_MIN_FACE` | `0` | Ignore detected faces narrower than this fraction of the frame |
| `PORT` | `8770` | UI port (always bound to 127.0.0.1) |

## Example run

A real end-to-end result (**Advanced + Face mesh** mode, Higgsfield draft, original audio restored). Left to right: source frame, the depth + face-mesh guidance sent to Seedance, and the generated output. The source is a handheld night-time phone clip with motion blur and several people, which is a hard case for segmentation:

![Real run: source, depth + face-mesh guidance, generated result](docs/images/result-depth-mesh.jpg)

The images below come from a separate real run of the **Fast · Face mesh** preparation on an 11-second clip ([credits](docs/images/CREDITS.md)):

```bash
.venv/bin/python workflow.py prepare demo-source.mp4 --mode face_mesh
```

MediaPipe tracked the face in **264 of 264 frames** and drew the mesh that guides lip sync and expressions; the model then replaces the identity and removes the mesh lines:

![Face mesh tracking on four frames of the demo clip](docs/images/face-mesh-tracking.jpg)

From here the flow is the same in every mode:

1. **Review** the whole prepared clip in step 02 of the UI and approve it. The approval is bound to SHA-256 hashes of the prepared files: if anything changes, you must review again.
2. **Draft**: add a character reference (image → Seedance *Edit*; video → *reference / Omni* mode), read the prompt, create the draft.
3. **Approve & export**: if the draft is good, approve 1080p. Both the draft and the HD file get the original soundtrack back.

## Using it with a coding agent

The repo is built to be operated by a coding agent (Claude Code, Codex, etc.) with file and terminal access. Open the folder and ask:

> Set up this project by following `docs/SETUP-AGENT.md` end to end. Do not submit paid generations. If keys are missing, launch the UI and tell me what is missing.

For a job, point the agent at [`AGENTS.md`](AGENTS.md) and [`.agents/skills/video-workflow/SKILL.md`](.agents/skills/video-workflow/SKILL.md). They require full-clip visual review before every generation, show the exact prompt before submitting, and forbid buying the HD upgrade without your explicit approval. See also [agent operations](docs/AGENT-OPERATIONS.md).

## CLI and recovery

```bash
.venv/bin/python workflow.py prepare VIDEO --mode face_mesh|depth|depth_mesh
.venv/bin/python workflow.py status JOB_ID
.venv/bin/python workflow.py review JOB_ID --approve --fingerprint HASH --note "full clip reviewed"
.venv/bin/python workflow.py submit JOB_ID --prompt-file prompt.txt --reference character.png
.venv/bin/python workflow.py resume JOB_ID [--hd]
.venv/bin/python workflow.py repair-rgb JOB_ID     # re-segment on original RGB if depth masks fail
.venv/bin/python -m unittest discover -s tests     # 26 tests, all external calls mocked
```

Jobs live in `runs/<job id>/`. On restart the server **resumes collecting** saved requests; it never re-submits a paid generation. More in [troubleshooting](docs/TROUBLESHOOTING.md) and [validation](docs/VALIDATION.md).

## Privacy, cost and responsible use

- **Your keys stay local.** `.env` is git-ignored and created with `chmod 600`. No credentials, media or past jobs are included in this repository.
- **Media becomes public URLs.** To reach the provider, prepared videos and references are uploaded to Tmpfiles (temporary) or Catbox (persistent). Don't process footage you aren't allowed to upload.
- **Generation is billed by your provider.** Drafts first; HD only after your approval; nothing is retried automatically.
- **Local, single-user app.** It binds to 127.0.0.1 and has no authentication. Don't expose it to the internet as is.
- **Consent.** This tool changes people's appearance in video. Only use footage and likenesses you have the rights and consent to use, label synthetic media as such, and follow your provider's terms and local law. No license to third-party footage, music or likenesses is granted by this project.

## Project layout

| Path | What it does |
|---|---|
| `app.py`, `static/index.html` | FastAPI server and single-page UI |
| `launch.py`, `start.command`, `webhook.py` | Launcher, optional callback-only tunnel for Enhancor |
| `pipeline.py`, `raw_masks.py` | Normalization, depth, SAM 3 masks, compositing |
| `face_mesh.py`, `mesh_worker.py` | Face-mesh modes (isolated Python 3.12 worker) |
| `audio_workflow.py` | Demucs separation, +3 semitone vocals, original-audio restoration |
| `mask_review.py` | Hash-bound review gate |
| `seedance_bridge.py` | Provider-neutral request builder and dispatcher, built-in Enhancor client |
| `higgsfield.py` | Higgsfield provider |
| `media_host.py` | Tmpfiles / Catbox uploads with fallback and direct-link checks |
| `config.py`, `doctor.py` | Settings loader and offline readiness check |
| `workflow.py` | CLI for agents and scripts |
| `docs/` | Setup runbook, providers, models, hosting, troubleshooting |

**Stack:** Python 3.12+, FastAPI, PyAV, NumPy, OpenCV, Pillow, SciPy, Rubber Band, MediaPipe, Demucs, Replicate, Seedance 2.5.

## License

Code and documentation are released under the [MIT License](LICENSE). Third-party dependencies, hosted models and services keep their own licenses and terms; see [THIRD-PARTY.md](THIRD-PARTY.md).
