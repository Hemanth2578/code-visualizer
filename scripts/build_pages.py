"""Write the algorithm pages and the sitemap into frontend/.

    python scripts/build_pages.py            write the files
    python scripts/build_pages.py --check    exit 1 if any file differs from a fresh build

The site URL comes from backend/app/config.py (DEFAULT_SITE_URL), or from the
CODEVIZ_SITE_URL environment variable. Run this again after editing
backend/app/catalog/pages.json, the catalog, or the templates in backend/app/pages.py.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config, pages  # noqa: E402

FRONTEND = ROOT / "frontend"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    files = pages.build_files(config.site_url())
    stale = []
    for relative, text in files.items():
        target = FRONTEND / relative
        current = target.read_text(encoding="utf-8") if target.is_file() else None
        if current == text:
            continue
        stale.append(relative)
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            # Always LF, so the output does not depend on the machine that built it.
            target.write_text(text, encoding="utf-8", newline="\n")
    if check:
        for relative in stale:
            print(f"stale: {relative}")
        if stale:
            print("Run: python scripts/build_pages.py")
        return 1 if stale else 0
    print(f"{len(files)} files checked, {len(stale)} written ({config.site_url()})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
