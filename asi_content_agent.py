"""
ASI CONTENT AGENT — deploy to AGENTVERSE

Replaces: content_generator.py (Groq) → asi_content_agent.py (ASI:One)

Uses ASI:One asi1-mini to generate CTR-optimised YouTube metadata:
  - Title     (power words, curiosity gap, numbers, emotion triggers)
  - Description (hook + body + CTA + hashtags, SEO-ranked)
  - Tags      (broad → specific → long-tail, 10 tags)
  - Thumbnail prompt (detailed visual prompt for asi_thumbnail_agent)

AGENTVERSE SECRETS (Agentverse UI → your agent → Secrets tab):
  ASI_ONE_API_KEY = your_asi1_api_key

Get your key at: https://asi1.ai/dashboard/api-keys
"""

import os
import re
import json
import requests
from uagents import Agent, Context, Model

ASI_ONE_API_KEY = os.getenv("ASI_ONE_API_KEY")
ASI_ONE_URL     = "https://api.asi1.ai/v1/chat/completions"
ASI_ONE_MODEL   = "asi1-mini"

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

# ── Agent (no name/seed on Agentverse) ───────────────────────────────────

agent = Agent()

@agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("=" * 60)
    ctx.logger.info("ASI CONTENT AGENT — NexusC on Agentverse")
    ctx.logger.info(f"Address: {ctx.address}")
    ctx.logger.info(f"ASI:One Key: {'OK' if ASI_ONE_API_KEY else 'MISSING — add in Secrets tab!'}")
    ctx.logger.info("=" * 60)

# ── ASI:One helpers ───────────────────────────────────────────────────────

def clean_json(text: str) -> str:
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    text = text.strip()
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    def escape_newlines(match):
        return match.group(0).replace('\n', '\\n').replace('\r', '\\r')
    text = re.sub(r'"(?:[^"\\]|\\.)*"', escape_newlines, text, flags=re.DOTALL)
    return text

def call_asi_one(system_prompt: str, user_prompt: str, ctx=None) -> str:
    if not ASI_ONE_API_KEY:
        if ctx: ctx.logger.error("ASI_ONE_API_KEY not set!")
        return ""
    try:
        resp = requests.post(
            ASI_ONE_URL,
            headers={"Authorization": f"Bearer {ASI_ONE_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": ASI_ONE_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt}
                ],
                "temperature": 0.7,
                "stream": False,
                "max_tokens": 1200
            },
            timeout=45
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        if ctx: ctx.logger.error(f"ASI:One API error: {e}")
        return ""

def generate_metadata(script: str, video_name: str, ctx=None) -> dict:
    fallback = {
        "youtube_title":       f"Video: {script[:60].strip()}",
        "youtube_description": script[:500],
        "youtube_tags":        ["video", "content", "tutorial"],
        "thumbnail_prompt":    f"YouTube thumbnail: bold text, dark background, high contrast, 1280x720"
    }
    if not ASI_ONE_API_KEY:
        return fallback

    # ── Step 1: Title, description, tags ──────────────────────────────────
    sys_meta = """You are an elite YouTube SEO strategist. Expertise in:
- CTR psychology: curiosity gaps, power words, numbers, emotion triggers
- YouTube search ranking and tag strategy
- Description hooks (first 2 lines visible before "Show more")
Return ONLY compact JSON. No markdown. No code fences. No newlines in string values."""

    usr_meta = f"""Generate high-CTR YouTube metadata for this video script.

SCRIPT:
{script}

Return exactly this JSON (all on one line, no newlines inside values):
{{"youtube_title":"max 60 chars, power words + number if natural","youtube_description":"Hook in first 2 sentences. Key takeaways. CTA. Hashtags. Max 800 chars.","youtube_tags":["broad1","broad2","specific1","specific2","specific3","longtail1","longtail2","longtail3","longtail4","longtail5"]}}"""

    raw_meta = call_asi_one(sys_meta, usr_meta, ctx)
    if ctx: ctx.logger.info(f"Metadata response (first 200): {raw_meta[:200]}")
    try:
        meta = json.loads(clean_json(raw_meta))
        if "youtube_title" not in meta: raise ValueError("Missing youtube_title")
    except Exception as e:
        if ctx: ctx.logger.error(f"Metadata parse error: {e} — using fallback")
        meta = fallback

    # ── Step 2: Thumbnail prompt ───────────────────────────────────────────
    title = meta.get("youtube_title", video_name)
    sys_thumb = """You are an expert YouTube thumbnail designer and prompt engineer.
Great thumbnails: bold readable text (max 5 words), striking visuals, high-contrast colours,
clear focal point, 1280x720.
Return ONLY the image generation prompt as one paragraph. No explanations."""

    usr_thumb = f"""Write a detailed image generation prompt for a YouTube thumbnail.
Video title: {title}
Video topic: {script[:300]}

Describe: visual composition, text overlay (4-5 words max), colour scheme (vibrant),
style, mood, 1280x720 dimensions. One paragraph only."""

    raw_thumb = call_asi_one(sys_thumb, usr_thumb, ctx)
    thumb_prompt = raw_thumb.strip() if raw_thumb else fallback["thumbnail_prompt"]
    if ctx: ctx.logger.info(f"Thumbnail prompt (first 150): {thumb_prompt[:150]}")

    return {
        "youtube_title":       meta.get("youtube_title", fallback["youtube_title"]),
        "youtube_description": meta.get("youtube_description", fallback["youtube_description"]),
        "youtube_tags":        meta.get("youtube_tags", fallback["youtube_tags"]),
        "thumbnail_prompt":    thumb_prompt
    }

# ── Message handler ───────────────────────────────────────────────────────

@agent.on_message(model=ScriptOnly)
async def handle_script(ctx: Context, sender: str, msg: ScriptOnly):
    ctx.logger.info("=" * 60)
    ctx.logger.info(f"Script received:  {msg.video_name}")
    ctx.logger.info(f"Script length:    {len(msg.script_content)} chars")
    ctx.logger.info("Calling ASI:One asi1-mini...")

    result = generate_metadata(msg.script_content, msg.video_name, ctx)

    ctx.logger.info(f"Title generated:  {result['youtube_title']}")
    ctx.logger.info(f"Tags generated:   {len(result['youtube_tags'])} tags")
    ctx.logger.info("Sending GeneratedContent to local_manager...")

    try:
        await ctx.send(sender, GeneratedContent(
            video_name=msg.video_name,
            video_path=msg.video_path,
            youtube_title=result["youtube_title"],
            youtube_description=result["youtube_description"],
            youtube_tags=result["youtube_tags"],
            thumbnail_prompt=result["thumbnail_prompt"]
        ))
        ctx.logger.info("Done!")
    except Exception as e:
        ctx.logger.error(f"Failed to send response: {e}")
    ctx.logger.info("=" * 60)

if __name__ == "__main__":
    agent.run()
