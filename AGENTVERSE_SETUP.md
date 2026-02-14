# Agentverse Setup

NexusC v2 deploys **two** agents to Agentverse (up from one in v1).

## Agents to deploy

| File | Role | Replaces |
|---|---|---|
| `agents/asi_content_agent.py` | Generates title, description, tags, thumbnail prompt | `content_generator.py` (Groq) |
| `agents/asi_thumbnail_agent.py` | Generates AI thumbnail via ASI:One image API | *(new in v2)* |

## Deploy each agent

1. Go to [agentverse.ai](https://agentverse.ai) → **Agents** → **+ New Agent** → **Blank Agent**
2. Paste the full contents of the agent file into the editor
3. Go to the **Secrets** tab → add:
   - Name: `ASI_ONE_API_KEY`
   - Value: your key from [asi1.ai/dashboard/api-keys](https://asi1.ai/dashboard/api-keys)
4. Click **Start**
5. Copy the address from logs → paste into `config/.env`

## config/.env entries

```env
CONTENT_AGENT_ADDRESS=agent1q...   # from asi_content_agent logs
THUMBNAIL_AGENT_ADDRESS=agent1q... # from asi_thumbnail_agent logs
```

## Register mailboxes for local agents (one-time)

Both **local** agents (`local_manager.py` and `youtube_agent.py`) need mailbox registration:

1. Start the agent: `python agents/local_manager.py`
2. Find this line in terminal:
   ```
   Agent inspector available at https://agentverse.ai/inspect/?uri=...
   ```
3. Click the URL → Agentverse Inspector opens
4. Click **Connect** → **Mailbox** → **Finish**
5. Wait for: `Mailbox access token acquired`

Repeat for `youtube_agent.py`.

## Troubleshooting

| Error | Fix |
|---|---|
| `Mailbox access token acquired` never appears | Redo Inspector → Connect → Mailbox → Finish |
| `Failed to dispatch envelope` | Mailbox not registered; complete step above |
| `Unrecognized schema digest` | Model definitions don't match between agents; ensure all 4 agents use identical model classes |
