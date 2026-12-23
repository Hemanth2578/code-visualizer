"""Static algorithm pages: the text in catalog/pages.json plus each catalog entry's
complexities and example program, rendered to plain HTML.

scripts/build_pages.py writes the result into frontend/, where the app, Vercel and
Docker serve it as ordinary files. Nothing here runs while the server is up.
"""

import html
import json
import re
from pathlib import Path
from string import Template

from . import config
from .catalog import CATALOG
from .models import Algorithm, PageContent

PAGES_PATH = Path(__file__).with_name("catalog") / "pages.json"
SITE_NAME = "Code Visualizer"
HUB_TITLE = "Algorithm Visualizers for Python Code"
HUB_DESCRIPTION = (
    "Step through sorting and searching algorithms in Python. Read how each one works, "
    "see its time and space complexity, and replay the code line by line."
)


def slug(algorithm_id: str) -> str:
    return algorithm_id.replace("_", "-")


def load_pages(path: Path = PAGES_PATH, catalog: list[Algorithm] = CATALOG) -> dict[str, PageContent]:
    """Read and validate the page text. Raises on an unknown field or on an id
    that is not in the catalog, so a page can never describe a missing algorithm."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    unknown = sorted(set(raw) - {entry.id for entry in catalog})
    if unknown:
        raise ValueError(f"pages.json has entries for algorithms not in the catalog: {unknown}")
    return {algorithm_id: PageContent.model_validate(content) for algorithm_id, content in raw.items()}


# Loaded at import so a broken file fails the build script and the tests at once.
PAGES = load_pages()


def esc(value: str) -> str:
    return html.escape(value)


def json_ld(data: dict) -> str:
    # "<" is escaped so no value can close the script element.
    text = json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return f'  <script type="application/ld+json">\n{text}\n  </script>'


KEYWORDS = frozenset("def if elif else while for in return break continue and or not None True False".split())
BUILTINS = frozenset("range len print max min sum sorted abs".split())
TOKEN = re.compile(r"(#[^\n]*)|('[^'\n]*'|\"[^\"\n]*\")|(\b\d+\b)|([A-Za-z_]\w*)")


def highlight(code: str) -> str:
    """Python source as escaped HTML with <span> classes for comments (c), strings
    (s), numbers (n), keywords (k), builtins (b) and function names (d). The text
    content stays identical to the source."""
    out, last, previous = [], 0, ""
    for match in TOKEN.finditer(code):
        out.append(esc(code[last : match.start()]))
        text = match.group(0)
        comment, string, number, word = match.groups()
        if comment:
            kind = "c"
        elif string:
            kind = "s"
        elif number:
            kind = "n"
        elif word in KEYWORDS:
            kind = "k"
        elif word in BUILTINS:
            kind = "b"
        elif previous == "def":
            kind = "d"
        else:
            kind = ""
        out.append(f'<span class="{kind}">{esc(text)}</span>' if kind else esc(text))
        previous = text if word else ""
        last = match.end()
    out.append(esc(code[last:]))
    return "".join(out)


ARRAY_LITERAL = re.compile(r"^arr = \[([\d, ]+)\]", re.MULTILINE)
TARGET_LITERAL = re.compile(r"^target = (\d+)", re.MULTILINE)
# Only these look for the value named `target`. In two_pointers it is a sum.
SEARCHES = frozenset({"linear_search", "binary_search"})
BAR_WIDTH, BAR_GAP, BAR_MAX, BAR_TOP = 56, 12, 150, 26


def bars_figure(algorithm: Algorithm) -> str:
    """A bar chart of the example's starting array, in the app's colors. Empty when
    the example has no `arr = [...]` line."""
    match = ARRAY_LITERAL.search(algorithm.example)
    if not match:
        return ""
    values = [int(value) for value in match.group(1).replace(" ", "").split(",") if value]
    if not values or max(values) == 0:
        return ""
    target = TARGET_LITERAL.search(algorithm.example)
    hot = int(target.group(1)) if target and algorithm.id in SEARCHES else None
    width = len(values) * (BAR_WIDTH + BAR_GAP) - BAR_GAP
    peak = max(values)
    bars = []
    for index, value in enumerate(values):
        x = index * (BAR_WIDTH + BAR_GAP)
        height = max(6, round(value / peak * BAR_MAX))
        y = BAR_TOP + BAR_MAX - height
        cls = "bar hot" if value == hot else "bar"
        bars.append(
            f'<rect class="{cls}" x="{x}" y="{y}" width="{BAR_WIDTH}" height="{height}" rx="8"/>'
            f'<text class="val" x="{x + BAR_WIDTH // 2}" y="{y - 8}" text-anchor="middle">{value}</text>'
            f'<text class="idx" x="{x + BAR_WIDTH // 2}" y="{BAR_TOP + BAR_MAX + 22}" text-anchor="middle">{index}</text>'
        )
    listing = ", ".join(str(value) for value in values)
    caption = f"Example input: [{listing}]"
    if hot is not None:
        caption += f", looking for {hot}"
    return (
        '      <figure class="hero-art">\n'
        f'        <svg viewBox="0 0 {width} {BAR_TOP + BAR_MAX + 32}" role="img" aria-label="Bar chart. {esc(caption)}">\n'
        '          <defs>\n'
        '            <linearGradient id="bar-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--bar-top)"/><stop offset="1" style="stop-color:var(--bar)"/></linearGradient>\n'
        '            <linearGradient id="hot-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--current-flash)"/><stop offset="1" style="stop-color:var(--current-edge)"/></linearGradient>\n'
        '          </defs>\n'
        f'          {"".join(bars)}\n'
        '        </svg>\n'
        f'        <figcaption>{esc(caption)}</figcaption>\n'
        '      </figure>'
    )


PLAY_ICON = '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M4 2l10 6-10 6z" fill="currentColor"/></svg>'


SHELL = Template(
    """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>$title</title>
  <meta name="description" content="$description">
  <link rel="canonical" href="$url">
  <meta property="og:type" content="$og_type">
  <meta property="og:site_name" content="$site_name">
  <meta property="og:title" content="$title">
  <meta property="og:description" content="$description">
  <meta property="og:url" content="$url">
  <meta name="twitter:card" content="summary">
  <link rel="icon" href="data:,">
  <script>
    // Same rule as the app: the saved choice, else the system setting.
    (function () {
      var theme = null;
      try { theme = localStorage.getItem("cv-theme"); } catch (e) {}
      if (theme !== "dark" && theme !== "light") {
        theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      }
      document.documentElement.dataset.theme = theme;
    })();
  </script>
  <link rel="stylesheet" href="/css/article.css">
$json_ld
</head>
<body>
  <header class="site-header">
    <a class="brand" href="/">$site_name</a>
    <nav aria-label="Main">
      <a href="/algorithms/">Algorithms</a>
      <a class="header-cta" href="/">Open the visualizer</a>
    </nav>
  </header>
  <main>
$body
  </main>
  <footer class="site-footer">
    <p>$site_name steps through your own Python code and shows each step as arrays, tables, trees and call stacks. <a href="/">Open the visualizer</a>.</p>
  </footer>
</body>
</html>
"""
)

ALGORITHM_BODY = Template(
    """    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">$site_name</a> / <a href="/algorithms/">Algorithms</a> / <span>$name</span></nav>
    <section class="hero">
      <div class="hero-text">
        <p class="eyebrow">$category</p>
        <h1>$h1</h1>
        <p class="lead">$summary</p>
        <p><a class="button" href="/?algorithm=$id">$play_icon Step through $name in the visualizer</a></p>
      </div>
$art
    </section>
    <div class="article">
      <h2>How $name works</h2>
      <ol class="steps">
$steps
      </ol>

      <h2>$name time and space complexity</h2>
      <dl class="stats">
        <div><dt>Best case</dt><dd>$best</dd></div>
        <div><dt>Average case</dt><dd>$average</dd></div>
        <div><dt>Worst case</dt><dd>$worst</dd></div>
        <div><dt>Space</dt><dd>$space</dd></div>
      </dl>
      <p>$note</p>

      <h2>$name in Python</h2>
      <p>This is the program the visualizer loads for $name. It runs on a small fixed input, so every step stays easy to follow.</p>
      <pre><code>$example</code></pre>

      <h2>When to use $name</h2>
      <p>$use_when</p>
$related
    </div>"""
)

HUB_BODY = Template(
    """    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">$site_name</a> / <span>Algorithms</span></nav>
    <section class="hero">
      <div class="hero-text">
        <p class="eyebrow">Python, step by step</p>
        <h1>Algorithm visualizers for Python code</h1>
        <p class="lead">Pick an algorithm to read how it works, see its time and space complexity, and open a Python example you can step through line by line.</p>
      </div>
    </section>
    <div class="article">
$sections
    </div>"""
)


def page_url(site: str, algorithm_id: str) -> str:
    return f"{site}/algorithms/{slug(algorithm_id)}/"


def render_shell(*, title: str, description: str, url: str, og_type: str, json_ld_blocks: list[dict], body: str) -> str:
    return SHELL.substitute(
        title=esc(title),
        description=esc(description),
        url=esc(url),
        og_type=og_type,
        site_name=SITE_NAME,
        json_ld="\n".join(json_ld(block) for block in json_ld_blocks),
        body=body,
    )


def breadcrumb(site: str, trail: list[tuple[str, str]]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": name, "item": url}
            for position, (name, url) in enumerate(trail, start=1)
        ],
    }


def render_page(algorithm: Algorithm, content: PageContent, site: str, siblings: list[Algorithm]) -> str:
    """One algorithm's page. `siblings` are the other pages in the same category."""
    url = page_url(site, algorithm.id)
    title = f"{algorithm.name} Visualizer: Step Through Python Code"
    h1 = f"{algorithm.name} in Python, step by step"
    steps = "\n".join(f"        <li>{esc(step)}</li>" for step in content.how_it_works)
    related = ""
    if siblings:
        links = "\n".join(
            f'          <li><a href="/algorithms/{slug(other.id)}/">{esc(other.name)}</a></li>' for other in siblings
        )
        related = (
            '\n      <nav class="related" aria-label="Other algorithms">\n'
            f"        <h2>More {esc(algorithm.category.lower())} algorithms</h2>\n"
            f"        <ul>\n{links}\n        </ul>\n      </nav>"
        )
    body = ALGORITHM_BODY.substitute(
        site_name=SITE_NAME,
        name=esc(algorithm.name),
        id=esc(algorithm.id),
        category=esc(algorithm.category),
        play_icon=PLAY_ICON,
        art=bars_figure(algorithm),
        h1=esc(h1),
        summary=esc(content.summary),
        steps=steps,
        best=esc(algorithm.time.best),
        average=esc(algorithm.time.average),
        worst=esc(algorithm.time.worst),
        space=esc(algorithm.space),
        note=esc(algorithm.note),
        example=highlight(algorithm.example.strip()),
        use_when=esc(content.use_when),
        related=related,
    )
    article = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": h1,
        "description": content.description,
        "url": url,
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{site}/"},
    }
    crumbs = breadcrumb(
        site, [(SITE_NAME, f"{site}/"), ("Algorithms", f"{site}/algorithms/"), (algorithm.name, url)]
    )
    return render_shell(
        title=title,
        description=content.description,
        url=url,
        og_type="article",
        json_ld_blocks=[article, crumbs],
        body=body,
    )


def render_hub(site: str, entries: list[Algorithm]) -> str:
    """The index page: every algorithm that has a page, grouped by category."""
    sections = []
    for category in dict.fromkeys(entry.category for entry in entries):
        items = "\n".join(
            f'        <li><a class="card" href="/algorithms/{slug(entry.id)}/">'
            f"<strong>{esc(entry.name)}</strong>"
            f'<span class="meta">Average {esc(entry.time.average)}</span>'
            f'<span class="meta">Space {esc(entry.space)}</span></a></li>'
            for entry in entries
            if entry.category == category
        )
        sections.append(f'      <h2>{esc(category)}</h2>\n      <ul class="cards">\n{items}\n      </ul>')
    url = f"{site}/algorithms/"
    crumbs = breadcrumb(site, [(SITE_NAME, f"{site}/"), ("Algorithms", url)])
    return render_shell(
        title=HUB_TITLE,
        description=HUB_DESCRIPTION,
        url=url,
        og_type="website",
        json_ld_blocks=[crumbs],
        body=HUB_BODY.substitute(site_name=SITE_NAME, sections="\n".join(sections)),
    )


def render_sitemap(site: str, entries: list[Algorithm]) -> str:
    locations = [f"{site}/", f"{site}/algorithms/"] + [page_url(site, entry.id) for entry in entries]
    urls = "\n".join(f"  <url><loc>{html.escape(location, quote=False)}</loc></url>" for location in locations)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n"
    )


def build_files(site: str | None = None) -> dict[str, str]:
    """Every generated file as {path relative to frontend/: text}."""
    site = (site or config.site_url()).rstrip("/")
    entries = [entry for entry in CATALOG if entry.id in PAGES]
    files = {"sitemap.xml": render_sitemap(site, entries), "algorithms/index.html": render_hub(site, entries)}
    for entry in entries:
        siblings = [other for other in entries if other.category == entry.category and other.id != entry.id]
        files[f"algorithms/{slug(entry.id)}/index.html"] = render_page(entry, PAGES[entry.id], site, siblings)
    return files
