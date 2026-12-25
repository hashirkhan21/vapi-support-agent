# Setup: Vapi + Twilio + this webhook

## 1. Run the webhook

```bash
pip install -r requirements.txt
cp .env.example .env   # set VAPI_SERVER_SECRET
uvicorn app.server:app --port 8000
```

Vapi needs a public HTTPS URL. For testing, tunnel port 8000 (ngrok, cloudflared) and use
`https://<tunnel>/vapi/webhook`. In production, any small host works (Railway, Fly, Render, a VPS).

## 2. Build and load the assistant

```bash
python scripts/build_assistant.py \
  --server-url https://<your-host>/vapi/webhook \
  --transfer-number +1XXXXXXXXXX        # the human support line
```

This writes `vapi/assistant.json`. Either paste its parts into the Vapi dashboard, or create an
assistant once in the dashboard and push updates with:

```bash
VAPI_API_KEY=... VAPI_ASSISTANT_ID=... VAPI_SERVER_SECRET=... \
  python scripts/build_assistant.py --server-url ... --transfer-number ... --push
```

## 3. Connect the Twilio number

In Vapi: **Phone Numbers → Import → Twilio**, enter the Twilio Account SID, Auth Token and the number,
and pick this assistant for inbound calls. The transfer tool forwards to `--transfer-number` through
the same Twilio number.

## 4. Optional: log calls with Make.com

Create a Make scenario that starts with **Webhooks → Custom webhook**, put its URL in
`MAKE_WEBHOOK_URL`, and add a **Google Sheets → Add a row** step. Each finished call sends:
`call_id, started_at, duration_seconds, ended_reason, transferred, tools_used, summary, success`.
The full transcript stays in `logs/calls.jsonl` and is not sent to Make.

## 5. Swap in real data

`app/data.py` is fictional. Replace the lookups in `app/tools.py` with calls to your order system;
keep each tool returning one short sentence, because the assistant reads it out loud.
