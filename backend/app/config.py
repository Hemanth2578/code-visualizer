"""Execution limits and the public site URL. The event cap, timeout and site URL
can be overridden with env vars."""

import os

# Used for canonical links and the sitemap of the generated algorithm pages.
# Changing it means rebuilding the pages: scripts/build_pages.py.
DEFAULT_SITE_URL = "https://code-visualizer-flame.vercel.app"
DEFAULT_MAX_EVENTS = 20_000
DEFAULT_TIMEOUT_S = 5.0
STDOUT_CAP_CHARS = 64 * 1024
MEMORY_CAP_MB = 256
# Every step carries a full snapshot of its variables, so a large table can
# produce a huge trace long before the event cap. Recording stops at this size
# to keep a run inside the time limit and the browser responsive.
MAX_TRACE_BYTES = 32 * 1024 * 1024


def _positive(cast, name, default):
    try:
        value = cast(os.environ[name])
    except (KeyError, ValueError):
        return default
    return value if value > 0 else default


def max_events() -> int:
    return _positive(int, "CODEVIZ_MAX_EVENTS", DEFAULT_MAX_EVENTS)


def timeout_s() -> float:
    return _positive(float, "CODEVIZ_TIMEOUT_S", DEFAULT_TIMEOUT_S)


def site_url() -> str:
    """The public base URL without a trailing slash."""
    return os.environ.get("CODEVIZ_SITE_URL", DEFAULT_SITE_URL).rstrip("/")
