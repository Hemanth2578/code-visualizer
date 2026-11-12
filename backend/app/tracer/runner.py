"""Runs user code in a separate, isolated Python process and collects its trace."""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .. import config

TRACER_PATH = Path(__file__).with_name("tracer.py")

log = logging.getLogger(__name__)


def _read_records(path: Path):
    events, stdout, truncated, done = [], [], False, None
    try:
        handle = open(path, encoding="utf-8")
    except FileNotFoundError:
        return events, "", truncated, done
    with handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue  # last line cut short by a kill
            kind = record.pop("k", None)
            if kind == "e":
                events.append(record)
            elif kind == "o":
                stdout.append(record["s"])
            elif kind == "t":
                truncated = True
            elif kind == "d":
                done = record
    return events, "".join(stdout), truncated, done


def _stats_from_events(events, wall_time_ms):
    """Counters for a run that ended without a final record (timeout or crash)."""
    return {
        "lines_executed": sum(1 for e in events if e["kind"] == "line"),
        "function_calls": sum(
            1 for e in events if e["kind"] == "call" and e["func"] != "<module>"
        ),
        "max_recursion_depth": max((e["depth"] for e in events), default=0),
        "array_writes": sum(len(p) for e in events for p in e["changes"].values()),
        "peak_memory_kb": None,
        "wall_time_ms": wall_time_ms,
    }


def run_code(code: str) -> dict:
    """Trace `code` and return a dict shaped like models.RunResponse. Never raises for user-code failures."""
    max_events = config.max_events()
    timeout_s = config.timeout_s()

    with tempfile.TemporaryDirectory(prefix="codeviz_", ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp)
        code_path = tmp_path / "user_code.py"
        out_path = tmp_path / "trace.jsonl"
        code_path.write_bytes(code.encode("utf-8", "replace"))

        command = [
            sys.executable,
            "-I",
            str(TRACER_PATH),
            str(code_path),
            str(out_path),
            str(max_events),
            str(config.STDOUT_CAP_CHARS),
            str(config.MEMORY_CAP_MB),
            str(config.MAX_TRACE_BYTES),
        ]
        started = time.perf_counter()
        with open(tmp_path / "stderr.txt", "wb") as stderr:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=stderr,
                cwd=tmp,
            )
            try:
                process.wait(timeout=timeout_s)
                timed_out = False
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                timed_out = True
        wall_time_ms = int((time.perf_counter() - started) * 1000)

        events, stdout, truncated, done = _read_records(out_path)
        if done is None and not timed_out:
            tail = (tmp_path / "stderr.txt").read_bytes()[-2000:]
            log.warning(
                "tracer exited with code %s and no result: %s",
                process.returncode,
                tail.decode("utf-8", "replace"),
            )

    last_line = events[-1]["line"] if events else None
    if timed_out:
        error = {
            "type": "Timeout",
            "message": f"Time limit exceeded: the program did not finish within {timeout_s:g}s.",
            "line": last_line,
        }
    elif done is None:
        error = {
            "type": "ExecutionFailed",
            "message": f"The program stopped unexpectedly (exit code {process.returncode}).",
            "line": last_line,
        }
    else:
        error = done["error"]

    if done is not None and not timed_out:
        stats = done["stats"]
        truncated = truncated or done["truncated"]
    else:
        stats = _stats_from_events(events, wall_time_ms)

    return {
        "events": events,
        "stdout": stdout,
        "error": error,
        "stats": stats,
        "truncated": truncated,
    }
