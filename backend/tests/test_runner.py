import textwrap
import time

from app.tracer.runner import run_code

STDIN_MESSAGE = "Input must be defined in the code. This tool does not read stdin."


def run(code):
    return run_code(textwrap.dedent(code).lstrip("\n"))


def test_simple_loop():
    result = run(
        """
        total = 0
        for i in range(5):
            total += i
        """
    )
    assert result["error"] is None
    assert result["truncated"] is False
    events = result["events"]
    assert [e["step"] for e in events] == list(range(len(events)))
    assert events[0]["kind"] == "call"
    assert events[-1]["kind"] == "return"
    assert events[-1]["locals"]["total"] == 10
    assert {e["func"] for e in events} == {"<module>"}
    assert {e["depth"] for e in events} == {0}
    assert result["stats"]["lines_executed"] == 12
    assert result["stats"]["function_calls"] == 0


def test_line_numbers_match_source():
    result = run(
        """
        a = 1
        b = 2
        """
    )
    lines = [e["line"] for e in result["events"] if e["kind"] == "line"]
    assert lines == [1, 2]
    assert all(e["line"] >= 1 for e in result["events"])
    assert all(f["line"] >= 1 for e in result["events"] for f in e["stack"])


def test_recursion_factorial():
    result = run(
        """
        def fact(n):
            if n <= 1:
                return 1
            return n * fact(n - 1)

        print(fact(5))
        """
    )
    assert result["error"] is None
    assert result["stdout"] == "120\n"
    stats = result["stats"]
    assert stats["function_calls"] == 5
    assert stats["max_recursion_depth"] == 5
    returns = [
        e["return_value"]
        for e in result["events"]
        if e["kind"] == "return" and e["func"] == "fact"
    ]
    assert returns == [1, 2, 6, 24, 120]
    deepest = max(result["events"], key=lambda e: e["depth"])
    assert [f["func"] for f in deepest["stack"]] == ["<module>"] + ["fact"] * 5


def test_globals_only_inside_functions():
    result = run(
        """
        data = [1, 2]

        def f(x):
            return x + 1

        f(1)
        """
    )
    inside = [e for e in result["events"] if e["func"] == "f"]
    outside = [e for e in result["events"] if e["func"] == "<module>"]
    assert inside and all("data" in e["globals"] for e in inside)
    assert all(e["locals"] == {"x": 1} for e in inside)
    assert all("globals" not in e for e in outside)


def test_print_output_and_stdout_len():
    result = run(
        """
        print("a")
        print("bc")
        """
    )
    assert result["stdout"] == "a\nbc\n"
    lens = [e["stdout_len"] for e in result["events"]]
    assert lens == sorted(lens)
    assert lens[0] == 0
    assert lens[-1] == len(result["stdout"])


def test_stdout_is_capped_at_64kb():
    result = run('print("x" * 100000)')
    assert result["error"] is None
    assert len(result["stdout"]) == 64 * 1024


def test_exception_mid_run():
    result = run(
        """
        x = 1
        y = x / 0
        z = 3
        """
    )
    assert result["error"] == {
        "type": "ZeroDivisionError",
        "message": "division by zero",
        "line": 2,
    }
    kinds = [e["kind"] for e in result["events"]]
    assert "exception" in kinds
    exc_event = next(e for e in result["events"] if e["kind"] == "exception")
    assert exc_event["exc"]["type"] == "ZeroDivisionError"
    assert "z" not in result["events"][-1]["locals"]


def test_syntax_error():
    result = run(
        """
        x = 1
        y = (
        """
    )
    assert result["error"]["type"] == "SyntaxError"
    assert result["error"]["line"] == 2
    assert result["events"] == []


def test_recursion_limit_error():
    result = run(
        """
        def f(n):
            return f(n + 1)

        f(0)
        """
    )
    assert result["error"]["type"] == "RecursionError"
    assert result["error"]["line"] == 2
    assert len(result["events"][-1]["stack"]) <= 50


def test_event_cap_truncates_and_program_still_finishes():
    result = run(
        """
        i = 0
        while i < 100000:
            i += 1
        print("done")
        """
    )
    assert result["truncated"] is True
    assert len(result["events"]) == 20000
    assert result["error"] is None
    assert result["stdout"] == "done\n"


def test_infinite_loop_times_out_under_six_seconds():
    started = time.perf_counter()
    result = run(
        """
        while True:
            pass
        """
    )
    elapsed = time.perf_counter() - started
    assert elapsed < 6
    assert result["error"]["type"] == "Timeout"
    assert result["truncated"] is True
    assert len(result["events"]) == 20000
    assert result["stats"]["lines_executed"] > 0


def test_env_overrides_for_cap_and_timeout(monkeypatch):
    monkeypatch.setenv("CODEVIZ_MAX_EVENTS", "50")
    monkeypatch.setenv("CODEVIZ_TIMEOUT_S", "1")
    started = time.perf_counter()
    result = run(
        """
        import time
        for i in range(100):
            pass
        time.sleep(30)
        """
    )
    assert time.perf_counter() - started < 3
    assert len(result["events"]) == 50
    assert result["truncated"] is True
    assert result["error"]["type"] == "Timeout"


def test_trace_size_cap_truncates_large_snapshots(monkeypatch):
    monkeypatch.setattr("app.config.MAX_TRACE_BYTES", 300_000)
    result = run(
        """
        dp = [[0] * 50 for _ in range(50)]
        for i in range(50):
            for j in range(50):
                dp[i][j] = i + j
        print(dp[-1][-1])
        """
    )
    assert result["truncated"] is True
    assert result["error"] is None
    assert 0 < len(result["events"]) < 500
    assert result["stdout"] == "98\n"


def test_input_is_rejected():
    result = run(
        """
        x = 1
        n = int(input())
        """
    )
    assert result["error"] == {
        "type": "StdinNotSupported",
        "message": STDIN_MESSAGE,
        "line": 2,
    }


def test_sys_stdin_is_rejected():
    for reader in ("sys.stdin.readline()", "sys.stdin.read()", "sys.stdin.buffer.read()", "open(0).read()"):
        result = run(f"import sys\ndata = {reader}\n")
        assert result["error"]["message"] == STDIN_MESSAGE, reader
        assert result["error"]["line"] == 2, reader


def test_stdin_alias_is_rejected_even_when_swallowed():
    result = run(
        """
        import sys
        input = sys.stdin.readline
        try:
            n = input()
        except:
            n = 0
        """
    )
    assert result["error"]["message"] == STDIN_MESSAGE


def test_tree_node_serialization():
    result = run(
        """
        class TreeNode:
            def __init__(self, val, left=None, right=None):
                self.val = val
                self.left = left
                self.right = right

        root = TreeNode(1, TreeNode(2), TreeNode(3))
        """
    )
    root = result["events"][-1]["locals"]["root"]
    assert root["t"] == "obj"
    assert root["cls"] == "TreeNode"
    assert root["v"]["left"]["v"]["val"] == 2
    assert root["v"]["right"]["v"]["val"] == 3
    assert "TreeNode" not in result["events"][-1]["locals"]


def test_list_writes_report_changed_indices():
    result = run(
        """
        arr = [3, 1, 2]
        arr[0], arr[1] = arr[1], arr[0]
        arr[2] = 9
        """
    )
    changes = [e["changes"] for e in result["events"] if e["changes"]]
    assert changes == [{"arr": [[0], [1]]}, {"arr": [[2]]}]
    assert result["stats"]["array_writes"] == 3


def test_2d_list_write_reports_cell():
    result = run(
        """
        dp = [[0] * 3 for _ in range(2)]
        dp[1][2] = 5
        """
    )
    changes = [e["changes"] for e in result["events"] if e["changes"]]
    assert changes[-1] == {"dp": [[1, 2]]}


def test_aliased_list_is_counted_once():
    result = run(
        """
        arr = [1, 2, 3]

        def bump(a):
            a[0] = 99
            return a

        bump(arr)
        """
    )
    assert result["stats"]["array_writes"] == 1
    change = next(e["changes"] for e in result["events"] if e["changes"])
    assert change == {"a": [[0]], "arr": [[0]]}


def test_only_user_code_is_traced():
    result = run(
        """
        import json
        text = json.dumps({"a": [1, 2]})
        """
    )
    assert result["error"] is None
    assert {e["func"] for e in result["events"]} == {"<module>"}


def test_sys_exit_is_a_clean_finish():
    result = run(
        """
        import sys
        print("bye")
        sys.exit(0)
        """
    )
    assert result["error"] is None
    assert result["stdout"] == "bye\n"


def test_main_guard_runs():
    result = run(
        """
        if __name__ == "__main__":
            print("ran")
        """
    )
    assert result["stdout"] == "ran\n"


def test_soft_memory_limit():
    result = run(
        """
        data = []
        for i in range(5000):
            data.append("x" * (200000 + i % 2))
        """
    )
    assert result["error"]["type"] == "MemoryLimitExceeded"
    assert result["error"]["message"] == "memory limit exceeded (256MB)"


def test_memory_limit_still_enforced_after_recording_stops(monkeypatch):
    monkeypatch.setenv("CODEVIZ_MAX_EVENTS", "20")
    result = run(
        """
        data = []
        for i in range(5000):
            data.append("x" * (200000 + i % 2))
        """
    )
    assert result["truncated"] is True
    assert len(result["events"]) == 20
    assert result["error"]["type"] == "MemoryLimitExceeded"


def test_child_crash_is_a_clean_error():
    result = run(
        """
        import os
        os._exit(3)
        """
    )
    assert result["error"]["type"] == "ExecutionFailed"
    assert "3" in result["error"]["message"]
