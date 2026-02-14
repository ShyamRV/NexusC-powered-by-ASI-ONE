"""
LOCAL MANAGER — runs on YOUR computer (port 8000)

Orchestrates the full pipeline:
  1. Scans uploads/input/ every 5 min for .mp4 + .txt pairs
  2. Sends script to asi_content_agent (Agentverse) → title/desc/tags/thumbnail_prompt
  3. Sends thumbnail_prompt to asi_thumbnail_agent (Agentverse) → PNG saved locally
  4. Sends everything to youtube_agent (local) → uploads video + thumbnail to YouTube
  5. Moves processed files to uploads/processed/

MAILBOX SETUP (one-time per agent):
  1. python agents/local_manager.py
  2. Click the Inspector URL printed in terminal
  3. Connect → Mailbox → Finish
  4. Wait for "Mailbox access token acquired"
"""

import os
import base64
from pathlib import Path
from dotenv import load_dotenv
from uagents import Agent, Context, Model

load_dotenv(dotenv_path=Path(__file__).parent.parent / "config" / ".env")

CONTENT_AGENT_ADDRESS   = os.getenv("CONTENT_AGENT_ADDRESS")
THUMBNAIL_AGENT_ADDRESS = os.getenv("THUMBNAIL_AGENT_ADDRESS")
YOUTUBE_AGENT_ADDRESS   = os.getenv("YOUTUBE_AGENT_ADDRESS")

if not CONTENT_AGENT_ADDRESS:
    print("ERROR: CONTENT_AGENT_ADDRESS missing in config/.env"); exit(1)
if not THUMBNAIL_AGENT_ADDRESS:
    print("ERROR: THUMBNAIL_AGENT_ADDRESS missing in config/.env"); exit(1)
if not YOUTUBE_AGENT_ADDRESS:
    print("ERROR: YOUTUBE_AGENT_ADDRESS missing in config/.env"); exit(1)

BASE_DIR      = Path(__file__).parent.parent
INPUT_DIR     = BASE_DIR / "uploads" / "input"
PROCESSED_DIR = BASE_DIR / "uploads" / "processed"
THUMBNAIL_DIR = BASE_DIR / "uploads" / "thumbnails"

# ── Models (must be identical across all agents) ──────────────────────────

class ScriptOnly(Model):
    video_name: str
    script_content: str
    video_path: str

class GeneratedContent(Model):
    """Sent by updated asi_content_agent (WITH thumbnail_prompt)."""
    video_name: str
    video_path: str
    youtube_title: str
    youtube_description: str
    youtube_tags: list
    thumbnail_prompt: str

class GeneratedContentLegacy(Model):
    """Sent by old content_generator (WITHOUT thumbnail_prompt). Fallback handler."""
    video_name: str
    video_path: str
    youtube_title: str
    youtube_description: str
    youtube_tags: list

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
    thumbnail_path: str   # local path where file will be saved
    thumbnail_b64: str    # base64 PNG — local_manager writes this to disk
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
    name="local_manager",
    port=8000,
    seed="local_manager_secret_seed_12345",
    mailbox=True
)

# ── Helpers ───────────────────────────────────────────────────────────────

def save_thumbnail_from_b64(b64_data: str, thumbnail_path: str, ctx) -> bool:
    """Decode base64 PNG from asi_thumbnail_agent and save to local disk."""
    if not b64_data:
        ctx.logger.warning("  No base64 data in ThumbnailResult — skipping save")
        return False
    try:
        thumb_path = Path(thumbnail_path)
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        image_bytes = base64.b64decode(b64_data)
        thumb_path.write_bytes(image_bytes)
        ctx.logger.info(f"  Thumbnail saved: {thumb_path} ({len(image_bytes):,} bytes)")
        return True
    except Exception as e:
        ctx.logger.error(f"  Failed to save thumbnail: {e}")
        return False

async def send_to_thumbnail_agent(ctx, data: dict):
    ctx.logger.info(f"  Title:            {data['title']}")
    ctx.logger.info(f"  Tags:             {', '.join(data['tags'][:4])}...")
    ctx.logger.info(f"  Thumbnail prompt: {data['thumbnail_prompt'][:80]}...")
    ctx.logger.info("  → Sending to asi_thumbnail_agent...")
    try:
        await ctx.send(
            THUMBNAIL_AGENT_ADDRESS,
            ThumbnailRequest(
                video_name=data["video_name"],
                video_path=data["video_path"],
                title=data["title"],
                description=data["description"],
                tags=data["tags"],
                thumbnail_prompt=data["thumbnail_prompt"],
                privacy_status="private"
            )
        )
        ctx.logger.info("    Thumbnail request sent.")
    except Exception as e:
        ctx.logger.error(f"  Failed to reach asi_thumbnail_agent: {e}")

# ── Handlers ──────────────────────────────────────────────────────────────

@agent.on_event("startup")
async def startup(ctx: Context):
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
    ctx.logger.info("=" * 60)
    ctx.logger.info("LOCAL MANAGER STARTED  (NexusC — ASI:One Edition)")
    ctx.logger.info(f"Address:          {agent.address}")
    ctx.logger.info(f"Watching:         {INPUT_DIR}")
    ctx.logger.info(f"Content Agent:    {CONTENT_AGENT_ADDRESS[:35]}...")
    ctx.logger.info(f"Thumbnail Agent:  {THUMBNAIL_AGENT_ADDRESS[:35]}...")
    ctx.logger.info(f"YouTube Agent:    {YOUTUBE_AGENT_ADDRESS[:35]}...")
    ctx.logger.info("")
    ctx.logger.info("FIRST RUN? Click Inspector URL → Connect → Mailbox → Finish")
    ctx.logger.info("=" * 60)

@agent.on_interval(period=300.0)
async def scan_for_videos(ctx: Context):
    ctx.logger.info("Scanning uploads/input/ for new videos...")
    video_files = list(INPUT_DIR.glob("*.mp4"))
    if not video_files:
        ctx.logger.info("  No new videos found.")
        return
    for video_file in video_files:
        script_file = video_file.with_suffix(".txt")
        if not script_file.exists():
            ctx.logger.warning(f"  No .txt script for {video_file.name} — skipping")
            continue
        try:
            script_content = script_file.read_text(encoding="utf-8")
        except Exception as e:
            ctx.logger.error(f"  Cannot read script: {e}"); continue
        ctx.logger.info(f"  → Sending '{video_file.name}' to asi_content_agent...")
        try:
            await ctx.send(CONTENT_AGENT_ADDRESS, ScriptOnly(
                video_name=video_file.name,
                script_content=script_content,
                video_path=str(video_file.absolute())
            ))
            ctx.logger.info("    Script sent. Waiting for ASI:One metadata...")
        except Exception as e:
            ctx.logger.error(f"  Failed to send: {e}")

@agent.on_message(model=GeneratedContent)
async def handle_generated_content(ctx: Context, sender: str, msg: GeneratedContent):
    """Handles new asi_content_agent response WITH thumbnail_prompt."""
    ctx.logger.info("=" * 60)
    ctx.logger.info(f"Content received (ASI:One): {msg.video_name}")
    await send_to_thumbnail_agent(ctx, {
        "video_name":       msg.video_name,
        "video_path":       msg.video_path,
        "title":            msg.youtube_title,
        "description":      msg.youtube_description,
        "tags":             msg.youtube_tags,
        "thumbnail_prompt": msg.thumbnail_prompt,
    })

@agent.on_message(model=GeneratedContentLegacy)
async def handle_generated_content_legacy(ctx: Context, sender: str, msg: GeneratedContentLegacy):
    """
    Handles OLD content_generator response WITHOUT thumbnail_prompt.
    Update your Agentverse agent to asi_content_agent.py to remove this warning.
    """
    ctx.logger.info("=" * 60)
    ctx.logger.info(f"Content received (legacy): {msg.video_name}")
    ctx.logger.warning("Agentverse agent is running OLD code — update to asi_content_agent.py")
    fallback_prompt = (
        f"YouTube thumbnail: bold text '{msg.youtube_title[:40]}', "
        f"dark futuristic background, glowing neon accents, "
        f"high contrast, 1280x720, digital art style."
    )
    await send_to_thumbnail_agent(ctx, {
        "video_name":       msg.video_name,
        "video_path":       msg.video_path,
        "title":            msg.youtube_title,
        "description":      msg.youtube_description,
        "tags":             msg.youtube_tags,
        "thumbnail_prompt": fallback_prompt,
    })

@agent.on_message(model=ThumbnailResult)
async def handle_thumbnail_result(ctx: Context, sender: str, msg: ThumbnailResult):
    """
    Receive base64 thumbnail from asi_thumbnail_agent.
    Save it to disk HERE on the local machine, then forward to youtube_agent.
    """
    ctx.logger.info("=" * 60)
    saved_thumbnail_path = ""
    if msg.success and msg.thumbnail_b64:
        saved = save_thumbnail_from_b64(msg.thumbnail_b64, msg.thumbnail_path, ctx)
        if saved:
            saved_thumbnail_path = msg.thumbnail_path
        else:
            ctx.logger.warning("  Thumbnail save failed — uploading without thumbnail")
    else:
        ctx.logger.warning(f"  Thumbnail generation failed: {msg.message}")

    if not Path(msg.video_path).exists():
        ctx.logger.error(f"Video file missing: {msg.video_path}"); return

    ctx.logger.info("  → Sending upload request to youtube_agent...")
    try:
        await ctx.send(YOUTUBE_AGENT_ADDRESS, LocalUploadRequest(
            video_name=msg.video_name,
            video_path=msg.video_path,
            thumbnail_path=saved_thumbnail_path,
            title=msg.title,
            description=msg.description,
            tags=msg.tags,
            privacy_status=msg.privacy_status
        ))
        ctx.logger.info("    Upload request sent!")
    except Exception as e:
        ctx.logger.error(f"  Failed to reach youtube_agent: {e}")

@agent.on_message(model=UploadResult)
async def handle_upload_result(ctx: Context, sender: str, msg: UploadResult):
    ctx.logger.info("=" * 60)
    if msg.success:
        ctx.logger.info("✓ YOUTUBE UPLOAD SUCCESS!")
        ctx.logger.info(f"  Video ID : {msg.video_id}")
        ctx.logger.info(f"  Watch at : {msg.video_url}")
        ctx.logger.info(f"  Details  : {msg.message}")
    else:
        ctx.logger.error(f"✗ UPLOAD FAILED: {msg.message}")
    for suffix in [".mp4", ".txt"]:
        src = INPUT_DIR / (Path(msg.video_name).stem + suffix)
        dst = PROCESSED_DIR / src.name
        if src.exists():
            try:
                if dst.exists(): dst.unlink()
                src.rename(dst)
                ctx.logger.info(f"  Moved to processed/: {src.name}")
            except Exception as e:
                ctx.logger.error(f"  Could not move {src.name}: {e}")
    ctx.logger.info("=" * 60)

if __name__ == "__main__":
    print(f"\nWatching: {INPUT_DIR}")
    print("\nFIRST RUN? After agent starts:")
    print("  1. Click the Inspector URL in the logs")
    print("  2. Connect → Mailbox → Finish")
    print("  3. Wait for 'Mailbox access token acquired'\n")
    agent.run()
