from typing import List, Dict
from collections import Counter
import math
from difflib import SequenceMatcher

try:
    from Levenshtein import ratio as _levenshtein_ratio  # type: ignore[import-not-found]
except ImportError:
    _levenshtein_ratio = None


def ratio(a: str, b: str) -> float:
    if _levenshtein_ratio is not None:
        return _levenshtein_ratio(a, b)
    return SequenceMatcher(None, a, b).ratio()

DETECTION_CONFIG = {
    "loop_window": 5,
    "loop_threshold": 0.82,
    "drift_window_size": 0.4,
    "drift_jsd_threshold": 0.3,
    "failure_consec_threshold": 3,
    "failure_rate_threshold": 0.5,
}


def get_detection_config() -> dict:
    return dict(DETECTION_CONFIG)


def update_detection_config(changes: dict) -> dict:
    if "loop_window" in changes and changes["loop_window"] is not None:
        DETECTION_CONFIG["loop_window"] = max(2, int(changes["loop_window"]))

    if "loop_threshold" in changes and changes["loop_threshold"] is not None:
        DETECTION_CONFIG["loop_threshold"] = min(1.0, max(0.0, float(changes["loop_threshold"])))

    if "drift_window_size" in changes and changes["drift_window_size"] is not None:
        DETECTION_CONFIG["drift_window_size"] = min(0.5, max(0.1, float(changes["drift_window_size"])))

    if "drift_jsd_threshold" in changes and changes["drift_jsd_threshold"] is not None:
        DETECTION_CONFIG["drift_jsd_threshold"] = min(1.0, max(0.0, float(changes["drift_jsd_threshold"])))

    if "failure_consec_threshold" in changes and changes["failure_consec_threshold"] is not None:
        DETECTION_CONFIG["failure_consec_threshold"] = max(1, int(changes["failure_consec_threshold"]))

    if "failure_rate_threshold" in changes and changes["failure_rate_threshold"] is not None:
        DETECTION_CONFIG["failure_rate_threshold"] = min(1.0, max(0.0, float(changes["failure_rate_threshold"])))

    return get_detection_config()


def _render_summary(status: str, metrics: dict, issues: List[dict]) -> str:
    total_steps = metrics.get("total_steps", 0)
    success_rate = int(round(metrics.get("success_rate", 0) * 100))
    failure_count = metrics.get("failure_count", 0)
    action_dist = metrics.get("action_distribution", {})
    top_action = max(action_dist, key=action_dist.get) if action_dist else None

    if status == "healthy":
        return (
            f"Session remained healthy across {total_steps} steps with {success_rate}% successful outcomes"
            + (f", mainly focused on '{top_action}' actions." if top_action else ".")
        )

    issue_names = [issue.get("type", "issue") for issue in issues]
    issue_part = ", ".join(issue_names)
    return (
        f"Session shows {status} behavior over {total_steps} steps ({success_rate}% success, "
        f"{failure_count} failures) with detected issues: {issue_part}."
    )


def _render_insights(metrics: dict, issues: List[dict]) -> List[str]:
    insights = []
    total_steps = metrics.get("total_steps", 0)
    success_rate = int(round(metrics.get("success_rate", 0) * 100))
    action_dist = metrics.get("action_distribution", {})

    insights.append(f"Processed {total_steps} events with an overall success rate of {success_rate}%.")

    if action_dist:
        top_actions = sorted(action_dist.items(), key=lambda x: x[1], reverse=True)[:2]
        top_actions_text = ", ".join(f"{name} ({count})" for name, count in top_actions)
        insights.append(f"Most frequent actions: {top_actions_text}.")

    for issue in issues:
        detail = issue.get("detail")
        if detail:
            insights.append(f"{issue.get('type', 'issue').capitalize()}: {detail}.")

    return insights

def analyze_session(events: List[dict]) -> dict:
    if not events:
        return {
            "status": "healthy",
            "issues": [],
            "metrics": {},
            "summary": "No events captured yet for this session.",
            "insights": ["Ingest events to generate behavior and risk analysis."],
        }

    metrics = compute_metrics(events)
    issues = []

    loop = detect_loop(events)
    drift = detect_drift(events)
    failure = detect_failure(events)

    if loop["detected"]:   issues.append(loop)
    if drift["detected"]:  issues.append(drift)
    if failure["detected"]: issues.append(failure)

    status = "healthy"
    if failure["detected"]: status = "failing"
    elif loop["detected"]:  status = "looping"
    elif drift["detected"]: status = "drifting"

    summary = _render_summary(status, metrics, issues)
    insights = _render_insights(metrics, issues)

    return {
        "status": status,
        "issues": issues,
        "metrics": metrics,
        "summary": summary,
        "insights": insights,
    }


def compute_metrics(events):
    total = len(events)
    successes = sum(1 for e in events if e.get("metadata", {}).get("status") == "success")
    failures = total - successes
    action_dist = Counter(e["action"] for e in events)
    return {
        "total_steps": total,
        "success_count": successes,
        "failure_count": failures,
        "success_rate": round(successes / total, 2) if total else 0,
        "action_distribution": dict(action_dist)
    }


def detect_loop(events, window=None, threshold=None) -> dict:
    """
    Sliding window: compare each window of N steps to the previous window.
    Use Levenshtein ratio on a fingerprint string (action + input[:40]).
    Threshold 0.82: catches near-duplicates with slight input variation.
    Below 0.7 is normal repeated action types (e.g. multiple llm_calls).
    """
    loop_window = DETECTION_CONFIG["loop_window"] if window is None else window
    loop_threshold = DETECTION_CONFIG["loop_threshold"] if threshold is None else threshold

    if len(events) < loop_window * 2:
        return {"type": "loop", "detected": False}

    fingerprints = [f"{e['action']}:{(e.get('input') or '')[:40]}" for e in events]
    max_sim = 0.0
    for i in range(loop_window, len(fingerprints)):
        a = " | ".join(fingerprints[i-loop_window:i])
        b = " | ".join(fingerprints[i-loop_window+1:i+1])
        sim = ratio(a, b)
        max_sim = max(max_sim, sim)

    detected = max_sim >= loop_threshold
    return {
        "type": "loop",
        "detected": detected,
        "confidence": round(max_sim, 2),
        "detail": f"Window similarity {max_sim:.0%} (threshold {loop_threshold:.0%})"
    }


def detect_drift(events, window_size=None, jsd_threshold=None) -> dict:
    """
    Split session into first 40% and last 40% of steps.
    Compare action distributions using Jensen-Shannon divergence.
    JS divergence > 0.3 indicates meaningful intent shift.
    Also flags if dominant action changes between halves.
    """
    drift_window_size = DETECTION_CONFIG["drift_window_size"] if window_size is None else window_size
    drift_jsd_threshold = DETECTION_CONFIG["drift_jsd_threshold"] if jsd_threshold is None else jsd_threshold

    n = len(events)
    if n < 8:
        return {"type": "drift", "detected": False}

    split = int(n * drift_window_size)
    early = Counter(e["action"] for e in events[:split])
    late  = Counter(e["action"] for e in events[n-split:])
    actions = list(set(early) | set(late))

    def to_dist(c):
        total = sum(c.values()) or 1
        return [c.get(a, 0) / total for a in actions]

    def js_divergence(p, q):
        m = [(pi+qi)/2 for pi,qi in zip(p,q)]
        def kl(a, b): return sum(ai * math.log(ai/bi) for ai,bi in zip(a,b) if ai > 0 and bi > 0)
        return (kl(p,m) + kl(q,m)) / 2

    p, q = to_dist(early), to_dist(late)
    jsd = js_divergence(p, q)
    dominant_early = early.most_common(1)[0][0] if early else None
    dominant_late  = late.most_common(1)[0][0]  if late  else None
    action_changed = dominant_early != dominant_late

    detected = jsd > drift_jsd_threshold or action_changed
    return {
        "type": "drift",
        "detected": detected,
        "confidence": round(min(jsd / 0.5, 1.0), 2),
        "detail": (
            f"JS divergence {jsd:.2f} (threshold {drift_jsd_threshold:.2f}); "
            f"dominant action {dominant_early}→{dominant_late}"
        )
    }


def detect_failure(events, consec_threshold=None, rate_threshold=None) -> dict:
    """
    Two signals combined with OR:
    1. Run-length: 3+ consecutive failures (agent stuck retrying)
    2. Rate: failure rate > 50% over entire session
    Consecutive threshold of 3 avoids false positives from single transient errors.
    """
    failure_consec_threshold = (
        DETECTION_CONFIG["failure_consec_threshold"] if consec_threshold is None else consec_threshold
    )
    failure_rate_threshold = (
        DETECTION_CONFIG["failure_rate_threshold"] if rate_threshold is None else rate_threshold
    )

    statuses = [e.get("metadata", {}).get("status", "success") for e in events]
    failure_rate = statuses.count("failure") / len(statuses) if statuses else 0

    max_run = cur_run = 0
    for s in statuses:
        if s == "failure": cur_run += 1; max_run = max(max_run, cur_run)
        else: cur_run = 0

    consec_fail = max_run >= failure_consec_threshold
    high_rate = failure_rate >= failure_rate_threshold

    detected = consec_fail or high_rate
    return {
        "type": "failure",
        "detected": detected,
        "confidence": round(max(failure_rate, max_run / 10), 2),
        "detail": (
            f"Max consecutive failures: {max_run} (threshold {failure_consec_threshold}), "
            f"failure rate: {failure_rate:.0%} (threshold {failure_rate_threshold:.0%})"
        )
    }