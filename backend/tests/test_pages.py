import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config, pages
from app.catalog import CATALOG
from app.main import app

SITE = "https://site.test"
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

# Written out here independently of pages.json, so a typo in either fails.
# id: slug of the page's URL.
FIRST_BATCH = {
    "bubble_sort": "bubble-sort",
    "insertion_sort": "insertion-sort",
    "selection_sort": "selection-sort",
    "merge_sort": "merge-sort",
    "quick_sort": "quick-sort",
    "heap_sort": "heap-sort",
    "counting_sort": "counting-sort",
    "linear_search": "linear-search",
    "binary_search": "binary-search",
    "two_pointers": "two-pointers",
    "sliding_window": "sliding-window",
}
BY_ID = {entry.id: entry for entry in CATALOG}
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
RELATED = re.compile(r'<nav class="related"[^>]*>(.*?)</nav>', re.DOTALL)
TAG = re.compile(r"<[^>]+>")


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def files():
    return pages.build_files(SITE)


def page_path(algorithm_id):
    return f"algorithms/{FIRST_BATCH[algorithm_id]}/index.html"


def test_pages_cover_exactly_the_first_batch():
    assert set(pages.PAGES) == set(FIRST_BATCH)


def test_slug():
    for algorithm_id, slug in FIRST_BATCH.items():
        assert pages.slug(algorithm_id) == slug


def test_content_for_an_unknown_algorithm_is_rejected(tmp_path):
    path = tmp_path / "pages.json"
    entry = json.loads(pages.PAGES_PATH.read_text(encoding="utf-8"))["bubble_sort"]
    path.write_text(json.dumps({"not_an_algorithm": entry}), encoding="utf-8")
    with pytest.raises(ValueError, match="not_an_algorithm"):
        pages.load_pages(path)


def test_content_with_an_unknown_field_is_rejected(tmp_path):
    path = tmp_path / "pages.json"
    entry = json.loads(pages.PAGES_PATH.read_text(encoding="utf-8"))["bubble_sort"]
    path.write_text(json.dumps({"bubble_sort": {**entry, "extra": "x"}}), encoding="utf-8")
    with pytest.raises(ValueError):
        pages.load_pages(path)


def test_build_files_lists_every_page(files):
    expected = {"sitemap.xml", "algorithms/index.html"} | {page_path(i) for i in FIRST_BATCH}
    assert set(files) == expected


@pytest.mark.parametrize("algorithm_id", FIRST_BATCH)
def test_page_head(files, algorithm_id):
    text = files[page_path(algorithm_id)]
    content = pages.PAGES[algorithm_id]
    url = f"{SITE}/algorithms/{FIRST_BATCH[algorithm_id]}/"
    assert len(re.findall(r"<h1[ >]", text)) == 1
    title = re.search(r"<title>(.*?)</title>", text).group(1)
    assert BY_ID[algorithm_id].name in title
    assert len(title) <= 60
    assert f'<meta name="description" content="{html.escape(content.description)}">' in text
    assert f'<link rel="canonical" href="{url}">' in text
    assert f'<meta property="og:url" content="{url}">' in text


def test_page_titles_are_unique(files):
    titles = [re.search(r"<title>(.*?)</title>", files[page_path(i)]).group(1) for i in FIRST_BATCH]
    assert len(set(titles)) == len(titles)


@pytest.mark.parametrize("algorithm_id", FIRST_BATCH)
def test_page_structured_data(files, algorithm_id):
    blocks = [json.loads(block) for block in JSON_LD.findall(files[page_path(algorithm_id)])]
    assert sorted(block["@type"] for block in blocks) == ["BreadcrumbList", "TechArticle"]
    article = next(block for block in blocks if block["@type"] == "TechArticle")
    assert article["headline"]
    assert article["url"] == f"{SITE}/algorithms/{FIRST_BATCH[algorithm_id]}/"


@pytest.mark.parametrize("algorithm_id", FIRST_BATCH)
def test_page_text_is_in_the_html(files, algorithm_id):
    # Everything a search engine should read is plain HTML, with no script needed.
    text = files[page_path(algorithm_id)]
    entry = BY_ID[algorithm_id]
    content = pages.PAGES[algorithm_id]
    for value in (entry.time.best, entry.time.average, entry.time.worst, entry.space):
        assert html.escape(value) in text
    code = re.search(r"<pre><code>(.*?)</code></pre>", text, re.DOTALL).group(1)
    assert TAG.sub("", code) == html.escape(entry.example.strip())
    assert html.escape(content.summary) in text
    for step in content.how_it_works:
        assert html.escape(step) in text
    assert html.escape(content.use_when) in text
    assert f'href="/?algorithm={algorithm_id}"' in text


def test_page_links_to_the_hub_and_to_the_other_pages(files):
    text = files[page_path("merge_sort")]
    assert 'href="/algorithms/"' in text
    related = RELATED.search(text).group(1)
    assert 'href="/algorithms/quick-sort/"' in related
    assert 'href="/algorithms/merge-sort/"' not in related


def test_values_are_escaped():
    entry = BY_ID["bubble_sort"].model_copy(update={"example": "x = '<b>&</b>'\n"})
    text = pages.render_page(entry, pages.PAGES["bubble_sort"], SITE, [])
    assert "<b>&</b>" not in text
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in text


def test_highlight_keeps_the_text_and_marks_tokens():
    code = "def f(arr):  # note\n    return max(arr) + 10, 'a<b'\n"
    marked = pages.highlight(code)
    assert TAG.sub("", marked) == html.escape(code)
    assert '<span class="k">def</span> <span class="d">f</span>' in marked
    assert '<span class="b">max</span>' in marked
    assert '<span class="n">10</span>' in marked
    assert '<span class="c"># note</span>' in marked
    assert "&#x27;a&lt;b&#x27;" in marked


def test_every_page_has_a_bar_chart_of_its_example(files):
    for algorithm_id in FIRST_BATCH:
        text = files[page_path(algorithm_id)]
        assert text.count('<rect class="bar') == len(
            re.search(r"^arr = \[([\d, ]+)\]", BY_ID[algorithm_id].example, re.MULTILINE).group(1).split(",")
        )


def test_only_searches_highlight_their_target(files):
    # In binary_search the target 12 sits in the array. In two_pointers 15 is a sum.
    assert files[page_path("binary_search")].count('class="bar hot"') == 1
    assert files[page_path("linear_search")].count('class="bar hot"') == 1
    assert 'class="bar hot"' not in files[page_path("two_pointers")]
    assert 'class="bar hot"' not in files[page_path("bubble_sort")]


def test_hub_links_every_page(files):
    text = files["algorithms/index.html"]
    assert len(re.findall(r"<h1[ >]", text)) == 1
    assert f'<link rel="canonical" href="{SITE}/algorithms/">' in text
    for slug in FIRST_BATCH.values():
        assert f'href="/algorithms/{slug}/"' in text


def test_sitemap_lists_home_hub_and_pages(files):
    root = ET.fromstring(files["sitemap.xml"])
    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    locations = [loc.text for loc in root.iter(f"{namespace}loc")]
    expected = [f"{SITE}/", f"{SITE}/algorithms/"] + [
        f"{SITE}/algorithms/{slug}/" for slug in FIRST_BATCH.values()
    ]
    assert sorted(locations) == sorted(expected)


def test_committed_pages_match_a_fresh_build():
    # Fails after a change to pages.json, the catalog or the templates until
    # scripts/build_pages.py is run again and the output is committed.
    fresh = pages.build_files(config.site_url())
    for path, text in fresh.items():
        committed = FRONTEND / path
        assert committed.is_file(), f"{path} is missing: run scripts/build_pages.py"
        assert committed.read_text(encoding="utf-8") == text, f"{path} is stale: run scripts/build_pages.py"


def test_pages_are_served(client):
    response = client.get("/algorithms/bubble-sort/")
    assert response.status_code == 200
    assert "Bubble Sort" in response.text
    assert client.get("/algorithms/").status_code == 200
    assert client.get("/sitemap.xml").status_code == 200


def test_page_without_trailing_slash_redirects(client):
    response = client.get("/algorithms/bubble-sort", follow_redirects=False)
    assert response.status_code in (301, 302, 307, 308)
    assert response.headers["location"].endswith("/algorithms/bubble-sort/")


def test_home_page_links_to_the_hub(client):
    assert 'href="/algorithms/"' in client.get("/").text
