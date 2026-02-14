# ASI:One API Setup

ASI:One replaces Groq in NexusC v2. One key powers both content generation (text) and thumbnail generation (image).

## Get your API key

1. Go to [asi1.ai](https://asi1.ai) and sign up (free)
2. Dashboard → **API Keys** → **Create API Key**
3. Copy the key

## Add the key in two places

### 1. config/.env (local)
```env
ASI_ONE_API_KEY=your_key_here
```

### 2. Agentverse Secrets (required for both cloud agents)

Do this for **both** `asi_content_agent` and `asi_thumbnail_agent`:

1. Open the agent on [agentverse.ai](https://agentverse.ai)
2. Click the **Secrets** tab
3. Add → Name: `ASI_ONE_API_KEY` → Value: your key
4. **Restart** the agent

The cloud agents read from Agentverse Secrets, not your local `.env`.

## API endpoints used

| Feature | Endpoint | Model |
|---|---|---|
| Title / Description / Tags | `POST https://api.asi1.ai/v1/chat/completions` | `asi1-mini` |
| Thumbnail image | `POST https://api.asi1.ai/v1/image/generate` | `asi1-mini` |

## Troubleshooting

| Error | Fix |
|---|---|
| `ASI_ONE_API_KEY not set` in Agentverse logs | Key missing from Agentverse Secrets (not just .env) |
| `401 Unauthorized` | Key is invalid — generate a new one |
| `No images in response` | Transient ASI:One issue — pipeline retries 3x automatically |
| Image generation timeout (>120s) | 3 retries built in; after all fail, video still uploads without thumbnail |
