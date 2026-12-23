import pytest
from fastapi.testclient import TestClient

from app.catalog import CATALOG
from app.main import app
from app.models import Algorithm, RunResponse

STDIN_MESSAGE = "Input must be defined in the code. This tool does not read stdin."


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def post(client, code):
    return client.post("/api/run", json={"code": code})


def test_run_success_matches_schema(client):
    response = post(client, "arr = [2, 1]\narr.sort()\nprint(arr)\n")
    assert response.status_code == 200
    body = response.json()
    parsed = RunResponse.model_validate(body)
    assert parsed.error is None
    assert parsed.truncated is False
    assert parsed.stdout == "[1, 2]\n"
    assert parsed.stats.lines_executed == 3
    assert parsed.events[-1].locals["arr"] == {"t": "list", "v": [1, 2], "len": 2}
    assert set(body) == {"events", "stdout", "error", "stats", "truncated"}


def test_recursion_run_matches_schema(client):
    code = "def f(n):\n    return 1 if n == 0 else n * f(n - 1)\nf(3)\n"
    parsed = RunResponse.model_validate(post(client, code).json())
    assert parsed.stats.max_recursion_depth == 4
    assert any(e.globals is not None for e in parsed.events)


@pytest.mark.parametrize(
    "code, error_type",
    [
        ("x = (\n", "SyntaxError"),
        ("x = 1 / 0\n", "ZeroDivisionError"),
        ("def f():\n    return f()\nf()\n", "RecursionError"),
        ("n = input()\n", "StdinNotSupported"),
        ("", None),
    ],
)
def test_user_code_failures_return_200_with_error_object(client, code, error_type):
    response = post(client, code)
    assert response.status_code == 200
    parsed = RunResponse.model_validate(response.json())
    if error_type is None:
        assert parsed.error is None
    else:
        assert parsed.error.type == error_type


def test_stdin_message(client):
    body = post(client, "import sys\nline = sys.stdin.readline()\n").json()
    assert body["error"]["message"] == STDIN_MESSAGE
    assert body["error"]["line"] == 2


def test_timeout_returns_200(client, monkeypatch):
    monkeypatch.setenv("CODEVIZ_TIMEOUT_S", "1")
    response = post(client, "while True:\n    pass\n")
    assert response.status_code == 200
    body = response.json()
    assert body["error"]["type"] == "Timeout"
    assert body["truncated"] is True


def test_missing_code_is_422(client):
    assert client.post("/api/run", json={}).status_code == 422
    assert client.post("/api/run", json={"code": 5}).status_code == 422


def test_algorithms_endpoint(client):
    response = client.get("/api/algorithms")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 41
    assert [Algorithm.model_validate(item).id for item in body] == [a.id for a in CATALOG]
    merge = next(item for item in body if item["id"] == "merge_sort")
    assert merge == {
        "id": "merge_sort",
        "name": "Merge Sort",
        "category": "Sorting & searching",
        "view": "array",
        "time": {"best": "O(n log n)", "average": "O(n log n)", "worst": "O(n log n)"},
        "space": "O(n)",
        "note": merge["note"],
        "var_hints": ["arr", "a", "nums"],
        "example": merge["example"],
    }
    assert "def merge_sort" in merge["example"]


def test_run_request_takes_only_code(client):
    response = client.post(
        "/api/run", json={"code": "x = 1\n", "algorithm_id": "merge_sort", "stdin": "5"}
    )
    assert response.status_code == 200
    assert response.json()["error"] is None


def test_index_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Code Visualizer" in response.text
    assert client.get("/js/app.js").status_code == 200


def test_index_has_search_console_verification(client):
    assert 'name="google-site-verification"' in client.get("/").text


def test_index_has_analytics_snippet(client):
    text = client.get("/").text
    assert "/_vercel/insights/script.js" in text
    # Only the hosted site loads it, so local and Docker runs stay quiet.
    assert "localhost" in text
