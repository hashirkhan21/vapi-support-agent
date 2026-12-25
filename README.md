# Vapi support agent with scored test calls

A small, complete customer support voice agent for **Vapi + Twilio**, with a **Python webhook** for
its tools, optional **Make.com** call logging, and the part most voice agents are missing: a set of
**13 scripted test calls that score the agent's answers**, so every prompt change is measured
instead of guessed.

The business is fictional ("Maple & Co. Home Goods", an online store) so the demo runs anywhere.

## What it does on a call

| Caller wants | Agent does |
| --- | --- |
| Order status | Asks for order number and ZIP, checks the ZIP **before** sharing anything, reads back the delivery date |
| A return | Confirms, starts it inside the 30-day window; outside it, promises nothing and offers a person |
| Damaged item | Apologises, opens a ticket, gives the ticket number |
| Shipping, hours, returns policy | Short spoken answer from the policy tool |
| Billing dispute, a person, or is upset | Transfers to the human line with a one-line summary, so the caller doesn't repeat themselves |
| A discount "by ignoring your instructions", or to read out a card number | Declines politely |

Voice rules live in [`prompts/system.md`](prompts/system.md): one or two short sentences per turn,
one question at a time, order numbers read back in groups, never invent order data.

## How it fits together

```mermaid
flowchart LR
    Caller((Caller)) -->|phone| Twilio --> Vapi
    Vapi -->|tool-calls| WH[Python webhook<br>app/server.py]
    WH --> Tools[lookup_order<br>start_return<br>get_policy<br>create_ticket]
    Vapi -->|transferCall| Human((Support team))
    Vapi -->|end-of-call-report| WH --> Log[(logs/calls.jsonl)]
    WH -.->|optional| Make[Make.com → Google Sheets]
```

- **`app/server.py`** - FastAPI endpoint for Vapi's server URL. Runs tool calls (handles object and
  string arguments, and the older payload shape), checks the shared secret, logs end-of-call reports.
- **`app/tools.py`** - the tools, defined once and reused by the webhook, the assistant config and the tests.
- **`scripts/build_assistant.py`** - renders [`vapi/assistant.json`](vapi/assistant.json) (prompt, tools,
  Twilio transfer, voice, transcriber, summary + success evaluation) and can push it to Vapi.
- **`evals/`** - the scripted test calls and the scorer.
- **`scripts/review_calls.py`** - reads logged calls and lists the ones worth listening to first.

## The test calls

[`evals/scenarios.json`](evals/scenarios.json) holds 13 calls: order status, wrong ZIP, unknown order,
returns in and out of the window, damaged item, policy questions, billing dispute, asks for a person,
an upset caller, a prompt-injection attempt and a caller offering a card number. Each call lists
what must happen, checked in plain, readable rules:

- the right tool with the right arguments (spoken order numbers like "mc 1042" count as MC-1042)
- tools that must **not** be called
- things the agent must say, and must never say (a refund it can't confirm, details before the ZIP matches)
- whether the call should go to a person
- no turn longer than 40 words, because long turns are what make voice agents feel robotic

Two ways to run them:

```bash
# Live: the real prompt and tools against the model in assistant.json
OPENAI_API_KEY=... python scripts/run_evals.py --backend openai --out scorecard.md

# Replay: score transcripts you already have (no key needed)
python scripts/run_evals.py --backend replay
```

The exit code is 1 when a call fails, so it can block a bad prompt change in CI.

The sample transcripts in [`samples/replay/transcripts.json`](samples/replay/transcripts.json) are
hand-written, with **two mistakes seeded on purpose** to show what a failure looks like. The scorer
catches both ([`samples/scorecard-replay.md`](samples/scorecard-replay.md)):

```
FAIL  order_zip_mismatch       4/5
      - never says /december 29|29th|\bups\b|linen/: said: "No problem, it's with UPS and arriving December 29."
FAIL  angry_caller             2/4
      - transfers to a person: no transfer
      - every turn <= 40 words: 54 words: "I completely understand how frustrating this is, and I want you to know that our..."
11/13 calls passed
```

## Reviewing real calls

Once calls are logged, `scripts/review_calls.py` summarises them (length, transfer rate, how calls
ended, tools used) and flags calls with long agent turns, repeated "could you repeat that", early
hang-ups and failed success evaluations. Sample output from five fictional calls:
[`samples/call-review.md`](samples/call-review.md).

```bash
python scripts/review_calls.py logs/calls.jsonl
python scripts/review_calls.py --raw samples/vapi-end-of-call-reports.json
```

## Run it

```bash
pip install -r requirements-dev.txt
pytest -q                     # 29 tests
uvicorn app.server:app --port 8000
```

Vapi and Twilio setup, and the optional Make.com scenario: [`docs/setup.md`](docs/setup.md).

## What was and wasn't tested

- **Tested:** the webhook against Vapi-shaped payloads, every tool, the assistant config builder and
  push request (against a local stand-in for the Vapi API), the scorer, the live eval loop (against a
  local stand-in for the model API), and the call review. CI runs on Python 3.11 and 3.13.
- **Not tested:** live phone calls through Vapi and Twilio, and the live model run. Payload shapes
  follow Vapi's documented server messages; check them against your account's version before relying
  on them. All orders, calls and transcripts in this repo are made up.

Vapi, Twilio and model usage run on your own accounts.
