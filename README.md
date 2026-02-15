# NexusC — Agentic AI Social Media Manager

> Agentic army for social media handling, dedicated for content creators.

An autonomous multi-agent pipeline powered by **Fetch.ai ASI:One** that watches a folder, generates AI-optimised YouTube metadata AND a custom thumbnail, then automatically uploads everything to YouTube — with zero manual input after setup.

Built with [Fetch.ai uAgents](https://fetch.ai) · [ASI:One API](https://asi1.ai) · YouTube Data API v3

---

## What Changed in v2 (ASI:One Edition)

| | v1 (Groq) | v2 (ASI:One) |
|---|---|---|
| LLM | Groq llama-3.3-70b | **ASI:One asi1-mini** |
| Agents | 3 | **4** (+ thumbnail agent) |
| Thumbnail | ❌ None | ✅ **AI-generated PNG, set on YouTube** |
| API key needed | `GROQ_API_KEY` | **`ASI_ONE_API_KEY`** (one key does everything) |
| Title strategy | Generic | **CTR psychology: curiosity gap, power words, numbers** |
| Description | Basic | **Hook + body + CTA + hashtags, SEO-ranked** |
| Tags | Simple list | **Ranked: broad → specific → long-tail (10 tags)** |
| Upload reliability | Sync (mailbox could drop) | **Async via executor (mailbox stays alive)** |
| Scope errors | Crashes | **Graceful fallback to upload-only** |

---

## How It Works

Drop a `.mp4` + `.txt` into `uploads/input/`. Every 5 minutes:

```
uploads/input/my_video.mp4 + my_video.txt
        │
        ▼
[local_manager]              your computer · port 8000
        │
        ├──ScriptOnly──────────────────────►[asi_content_agent]   Agentverse cloud
        │                                    ASI:One asi1-mini
        │                                    Generates:
        │                                    · title (CTR-optimised)
        │                                    · description (hook+SEO+CTA+hashtags)
        │                                    · tags (broad→specific→long-tail)
        │                                    · thumbnail prompt
        │◄──GeneratedContent─────────────────
        │
        ├──ThumbnailRequest────────────────►[asi_thumbnail_agent]  Agentverse cloud
        │                                    ASI:One image API
        │                                    Generates 1024×1024 PNG
        │                                    Returns base64 in message
        │◄──ThumbnailResult (base64 PNG)─────
        │   local_manager saves PNG to
        │   uploads/thumbnails/ on local disk
        │
        └──LocalUploadRequest──────────────►[youtube_agent]        your computer · port 8003
                                             Uploads video + sets thumbnail
                                             YouTube Data API v3
                                             ◄──UploadResult──────
uploads/processed/my_video.mp4   (moved after success)
uploads/thumbnails/my_video_thumbnail.png   (kept for reference)
```

---

## Agent Architecture

| Agent | Where | Port | Powered By | Role |
|---|---|---|---|---|
| `local_manager.py` | Your computer | 8000 | — | Orchestrator, folder watcher |
| `asi_content_agent.py` | Agentverse cloud | — | ASI:One `asi1-mini` | Generates title, desc, tags, thumbnail prompt |
| `asi_thumbnail_agent.py` | Agentverse cloud | — | ASI:One image API | Generates 1024×1024 PNG thumbnail |
| `youtube_agent.py` | Your computer | 8003 | YouTube API v3 | Uploads video + sets thumbnail |

---

## Prerequisites

- Python 3.8+
- [Fetch.ai Agentverse](https://agentverse.ai) account (free)
- [ASI:One API key](https://asi1.ai/dashboard/api-keys) (free)
- Google Cloud project with YouTube Data API v3 enabled
- A YouTube channel (verified for custom thumbnails)

---

## Installation

```bash
git clone https://github.com/ShyamRV/NexusC.git
cd NexusC
pip install -r requirements.txt
cp .env.example config/.env
```

---

## Configuration

Open `config/.env` and fill in your credentials:

```env
# ASI:One (replaces GROQ_API_KEY)
ASI_ONE_API_KEY=your_key_here

# Agent addresses (fill after running/deploying each agent — see Setup below)
CONTENT_AGENT_ADDRESS=agent1q...
THUMBNAIL_AGENT_ADDRESS=agent1q...
YOUTUBE_AGENT_ADDRESS=agent1q...

# YouTube OAuth
YOUTUBE_CLIENT_ID=....apps.googleusercontent.com
YOUTUBE_CLIENT_SECRET=GOCSPX-...
YOUTUBE_REFRESH_TOKEN=1//...
```

| Credential | Where to get | Guide |
|---|---|---|
| `ASI_ONE_API_KEY` | [asi1.ai/dashboard/api-keys](https://asi1.ai/dashboard/api-keys) | [docs/ASI_ONE_SETUP.md](docs/ASI_ONE_SETUP.md) |
| `CONTENT_AGENT_ADDRESS` | Agentverse logs after deploying `asi_content_agent.py` | [docs/AGENTVERSE_SETUP.md](docs/AGENTVERSE_SETUP.md) |
| `THUMBNAIL_AGENT_ADDRESS` | Agentverse logs after deploying `asi_thumbnail_agent.py` | [docs/AGENTVERSE_SETUP.md](docs/AGENTVERSE_SETUP.md) |
| `YOUTUBE_AGENT_ADDRESS` | Terminal logs after running `youtube_agent.py` | Printed on startup |
| `YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN` | Google Cloud Console | [docs/YOUTUBE_SETUP.md](docs/YOUTUBE_SETUP.md) |

---

## Setup

### Step 1 — Deploy asi_content_agent to Agentverse

1. Go to [agentverse.ai](https://agentverse.ai) → **Agents** → **+ New Agent** → **Blank Agent**
2. Paste contents of `agents/asi_content_agent.py` → click **Save**
3. **Secrets** tab → add `ASI_ONE_API_KEY = your_key`
4. Click **Start** → copy address from logs
5. Add to `config/.env`: `CONTENT_AGENT_ADDRESS=agent1q...`

### Step 2 — Deploy asi_thumbnail_agent to Agentverse

Repeat Step 1 with `agents/asi_thumbnail_agent.py`:

1. New blank agent → paste `asi_thumbnail_agent.py` → Save
2. Secrets → add `ASI_ONE_API_KEY = your_key`
3. Start → copy address → `THUMBNAIL_AGENT_ADDRESS=agent1q...`

### Step 3 — Run youtube_agent

```bash
python agents/youtube_agent.py
```

Copy the address → `YOUTUBE_AGENT_ADDRESS=agent1q...` in `config/.env`

Register mailbox (one-time):
1. Click the Inspector URL in terminal
2. **Connect** → **Mailbox** → **Finish**
3. Wait for `Mailbox access token acquired`

### Step 4 — Run local_manager

```bash
python agents/local_manager.py
```

Register its mailbox the same way (Step 3). One-time only.

### Step 5 — Generate refresh token with both scopes

```bash
python get_refresh_token.py
```

Copy the printed `YOUTUBE_REFRESH_TOKEN` into `config/.env`.

> **Why?** Your old Groq-era token only has `youtube.upload` scope.
> Setting custom thumbnails requires the additional `youtube` scope.

### Step 6 — Drop a video

```
uploads/input/
├── my_video.mp4
└── my_video.txt    ← paste your script or transcript here
```

The pipeline runs automatically every 5 minutes. Logs show full progress.

---

## Project Structure

```
NexusC/
│
├── agents/
│   ├── local_manager.py          Local orchestrator (port 8000)
│   ├── asi_content_agent.py      ASI:One content generator (Agentverse)
│   ├── asi_thumbnail_agent.py    ASI:One thumbnail generator (Agentverse)
│   └── youtube_agent.py          YouTube uploader (port 8003)
│
├── docs/
│   ├── ASI_ONE_SETUP.md          How to get ASI:One API key
│   ├── AGENTVERSE_SETUP.md       Deploy to Agentverse + mailbox registration
│   └── YOUTUBE_SETUP.md          YouTube API + OAuth setup
│
├── uploads/
│   ├── input/                    Drop .mp4 + .txt here
│   ├── processed/                Files move here after upload
│   └── thumbnails/               AI-generated thumbnails saved here
│
├── config/
│   └── .env                      Your credentials (gitignored)
│
├── get_refresh_token.py          One-time OAuth token regeneration
├── .env.example                  Safe credentials template
├── .gitignore
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Message Flow (Technical)

All four agents share identical Pydantic model definitions — required by uAgents for type-safe message passing.

```
local_manager  ──ScriptOnly──────────────────► asi_content_agent
     ▲          ◄─GeneratedContent──────────────     │
     │                                               │ (via Agentverse mailbox)
     │          ──ThumbnailRequest──────────────► asi_thumbnail_agent
     │          ◄─ThumbnailResult (b64 PNG)──────     │
     │            (local_manager saves to disk)
     │
     │          ──LocalUploadRequest───────────► youtube_agent
     │          ◄─UploadResult─────────────────     │
```

| Model | Direction | Key Fields |
|---|---|---|
| `ScriptOnly` | local_manager → asi_content_agent | video_name, script_content, video_path |
| `GeneratedContent` | asi_content_agent → local_manager | youtube_title, youtube_description, youtube_tags, **thumbnail_prompt** |
| `ThumbnailRequest` | local_manager → asi_thumbnail_agent | title, thumbnail_prompt |
| `ThumbnailResult` | asi_thumbnail_agent → local_manager | thumbnail_path, **thumbnail_b64** (base64 PNG) |
| `LocalUploadRequest` | local_manager → youtube_agent | video_path, **thumbnail_path**, title, description, tags |
| `UploadResult` | youtube_agent → local_manager | success, video_id, video_url, message |

---

## What ASI:One Generates

### Title — CTR-optimised
Uses psychological triggers: curiosity gaps, power words, numbers, emotional hooks.
```
"5 AI Productivity Hacks That Save 10+ Hours Every Week (2026)"
```

### Description — Hook + SEO
- First 2 lines = hook (visible before "Show more")
- Key takeaways + SEO keywords
- Call to action + relevant hashtags

### Tags — Ranked strategy
Ordered broad → specific → long-tail for maximum search coverage:
```
["AI productivity", "productivity tips", "AI tools", "AI tools 2026",
 "how to be more productive with AI", "AI productivity hacks for beginners", ...]
```

### Thumbnails — AI-designed
ASI:One generates a detailed visual prompt, then creates the image:
- Bold readable text overlay (4–5 words max)
- High-contrast colour scheme
- 1024×1024 PNG, set as custom YouTube thumbnail

---

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `ASI_ONE_API_KEY not set` in Agentverse logs | Key missing from Agentverse Secrets | Agent → Secrets tab → add ASI_ONE_API_KEY |
| `Unrecognized schema digest` | Model definitions out of sync | Ensure all 4 agents use identical model class definitions |
| `Failed to dispatch envelope` | Mailbox not registered | Click Inspector URL → Connect → Mailbox → Finish |
| `invalid_scope: Bad Request` | Refresh token missing youtube scope | Run `python get_refresh_token.py` |
| `Thumbnail timed out (>120s)` | ASI:One image API slow | 3 auto-retries built in; video still uploads if all fail |
| `Thumbnail NOT FOUND` in youtube_agent logs | Thumbnail path mismatch | Check that `video_path` in uploads/input/ has correct parent structure |
| `401 invalidCredentials` | Refresh token expired | Run `python get_refresh_token.py` |
| Thumbnail not set on YouTube | Channel not verified | Go to youtube.com/verify |

---

## Customisation

**Change upload privacy** — in `local_manager.py`, `handle_thumbnail_result`:
```python
privacy_status="private"   # "private" | "unlisted" | "public"
```

**Change scan interval** — in `local_manager.py`:
```python
@agent.on_interval(period=300.0)   # 300 = every 5 minutes
```

**Change ASI:One model** — in `asi_content_agent.py` and `asi_thumbnail_agent.py`:
```python
ASI_ONE_MODEL = "asi1-mini"   # check asi1.ai for available models
```

---

## Contributing

Pull requests are welcome. For major changes, open an issue first.

```bash
git checkout -b feature/my-feature
git commit -m "feat: add my feature"
git push origin feature/my-feature
# open a Pull Request
```

---

## License

MIT — see [LICENSE](LICENSE)

---

## Credits

- [Fetch.ai uAgents](https://github.com/fetchai/uAgents) — agent framework and Agentverse platform
- [ASI:One](https://asi1.ai) — LLM + image generation (asi1-mini), replaces Groq
- [YouTube Data API v3](https://developers.google.com/youtube/v3) — video upload + thumbnail
