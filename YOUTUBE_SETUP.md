# YouTube API Setup

## 1. Enable YouTube Data API v3

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create or select a project
3. APIs & Services → Library → search "YouTube Data API v3" → **Enable**

## 2. Create OAuth credentials

1. APIs & Services → **Credentials** → **+ Create Credentials** → **OAuth client ID**
2. Application type: **Desktop app**
3. Download the JSON (optional — we only need client ID and secret)
4. Copy to `config/.env`:
   ```env
   YOUTUBE_CLIENT_ID=....apps.googleusercontent.com
   YOUTUBE_CLIENT_SECRET=GOCSPX-...
   ```

## 3. Generate refresh token (with both scopes)

NexusC v2 requires **two OAuth scopes**:
- `youtube.upload` — upload videos
- `youtube` — set custom thumbnails

Run this once:
```bash
python get_refresh_token.py
```

Browser opens → log in → grant both permissions → terminal prints:
```
YOUTUBE_REFRESH_TOKEN=1//your_new_token_here
```

Copy into `config/.env`. Delete `get_refresh_token.py` after.

> **Upgrading from v1?** Your old token only has `youtube.upload` scope.
> Re-run `get_refresh_token.py` to get a new token with both scopes.
> Until then, `youtube_agent.py` automatically falls back to upload-only
> and the video will still upload (just without the custom thumbnail).

## 4. Verify your YouTube channel

Custom thumbnails require a **verified** YouTube channel.

1. Go to [youtube.com/verify](https://www.youtube.com/verify)
2. Enter your phone number and verify

Without verification, video upload succeeds but thumbnail upload is silently skipped.

## Troubleshooting

| Error | Fix |
|---|---|
| `YouTube Data API v3 has not been used` | Visit URL in error → Enable the API |
| `invalid_scope: Bad Request` | Refresh token has wrong scopes — run `get_refresh_token.py` |
| `401 invalidCredentials` | Refresh token expired — run `get_refresh_token.py` |
| Thumbnail not set after upload | Channel not verified — go to youtube.com/verify |
