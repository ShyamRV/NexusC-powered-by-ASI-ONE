"""
YOUTUBE AGENT — runs on YOUR computer (port 8003)

Receives LocalUploadRequest from local_manager.
Uploads video to YouTube, then sets the AI-generated custom thumbnail.

Fixes vs original:
  - Async upload via run_in_executor (event loop stays alive, mailbox won't drop)
  - 4 MB chunks (faster than original 1 MB)
  - Graceful scope fallback: tries full scope (upload + thumbnail) first,
    falls back to upload-only if refresh token is old (avoids invalid_scope crash)
  - Retries sending UploadResult up to 3 times if mailbox connection drops

SETUP:
  1. pip install -r requirements.txt
  2. python get_refresh_token.py   (one-time — regenerates token with both scopes)
  3. python agents/youtube_agent.py
  4. Click Inspector URL → Connect → Mailbox → Finish  (one-time)
  5. Copy address → config/.env as YOUTUBE_AGENT_ADDRESS=...

See docs/YOUTUBE_SETUP.md for full OAuth instructions.
"""

import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from uagents import Agent, Context, Model

load_dotenv(dotenv_path=Path(__file__).parent.parent / "config" / ".env")

YOUTUBE_CLIENT_ID     = os.getenv("YOUTUBE_CLIENT_ID")
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET")
YOUTUBE_REFRESH_TOKEN = os.getenv("YOUTUBE_REFRESH_TOKEN")

# ── Models (must be identical across all agents) ──────────────────────────

class ScriptOnly(Model):
    video_name: str
    script_content: str
    video_path: str

class GeneratedContent(Model):
    video_name: str
    video_path: str
    youtube_title: str
    youtube_description: str
    youtube_tags: list
    thumbnail_prompt: str

class ThumbnailRequest(Model):
    video_name: str
    video_path: str
    title: str
    description: str
    tags: list
    thumbnail_prompt: str
    privacy_status: str

class ThumbnailResult(Model):
    video_name: str
    video_path: str
    title: str
    description: str
    tags: list
    thumbnail_path: str
    thumbnail_b64: str
    privacy_status: str
    success: bool
    message: str

class LocalUploadRequest(Model):
    video_name: str
    video_path: str
    thumbnail_path: str
    title: str
    description: str
    tags: list
    privacy_status: str

class UploadResult(Model):
    success: bool
    video_name: str
    video_id: str
    video_url: str
    message: str

# ── Agent ─────────────────────────────────────────────────────────────────

agent = Agent(
    name="youtube_uploader",
    port=8003,
    seed="youtube_uploader_secret_seed_99999",
    mailbox=True
)

@agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("=" * 60)
    ctx.logger.info("YOUTUBE AGENT — NexusC (LOCAL)")
    ctx.logger.info(f"Address: {agent.address}")
    missing = [k for k, v in {
        "YOUTUBE_CLIENT_ID":     YOUTUBE_CLIENT_ID,
        "YOUTUBE_CLIENT_SECRET": YOUTUBE_CLIENT_SECRET,
        "YOUTUBE_REFRESH_TOKEN": YOUTUBE_REFRESH_TOKEN
    }.items() if not v]
    if missing:
        ctx.logger.error(f"Missing credentials: {', '.join(missing)} — see docs/YOUTUBE_SETUP.md")
    else:
        ctx.logger.info("YouTube credentials: OK")
    ctx.logger.info("FIRST RUN? Click Inspector URL → Connect → Mailbox → Finish")
    ctx.logger.info("=" * 60)

# ── YouTube helpers ───────────────────────────────────────────────────────

def build_youtube_client(full_scope: bool = True):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    scopes = (
        ["https://www.googleapis.com/auth/youtube.upload",
         "https://www.googleapis.com/auth/youtube"]
        if full_scope
        else ["https://www.googleapis.com/auth/youtube.upload"]
    )
    creds = Credentials(
        token=None,
        refresh_token=YOUTUBE_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YOUTUBE_CLIENT_ID,
        client_secret=YOUTUBE_CLIENT_SECRET,
        scopes=scopes
    )
    return build("youtube", "v3", credentials=creds)

def upload_video_sync(youtube, video_path, title, description, tags, privacy_status, progress_cb=None):
    """Blocking upload. Runs in executor so event loop + mailbox stay alive."""
    from googleapiclient.http import MediaFileUpload
    media = MediaFileUpload(video_path, chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/*")
    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title":       title[:100],
                "description": description[:5000],
                "tags":        tags[:500],
                "categoryId":  "22"
            },
            "status": {
                "privacyStatus":           privacy_status,
                "selfDeclaredMadeForKids": False
            }
        },
        media_body=media
    )
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status and progress_cb:
            progress_cb(int(status.progress() * 100))
    return response["id"]

def set_thumbnail(youtube, video_id, thumbnail_path, ctx=None) -> bool:
    from googleapiclient.http import MediaFileUpload
    if not thumbnail_path or not Path(thumbnail_path).exists():
        if ctx: ctx.logger.warning("  No thumbnail file — skipping")
        return False
    try:
        media = MediaFileUpload(thumbnail_path, mimetype="image/png", resumable=False)
        youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
        if ctx: ctx.logger.info("  Custom thumbnail set!")
        return True
    except Exception as e:
        if ctx: ctx.logger.warning(f"  Thumbnail set failed (channel may need verification): {e}")
        return False

async def upload_to_youtube_async(video_path, thumbnail_path, title, description, tags, privacy_status, ctx):
    """
    Async upload pipeline. Runs blocking upload in thread so mailbox connection stays alive.
    Tries full scope (upload + thumbnail) first, falls back to upload-only on invalid_scope.
    """
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        msg = "Run: pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
        ctx.logger.error(msg)
        return {"success": False, "video_id": "", "video_url": "", "message": msg}

    if not all([YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN]):
        msg = "YouTube credentials missing — see docs/YOUTUBE_SETUP.md"
        ctx.logger.error(msg)
        return {"success": False, "video_id": "", "video_url": "", "message": msg}

    if not Path(video_path).exists():
        msg = f"Video file not found: {video_path}"
        ctx.logger.error(msg)
        return {"success": False, "video_id": "", "video_url": "", "message": msg}

    youtube    = None
    full_scope = True
    last_logged = -1

    def log_progress(pct):
        nonlocal last_logged
        if pct >= last_logged + 10:
            ctx.logger.info(f"  Upload progress: {pct}%")
            last_logged = pct

    try:
        ctx.logger.info("  Authenticating (full scope: upload + thumbnail)...")
        youtube  = build_youtube_client(full_scope=True)
        video_id = await asyncio.get_event_loop().run_in_executor(
            None, lambda: upload_video_sync(youtube, video_path, title, description, tags, privacy_status, log_progress)
        )
    except Exception as e:
        err = str(e).lower()
        if "invalid_scope" in err or "bad request" in err:
            ctx.logger.warning("  Full scope rejected — refresh token is outdated.")
            ctx.logger.warning("  Run: python get_refresh_token.py to fix permanently.")
            ctx.logger.warning("  Retrying with upload-only scope (no thumbnail this time)...")
            full_scope = False
            try:
                youtube  = build_youtube_client(full_scope=False)
                video_id = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: upload_video_sync(youtube, video_path, title, description, tags, privacy_status, log_progress)
                )
            except Exception as e2:
                msg = f"Upload failed (fallback scope): {str(e2)}"
                ctx.logger.error(msg)
                return {"success": False, "video_id": "", "video_url": "", "message": msg}
        else:
            msg = f"Upload failed: {str(e)}"
            ctx.logger.error(msg)
            return {"success": False, "video_id": "", "video_url": "", "message": msg}

    ctx.logger.info(f"  Video uploaded! ID: {video_id}")

    thumb_set = False
    if full_scope and youtube:
        thumb_set = set_thumbnail(youtube, video_id, thumbnail_path, ctx)

    if not full_scope:
        thumb_note = " (no thumbnail — run get_refresh_token.py to enable)"
    elif not thumb_set:
        thumb_note = " (thumbnail skipped — file missing or channel not verified)"
    else:
        thumb_note = " + thumbnail set"

    return {
        "success":   True,
        "video_id":  video_id,
        "video_url": f"https://www.youtube.com/watch?v={video_id}",
        "message":   f"Uploaded{thumb_note}"
    }

# ── Message handler ───────────────────────────────────────────────────────

@agent.on_message(model=LocalUploadRequest)
async def handle_upload(ctx: Context, sender: str, msg: LocalUploadRequest):
    ctx.logger.info("=" * 60)
    ctx.logger.info(f"Upload request:  {msg.video_name}")
    ctx.logger.info(f"  Video:         {msg.video_path}")
    thumb_exists = Path(msg.thumbnail_path).exists() if msg.thumbnail_path else False
    ctx.logger.info(f"  Thumbnail:     {msg.thumbnail_path or 'none'} ({'found' if thumb_exists else 'NOT FOUND'})")
    ctx.logger.info(f"  Title:         {msg.title}")
    ctx.logger.info(f"  Privacy:       {msg.privacy_status}")
    ctx.logger.info("=" * 60)

    result = await upload_to_youtube_async(
        video_path=msg.video_path, thumbnail_path=msg.thumbnail_path,
        title=msg.title, description=msg.description,
        tags=msg.tags, privacy_status=msg.privacy_status, ctx=ctx
    )

    # Retry sending result up to 3x (mailbox can drop during long upload)
    for attempt in range(1, 4):
        try:
            await ctx.send(sender, UploadResult(
                success=result["success"], video_name=msg.video_name,
                video_id=result["video_id"], video_url=result["video_url"],
                message=result["message"]
            ))
            ctx.logger.info(f"  UploadResult sent (attempt {attempt})")
            break
        except Exception as e:
            ctx.logger.warning(f"  UploadResult send attempt {attempt}/3 failed: {e}")
            if attempt < 3:
                await asyncio.sleep(3)

    if result["success"]:
        ctx.logger.info(f"SUCCESS! {result['video_url']}")
        ctx.logger.info(f"         {result['message']}")
    else:
        ctx.logger.error(f"FAILED: {result['message']}")

if __name__ == "__main__":
    agent.run()
