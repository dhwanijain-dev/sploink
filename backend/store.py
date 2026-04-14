from collections import defaultdict
from typing import Dict, List
import hashlib, json

sessions: Dict[str, List[dict]] = defaultdict(list)
seen_hashes: Dict[str, set] = defaultdict(set)

def event_hash(event: dict) -> str:
    canonical = {
        "session_id": event.get("session_id"),
        "timestamp": event.get("timestamp"),
        "step": event.get("step"),
        "action": event.get("action"),
        "input": event.get("input"),
        "output": event.get("output"),
        "metadata": event.get("metadata") or {},
    }
    key = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.md5(key.encode("utf-8")).hexdigest()

def add_event(event: dict) -> bool:
    h = event_hash(event)
    sid = event["session_id"]
    if h in seen_hashes[sid]:
        return False  # duplicate — drop silently
    seen_hashes[sid].add(h)
    sessions[sid].append(event)
    # keep sorted by timestamp, not arrival order
    sessions[sid].sort(key=lambda e: (e["timestamp"], e["step"]))
    return True