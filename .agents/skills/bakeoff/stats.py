#!/usr/bin/env python3
"""Run statistics of the bakeoff contestants, read from each harness's own session logs.

Usage: stats.py MARKER [--since ISO8601]

MARKER is the run id embedded in the shared prompt. A session counts as a contestant when its
first user message carries the marker, so the orchestrator's own session (which only quotes the
prompt later) is skipped. Every matching session is one attempt; retries show as several rows.
Prints one JSON object per attempt.
"""

import glob
import json
import os
import sys
from datetime import datetime, timezone

HOME = os.path.expanduser("~")


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def head_contains(path, marker, lines=40):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for index, line in enumerate(handle):
            if index >= lines:
                return False
            if marker in line:
                return True
    return False


def claude_attempts(marker):
    for path in glob.glob(f"{HOME}/.claude/projects/*/*.jsonl"):
        if not head_contains(path, marker, lines=5):
            continue
        times, usage, tools = [], {}, set()
        for entry in read_lines(path):
            if entry.get("timestamp"):
                times.append(entry["timestamp"])
            message = entry.get("message")
            if not isinstance(message, dict):
                continue
            if message.get("id") and message.get("usage"):
                usage[message["id"]] = message["usage"]
            if message.get("role") == "assistant" and isinstance(message.get("content"), list):
                tools.update(block["id"] for block in message["content"] if block.get("type") == "tool_use")
        contexts = [u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0) for u in usage.values()]
        yield {
            "harness": "claude",
            "session": path,
            "start": min(times),
            "end": max(times),
            "requests": len(usage),
            "tool_calls": len(tools),
            "peak_context": max(contexts, default=0),
            "output_tokens": sum(u.get("output_tokens", 0) for u in usage.values()),
            "input_tokens_total": sum(contexts),
            "cached_share": round(sum(u.get("cache_read_input_tokens", 0) for u in usage.values()) / max(sum(contexts), 1), 2),
        }


def codex_attempts(marker):
    files = glob.glob(f"{HOME}/.codex/sessions/**/rollout-*.jsonl", recursive=True)
    by_session = {}
    for path in files:
        meta = next(read_lines(path), {}).get("payload", {})
        by_session.setdefault(meta.get("session_id"), []).append((meta.get("id"), path))
    for session_id, members in by_session.items():
        main = next((path for member_id, path in members if member_id == session_id), None)
        if main is None or not head_contains(main, marker, lines=200):
            continue
        times, info, peak, tools = [], None, 0, 0
        for entry in read_lines(main):
            if entry.get("timestamp"):
                times.append(entry["timestamp"])
            payload = entry.get("payload", {})
            if payload.get("type") == "token_count" and payload.get("info"):
                info = payload["info"]
                peak = max(peak, info["last_token_usage"].get("input_tokens", 0))
            if payload.get("type") in ("function_call", "custom_tool_call", "mcp_tool_call_begin", "local_shell_call"):
                tools += 1
        total = (info or {}).get("total_token_usage", {})
        yield {
            "harness": "codex",
            "session": main,
            "start": min(times),
            "end": max(times),
            "tool_calls": tools,
            "peak_context": peak,
            "context_window": (info or {}).get("model_context_window"),
            "output_tokens": total.get("output_tokens", 0),
            "reasoning_tokens": total.get("reasoning_output_tokens", 0),
            "input_tokens_total": total.get("input_tokens", 0),
            "cached_share": round(total.get("cached_input_tokens", 0) / max(total.get("input_tokens", 0), 1), 2),
            "approval_reviews": len(members) - 1,
        }


def antigravity_attempts(marker):
    for path in glob.glob(f"{HOME}/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript_full.jsonl"):
        if not head_contains(path, marker, lines=3):
            continue
        times, steps, tools = [], [], 0
        for entry in read_lines(path):
            if entry.get("created_at"):
                times.append(entry["created_at"])
            if "output_tokens" in entry:
                steps.append(entry)
            # Antigravity logs each tool result as a GENERIC step of the model.
            if entry.get("type") == "GENERIC" and entry.get("source") == "MODEL":
                tools += 1
        contexts = [s.get("input_tokens", 0) + s.get("cache_read_tokens", 0) for s in steps]
        yield {
            "harness": "antigravity",
            "session": path,
            "start": min(times),
            "end": max(times),
            "requests": len(steps),
            "tool_calls": tools,
            "peak_context": max(contexts, default=0),
            "output_tokens": sum(s.get("output_tokens", 0) for s in steps),
            "input_tokens_total": sum(contexts),
            "cached_share": round(sum(s.get("cache_read_tokens", 0) for s in steps) / max(sum(contexts), 1), 2),
        }


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    marker = sys.argv[1]
    since = parse_time(sys.argv[sys.argv.index("--since") + 1]) if "--since" in sys.argv else datetime.min.replace(tzinfo=timezone.utc)
    attempts = [a for source in (claude_attempts, codex_attempts, antigravity_attempts) for a in source(marker) if parse_time(a["start"]) >= since]
    for attempt in sorted(attempts, key=lambda a: (a["harness"], a["start"])):
        attempt["duration_seconds"] = round((parse_time(attempt["end"]) - parse_time(attempt["start"])).total_seconds())
        print(json.dumps(attempt))


if __name__ == "__main__":
    main()
