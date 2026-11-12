"""Traces one user program. Runs only inside the sandboxed child process.

Usage: python -I tracer.py <code_path> <out_path> <max_events> <stdout_cap> <memory_mb> <max_trace_bytes>

Writes JSON lines to <out_path>, flushed per record so the parent can read a
partial trace after killing a timed-out child:
    {"k": "e", ...}   one trace event
    {"k": "o", "s"}   a chunk of captured stdout
    {"k": "t"}        the event cap or trace size cap was reached; recording stopped
    {"k": "d", ...}   final record: error, truncated, stats

Performance note: tracemalloc must stay on for the memory limit and the peak
memory counter, and under it every small allocation costs about a microsecond.
The per-step path therefore builds JSON text by hand, reuses the text of values
that did not change, and avoids per-element temporaries.
"""

import builtins
import json
import os
import sys
import time
import tracemalloc

# Isolated mode (-I) leaves the script's folder off sys.path.
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import serialize as _ser  # noqa: E402

sys.path.remove(_HERE)

USER_FILE = "<user_code>"
STDIN_MESSAGE = "Input must be defined in the code. This tool does not read stdin."
STACK_CAP = 50
MEMORY_CHECK_EVERY = 1000

_FRAME = '{"func":%s,"line":%d}'
_EVENT = (
    '{"k":"e","step":%d,"line":%d,"kind":"%s","func":%s,"depth":%d,'
    '"locals":{%s},"stack":[%s],"stdout_len":%d'
)
_PLAIN = (int, str, bool, float, type(None))

_real_open = builtins.open


class StdinNotSupported(BaseException):
    pass


class _Writer:
    def __init__(self, path):
        self._file = _real_open(path, "w", encoding="utf-8")
        self.size = 0

    def write_text(self, line):
        self._file.write(line)
        self._file.flush()
        self.size += len(line)

    def write(self, record):
        self.write_text(json.dumps(record, separators=(",", ":")) + "\n")


class _Stdout:
    encoding = "utf-8"

    def __init__(self, writer, cap):
        self._writer = writer
        self._cap = cap
        self.length = 0  # UTF-16 units, so the browser can slice the string

    def write(self, text):
        if not isinstance(text, str):
            raise TypeError("write() argument must be str, not " + type(text).__name__)
        room = self._cap - self.length
        if room > 0 and text:
            chunk = text[:room]
            self._writer.write({"k": "o", "s": chunk})
            self.length += len(chunk.encode("utf-16-le", "surrogatepass")) // 2
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False

    def writable(self):
        return True


class _NoStdin:
    def __init__(self, fail):
        self._fail = fail

    def read(self, *args):
        self._fail()

    def readline(self, *args):
        self._fail()

    def readlines(self, *args):
        self._fail()

    def fileno(self):
        self._fail()

    def __iter__(self):
        self._fail()

    def __next__(self):
        self._fail()

    def isatty(self):
        return False

    @property
    def buffer(self):
        return self


def _user_line_from_frame(frame):
    while frame is not None:
        if frame.f_code.co_filename == USER_FILE:
            return frame.f_lineno
        frame = frame.f_back
    return None


def _user_line_from_traceback(tb, recursion=False):
    line = caller_line = None
    not_started = False
    while tb is not None:
        code = tb.tb_frame.f_code
        if code.co_filename == USER_FILE:
            caller_line, line = line, tb.tb_lineno
            not_started = tb.tb_lineno == code.co_firstlineno
        tb = tb.tb_next
    # The recursion limit is hit while entering a frame, before any of its lines
    # run, so the innermost frame points at its `def` line. Report the call site.
    if recursion and not_started and caller_line is not None:
        return caller_line
    return line


def _encode(snap, cached):
    """JSON text for a container snapshot, plus per-element texts for a list of
    containers (a DP table) so rows that did not change are not encoded again."""
    if snap.get("t") == "list":
        elements = snap["v"]
        if elements and dict in set(map(type, elements)):
            old_texts = cached[3] if cached is not None else None
            old_elements = cached[1]["v"] if old_texts is not None else ()
            reusable = len(old_elements)
            texts = [
                old_texts[i] if i < reusable and old_elements[i] == x else _ser.to_json(x)
                for i, x in enumerate(elements)
            ]
            return '{"t":"list","v":[%s],"len":%d}' % (",".join(texts), snap["len"]), texts
    return _ser.to_json(snap), None


class _Tracer:
    def __init__(self, writer, out, max_events, max_trace_bytes, memory_bytes, on_memory_exceeded):
        self._writer = writer
        self._out = out
        self._max_events = max_events
        self._max_trace_bytes = max_trace_bytes
        self._memory_bytes = memory_bytes
        self._on_memory_exceeded = on_memory_exceeded
        self.steps = 0
        self.lines = 0
        self.calls = 0
        self.max_depth = 0
        self.writes = 0
        self.truncated = False
        self._ticks = 0
        self._guard = self._guard_step  # bound once: no allocation per event
        # Frame entries: [func, line, ids of values first seen in this frame,
        #                 func as JSON, JSON of the frames below (capped)]
        self._stack = []
        # id -> (value, snapshot, JSON text, per-element texts). Holding the
        # value pins its id, so an entry can never describe a different object.
        self._values = {}
        # id -> (changed paths, JSON text) for the event being recorded, so a
        # value reachable under two names is snapshotted and counted once.
        self._seen = {}

    def __call__(self, frame, event, arg):
        if self.truncated:  # frames entered before truncation still call this
            return self._guard(frame, event, arg)
        code = frame.f_code
        if code.co_filename != USER_FILE:
            return None
        stack = self._stack
        if event == "call":
            below = ",".join([_FRAME % (e[3], e[1]) for e in stack[1 - STACK_CAP :]])
            stack.append(
                [code.co_name, frame.f_lineno, set(), _ser.to_json(code.co_name), below]
            )
            if code.co_name != "<module>":
                self.calls += 1
            if len(stack) - 1 > self.max_depth:
                self.max_depth = len(stack) - 1
        elif event == "line":
            self.lines += 1
        if not stack:
            return self
        # A module's entry event reports line 0; show its first line instead.
        line = frame.f_lineno or code.co_firstlineno
        stack[-1][1] = line
        self._record(frame, event, arg, line)
        if event == "return":
            for oid in stack.pop()[2]:
                self._values.pop(oid, None)
        if self.steps >= self._max_events or self._writer.size >= self._max_trace_bytes:
            # Stop recording, but keep enforcing the memory limit.
            self.truncated = True
            self._writer.write({"k": "t"})
            self._values.clear()
            sys.settrace(self._guard)
            return self._guard
        if (
            self.steps % MEMORY_CHECK_EVERY == 0
            and tracemalloc.get_traced_memory()[0] > self._memory_bytes
        ):
            self._on_memory_exceeded(frame.f_lineno)
        return self

    def _guard_step(self, frame, event, arg):
        """Trace function used after recording stops: memory check only."""
        if frame.f_code.co_filename != USER_FILE:
            return None
        self._ticks += 1
        if (
            self._ticks % MEMORY_CHECK_EVERY == 0
            and tracemalloc.get_traced_memory()[0] > self._memory_bytes
        ):
            self._on_memory_exceeded(frame.f_lineno)
        return self._guard

    def _scope(self, items, owner, changes):
        """JSON object body for one scope's variables."""
        values = self._values
        seen = self._seen
        owned = owner[2]
        present = set()
        parts = []
        for name, value in items:
            if _ser.skip_var(name, value):
                continue
            if type(value) in _PLAIN:
                text = _ser.to_json(_ser.serialize(value))
            else:
                oid = id(value)
                present.add(oid)
                hit = seen.get(oid)
                if hit is None:
                    snap = _ser.serialize(value)
                    cached = values.get(oid)
                    paths = ()
                    if type(snap) is not dict:
                        text = _ser.to_json(snap)
                    elif cached is not None and cached[1] == snap:
                        text = cached[2]
                    else:
                        if cached is None:
                            owned.add(oid)
                        elif snap.get("t") == "list" and cached[1].get("t") == "list":
                            paths, writes = _ser.diff_lists(cached[1], snap)
                            self.writes += writes
                        text, element_texts = _encode(snap, cached)
                        values[oid] = (value, snap, text, element_texts)
                    hit = seen[oid] = (paths, text)
                paths, text = hit
                if paths and name not in changes:
                    changes[name] = paths
            parts.append(_ser.to_json(name) + ":" + text)
            if len(parts) >= _ser.MAX_ITEMS:
                break
        # Values this frame introduced that no variable refers to any more.
        if not owned <= present:
            for oid in owned - present:
                values.pop(oid, None)
            owned &= present
        return ",".join(parts)

    def _record(self, frame, event, arg, line):
        self._seen = {}
        stack = self._stack
        entry = stack[-1]
        changes = {}
        frame_locals = frame.f_locals
        top = _FRAME % (entry[3], entry[1])
        parts = [
            _EVENT
            % (
                self.steps,
                line,
                event,
                entry[3],
                len(stack) - 1,
                self._scope(list(frame_locals.items()), entry, changes),
                entry[4] + "," + top if entry[4] else top,
                self._out.length,
            )
        ]
        if frame_locals is not frame.f_globals:
            parts.append(
                ',"globals":{%s}'
                % self._scope(list(frame.f_globals.items()), stack[0], changes)
            )
        if changes:
            parts.append(',"changes":' + json.dumps(changes, separators=(",", ":")))
        else:
            parts.append(',"changes":{}')
        if event == "return":
            parts.append(',"return_value":' + _ser.to_json(_ser.serialize(arg)))
        elif event == "exception":
            exc = {"type": arg[0].__name__, "message": _ser._clip(str(arg[1]))}
            parts.append(',"exc":' + json.dumps(exc))
        parts.append("}\n")
        self._writer.write_text("".join(parts))
        self.steps += 1


def _apply_rlimit(memory_mb):
    try:
        import resource

        limit = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    except (ImportError, ValueError, OSError):
        pass  # Windows, or a platform that refuses the limit: soft check only


def main(argv):
    code_path, out_path = argv[1], argv[2]
    max_events, stdout_cap, memory_mb = int(argv[3]), int(argv[4]), int(argv[5])
    max_trace_bytes = int(argv[6])

    writer = _Writer(out_path)
    with _real_open(code_path, encoding="utf-8") as handle:
        source = handle.read()

    out = _Stdout(writer, stdout_cap)
    memory_message = "memory limit exceeded (%dMB)" % memory_mb
    started = time.perf_counter()

    def finish(error):
        peak = tracemalloc.get_traced_memory()[1] if tracemalloc.is_tracing() else 0
        writer.write(
            {
                "k": "d",
                "error": error,
                "truncated": tracer.truncated,
                "stats": {
                    "lines_executed": tracer.lines,
                    "function_calls": tracer.calls,
                    "max_recursion_depth": tracer.max_depth,
                    "array_writes": tracer.writes,
                    "peak_memory_kb": peak // 1024,
                    "wall_time_ms": int((time.perf_counter() - started) * 1000),
                },
            }
        )

    def memory_exceeded(line):
        sys.settrace(None)
        finish({"type": "MemoryLimitExceeded", "message": memory_message, "line": line})
        os._exit(0)

    tracer = _Tracer(
        writer, out, max_events, max_trace_bytes, memory_mb * 1024 * 1024, memory_exceeded
    )

    try:
        code = compile(source, USER_FILE, "exec")
    except SyntaxError as exc:
        finish({"type": type(exc).__name__, "message": exc.msg, "line": exc.lineno})
        return
    except Exception as exc:
        finish({"type": type(exc).__name__, "message": str(exc), "line": None})
        return

    stdin_use = {"line": None, "used": False}

    def no_stdin(*args, **kwargs):
        if not stdin_use["used"]:
            stdin_use["used"] = True
            stdin_use["line"] = _user_line_from_frame(sys._getframe(1))
        raise StdinNotSupported(STDIN_MESSAGE)

    def guarded_open(file, *args, **kwargs):
        if type(file) is int and file == 0:
            no_stdin()
        return _real_open(file, *args, **kwargs)

    builtins.input = no_stdin
    builtins.open = guarded_open
    sys.stdin = _NoStdin(no_stdin)
    sys.stdout = out
    _apply_rlimit(memory_mb)

    error = None
    user_globals = {"__name__": "__main__", "__builtins__": builtins}
    tracemalloc.start()
    started = time.perf_counter()
    sys.settrace(tracer)
    try:
        exec(code, user_globals)
    except (SystemExit, StdinNotSupported):
        pass
    except MemoryError as exc:
        error = {
            "type": "MemoryLimitExceeded",
            "message": memory_message,
            "line": _user_line_from_traceback(exc.__traceback__),
        }
    except BaseException as exc:
        error = {
            "type": type(exc).__name__,
            "message": _ser._clip(str(exc)),
            "line": _user_line_from_traceback(
                exc.__traceback__, recursion=isinstance(exc, RecursionError)
            ),
        }
    finally:
        sys.settrace(None)

    if stdin_use["used"]:
        error = {
            "type": "StdinNotSupported",
            "message": STDIN_MESSAGE,
            "line": stdin_use["line"],
        }
    finish(error)


if __name__ == "__main__":
    main(sys.argv)
