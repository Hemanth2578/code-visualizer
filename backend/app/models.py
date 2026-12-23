"""Request and response schemas for the API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Complexity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    best: str
    average: str
    worst: str


class Algorithm(BaseModel):
    """One catalog entry. The complexities are reference values for the named
    algorithm, not a measurement of the user's code."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    category: str
    view: Literal["array", "table", "recursion", "graph", "tree"]
    time: Complexity
    space: str
    note: str
    # Variable names the view binds to when they exist in the user's code.
    var_hints: list[str]
    # A runnable reference program for this algorithm, loaded into the editor
    # when the algorithm is selected. Filled in by the catalog loader.
    example: str = ""


class PageContent(BaseModel):
    """The text of one algorithm's page, kept apart from the catalog so the
    /api/algorithms payload does not change. The page's complexities and example
    come from the catalog entry with the same id."""

    model_config = ConfigDict(extra="forbid")

    # The meta description, which search results show under the title.
    description: str = Field(min_length=110, max_length=160)
    summary: str
    how_it_works: list[str] = Field(min_length=3)
    use_when: str


class RunRequest(BaseModel):
    code: str


class StackFrame(BaseModel):
    func: str
    line: int


class ExceptionInfo(BaseModel):
    type: str
    message: str


class Event(BaseModel):
    step: int
    line: int
    kind: Literal["call", "line", "return", "exception"]
    func: str
    depth: int
    # Serialized values; see app/tracer/serialize.py for the wire format.
    locals: dict[str, Any]
    # Module-level variables. Present only when the current frame is a function.
    globals: dict[str, Any] | None = None
    # Innermost 50 frames, outermost first.
    stack: list[StackFrame]
    stdout_len: int
    # Variable name -> index paths changed since the previous step: [i] or [i, j].
    changes: dict[str, list[list[int]]] = Field(default_factory=dict)
    # Present on "return" events.
    return_value: Any = None
    # Present on "exception" events.
    exc: ExceptionInfo | None = None


class Stats(BaseModel):
    lines_executed: int
    function_calls: int
    max_recursion_depth: int
    array_writes: int
    # None when the run was killed before it could report.
    peak_memory_kb: int | None
    wall_time_ms: int


class RunError(BaseModel):
    type: str
    message: str
    line: int | None = None


class RunResponse(BaseModel):
    events: list[Event]
    stdout: str
    error: RunError | None = None
    stats: Stats
    truncated: bool
