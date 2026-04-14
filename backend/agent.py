import argparse
import random
import threading
import time
import uuid
from collections import Counter

import requests

BASE = "http://localhost:8000/events"

def post(session_id, step, action, inp, out, status="success", sleep_range=(0.05, 0.2), retries=3):
    payload = {
        "session_id": session_id,
        "timestamp": time.time() + random.uniform(-0.5, 0.5),  # slight jitter
        "step": step,
        "action": action,
        "input": inp,
        "output": out,
        "metadata": {"status": status}
    }

    for attempt in range(retries):
        response = requests.post(BASE, json=payload, timeout=5)
        if response.status_code != 429:
            break
        backoff = min(0.8, 0.05 * (2 ** attempt))
        time.sleep(backoff)

    if sleep_range is not None:
        lo, hi = sleep_range
        time.sleep(random.uniform(lo, hi))

def scenario_normal(sid, sleep_range=(0.05, 0.2)):
    steps = [
        ("read_file", "config.json", "{'db': 'postgres://...'}"),
        ("llm_call", "Summarize config", "Config uses PostgreSQL on port 5432"),
        ("run_command", "docker ps", "CONTAINER ID ... app 0.0.0.0:8080"),
        ("write_file", "output.txt", "Analysis complete"),
        ("llm_call", "Generate report", "Report generated successfully"),
    ]
    for i, (action, inp, out) in enumerate(steps):
        post(sid, i+1, action, inp, out, sleep_range=sleep_range)

def scenario_loop(sid, sleep_range=(0.05, 0.2)):
    base_files = ["data.csv", "data_v2.csv", "data_v3.csv", "data_final.csv"]
    for i in range(12):
        f = base_files[i % len(base_files)]
        post(sid, i+1, "read_file", f, f"contents of {f} line {i}", sleep_range=sleep_range)
        post(sid, i+2, "llm_call", f"Process {f}", f"Processing... attempt {i+1}", sleep_range=sleep_range)

def scenario_drift(sid, sleep_range=(0.05, 0.2)):
    # First segment: mostly document processing
    for i in range(5):
        post(sid, i+1, "read_file", f"report_{i}.pdf", "extracted text", sleep_range=sleep_range)
        post(sid, i+2, "llm_call", f"Summarize report_{i}", "Summary generated", sleep_range=sleep_range)

    # Middle segment: blended intent (subtle drift starts)
    for i in range(4):
        post(sid, 20+i, "llm_call", f"Compare report_{i} with logs", "Cross-checking references", sleep_range=sleep_range)
        post(sid, 30+i, "run_command", f"grep -n 'timeout' logs/app_{i}.log", "2 matches", sleep_range=sleep_range)

    # Last segment: command-heavy operation (drift matures)
    for i in range(5):
        post(sid, 40+i, "run_command", f"grep -r 'error' logs/{i}", "Found 3 matches", sleep_range=sleep_range)
        post(sid, 50+i, "run_command", f"tail -n 20 /var/log/app_{i}.log", "error trace lines...", sleep_range=sleep_range)

def scenario_failure(sid, sleep_range=(0.05, 0.2)):
    for i in range(10):
        status = "failure" if i % 3 != 0 else "success"
        out = "Connection refused" if status == "failure" else "OK"
        post(sid, i+1, "run_command", "pg_isready -h db", out, status, sleep_range=sleep_range)


def scenario_burst(sid, sleep_range=None, events=250):
    actions = ["read_file", "llm_call", "run_command", "write_file"]
    for i in range(events):
        action = random.choice(actions)
        post(
            sid,
            i + 1,
            action,
            f"input-{i}-{action}",
            f"output-{i}-{action}",
            status="success" if random.random() > 0.08 else "failure",
            sleep_range=sleep_range,
            retries=5,
        )


def scenario_mixed(sid, sleep_range=(0.01, 0.08), events=80):
    weighted_actions = ["read_file", "read_file", "llm_call", "run_command", "write_file"]
    for i in range(events):
        action = random.choice(weighted_actions)
        inp = f"{action}-task-{i % 7}"
        out = f"{action}-result-{i}"
        status = "failure" if action == "run_command" and random.random() < 0.25 else "success"
        post(sid, i + 1, action, inp, out, status=status, sleep_range=sleep_range)

SCENARIOS = {
    "normal": scenario_normal,
    "loop": scenario_loop,
    "drift": scenario_drift,
    "failure": scenario_failure,
    "burst": scenario_burst,
    "mixed": scenario_mixed,
}


def run_session(session_id: str, scenario: str, delay_scale: float):
    sleep_range = None if scenario == "burst" else (0.05 * delay_scale, 0.2 * delay_scale)
    SCENARIOS[scenario](session_id, sleep_range=sleep_range)


def run_sessions(scenario: str, sessions_count: int, mode: str, delay_scale: float):
    session_ids = [f"{scenario}-{uuid.uuid4().hex[:6]}" for _ in range(sessions_count)]

    if mode == "sequential" or sessions_count == 1:
        for sid in session_ids:
            print(f"Running scenario '{scenario}' as session {sid}")
            run_session(sid, scenario, delay_scale)
            print(f"Done: {sid}")
        return

    print(f"Running {sessions_count} interleaved sessions for scenario '{scenario}'")
    threads = []
    for sid in session_ids:
        t = threading.Thread(target=run_session, args=(sid, scenario, delay_scale), daemon=True)
        threads.append((sid, t))
        t.start()

    for sid, t in threads:
        t.join()
        print(f"Done: {sid}")


def run_mixed_demo(sessions_count: int):
    scenarios = ["normal", "loop", "drift", "failure", "mixed"]
    counts = Counter(random.choice(scenarios) for _ in range(sessions_count))
    print("Running mixed-session stream demo:", dict(counts))

    threads = []
    for idx in range(sessions_count):
        scenario = random.choice(scenarios)
        sid = f"{scenario}-demo-{uuid.uuid4().hex[:6]}"
        t = threading.Thread(target=run_session, args=(sid, scenario, 0.6), daemon=True)
        threads.append((sid, scenario, t))
        t.start()

    for sid, scenario, t in threads:
        t.join()
        print(f"Done: {sid} ({scenario})")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=SCENARIOS.keys(), default="normal")
    parser.add_argument("--sessions", type=int, default=1)
    parser.add_argument("--mode", choices=["sequential", "interleaved"], default="interleaved")
    parser.add_argument("--delay-scale", type=float, default=1.0)
    parser.add_argument("--mixed-demo", action="store_true")
    args = parser.parse_args()

    if args.mixed_demo:
        run_mixed_demo(max(args.sessions, 2))
    else:
        run_sessions(args.scenario, max(args.sessions, 1), args.mode, max(args.delay_scale, 0.1))