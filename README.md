# AI Agent behaviour monitoring development workflows

A local monitoring system for AI agent behavior in development workflows.

## What this project does

- Ingests agent events via FastAPI (`POST /events`)
- Buffers bursts using an async queue + worker pool
- Stores per-session event streams in memory
- Detects:
  - looping behavior
  - intent drift
  - failure patterns
- Shows a minimal Next.js dashboard:
  - session list with status and key metrics
  - session detail timeline, issues, summary, insights

---

## Repository structure

- `backend/` — FastAPI ingestion + detection + simulator CLI
- `frontend/` — Next.js UI for session overview and details

---

## Setup

### 1) Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn requests python-Levenshtein
uvicorn main:app --reload --port 8000
```

Backend endpoints:
- `POST /events`
- `GET /sessions`
- `GET /sessions/{session_id}`
- `GET /ingestion/health`

### 2) Frontend

```bash
cd frontend
npm install
npm run dev
```

Open: `http://localhost:3000`

---

## Event schema accepted by backend

The target schema is:

```json
{
  "session_id": "string",
  "timestamp": 1713000000.0,
  "step": 1,
  "action": "read_file | write_file | run_command | llm_call",
  "input": "string",
  "output": "string",
  "metadata": {
    "file": "optional",
    "status": "success | failure"
  }
}
```

The backend now also tolerates partial/malformed payloads by normalizing:
- missing/invalid `session_id` → `unknown-session`
- missing/invalid `timestamp` → current time
- missing/invalid `step` → `0`
- missing/invalid `action` → `llm_call`
- missing `metadata` → `{ status: "success" }`

---

## Agent simulator CLI

Run from project root 

```bash
python backend/agent.py --scenario normal
python backend/agent.py --scenario loop
python backend/agent.py --scenario drift
python backend/agent.py --scenario failure
```

Extra stress scenarios included:

```bash
python backend/agent.py --scenario burst --sessions 4 --mode interleaved
python backend/agent.py --sessions 6 --mixed-demo
```

Implemented scenarios required by task:
- `normal`
- `loop` (near-repeated patterns, not exact duplicates)
- `drift` (gradual behavior shift)
- `failure` (retries and repeated failures)

Interleaving across sessions is supported with:
- `--sessions N --mode interleaved`

---

## Detection logic

### 1) Loop detection

File: `backend/detector.py`

- Uses sliding windows of action + input fingerprints
- Compares adjacent windows using Levenshtein similarity
- Flags loop if max window similarity >= `0.82`
- Rationale: catches near-duplicates with slight wording/file changes (practical loop behavior)

### 2) Drift detection

File: `backend/detector.py`

- Compares first 40% vs last 40% of session
- Builds action distributions and computes Jensen-Shannon divergence
- Flags drift if:
  - JS divergence > `0.3`, or
  - dominant action changes between halves
- Rationale: captures intent shift instead of trivial one-off action changes

### 3) Failure detection

File: `backend/detector.py`

- Flags failure if either:
  - max consecutive failures >= `3`, or
  - total failure rate >= `50%`
- Rationale: avoids false positives from transient single errors while catching stuck retry loops

---

## Metrics computed per session

- `total_steps`
- `success_count` / `failure_count`
- `success_rate`
- `action_distribution`

All returned by `GET /sessions` and `GET /sessions/{session_id}`.

---

## Edge-case handling status

### Covered

- Out-of-order events
  - events are sorted by `(timestamp, step)` after ingestion
- Duplicate events
  - canonical full-event hash deduplicates true repeats
- Missing metadata
  - metadata defaults to success
- Missing or partial fields
  - normalized to safe defaults (session_id/timestamp/step/action)
- High-frequency bursts
  - bounded async queue + 429 backpressure + simulator retry/backoff
- Multiple concurrent sessions / mixed streams
  - per-session in-memory store + interleaved simulator mode
- Duplicate step numbers
  - allowed (events still ordered by timestamp and step)
- Events arriving late
  - sorted order restored independent of arrival sequence

---

## Design decisions and trade-offs

### Storage choice

- **Current**: in-memory dictionaries (`backend/store.py`)
- **Why**: fast to implement and easy for local interview demo
- **Trade-off**: non-persistent, single-process only, resets on restart

### Real-time vs batch

- **Current**: near real-time processing via async queue workers
- **Why**: supports burst smoothing and immediate UI updates
- **Trade-off**: queue bounds may reject requests under sustained overload (429)

### Detection thresholds

- Loop similarity: `0.82`
- Drift JSD threshold: `0.3`
- Consecutive failures: `3`
- Failure rate threshold: `0.5`

These are heuristic defaults chosen to balance sensitivity vs false positives in noisy streams.

### Time-constraint trade-offs

- No persistent DB or stream broker
- No auth/rate-limiting beyond queue backpressure
- No historical trend charts or alerting pipeline
- Polling UI (2s) instead of websocket streaming

---

## Requirement checklist against task doc

- Event ingestion API: **implemented**
- Out-of-order / duplicates / partial fields / bursts / concurrent sessions: **implemented**
- Simulator with required scenarios: **implemented**
- Interleaving mixed sessions: **implemented**
- Processing metrics + loop/drift/failure detection: **implemented**
- Minimal frontend session list + detail + timeline + issues + insights: **implemented**
- README design decisions + setup + architecture + trade-offs: **implemented (this file)**

---

## Architecture overview



![Alt text](frontend/public/architecture.png)

1. Clients/simulator send events to `POST /events`
2. API enqueues event to bounded async queue
3. Worker tasks consume queue and store events per session
4. Session fetch endpoints run `analyze_session()` on demand
5. Frontend polls every 2 seconds and renders status + details

---

## Demo flow

1. Start backend (`uvicorn main:app --reload --port 8000`)
2. Start frontend (`npm run dev` in `frontend/`)
3. Generate data:

```bash
python backend/agent.py --scenario loop --sessions 3 --mode interleaved
python backend/agent.py --scenario drift --sessions 2 --mode interleaved
python backend/agent.py --scenario failure --sessions 2 --mode interleaved
```

4. Visit `http://localhost:3000`

---

## Submission notes

The assessment asks for:
- a 10-minute walkthrough video focused on detection logic and thresholds
- a 15-minute live modification session post-submission

Suggested video outline:
1. Problem framing (1 min)
2. Ingestion + queue/backpressure (2 min)
3. Detection heuristics and threshold reasoning (4 min)
4. UI walkthrough with loop/drift/failure sessions (2 min)
5. Trade-offs and next improvements (1 min)
