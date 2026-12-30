"""Check the built site in dist/: internal links, external links and images, banned characters.

Standard library only. Run after build.py:  python3 scripts/check.py [--offline]
Exits with 1 if anything is broken.
"""

import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
BANNED = {"\u00b7": "middle dot"}
UA = {"User-Agent": "Mozilla/5.0 (personal-site link check)"}
# Sites that refuse automated requests; checked by hand.
SKIP = ("sergiopaniego.com", "sergiopaniego.github.io", "linkedin.com", "x.com/", "scholar.google.com", "sciencedirect.com", "hindawi.com",
        "doi.org", "ieeexplore", "link.springer.com", "mdpi.com")


def internal_ok(href):
    path = href.split("#")[0]
    target = DIST / path.lstrip("/")
    return target.is_file() or (target / "index.html").is_file()


def external_status(url):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers=UA, method=method)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as err:
            if method == "GET":
                return err.code
        except Exception as err:
            if method == "GET":
                return str(err)[:60]
    return None


def main(offline):
    problems, external = [], {}
    for page in sorted(DIST.rglob("*.html")):
        text = page.read_text()
        rel = page.relative_to(DIST)
        for ch, name in BANNED.items():
            if ch in text:
                problems.append(f"{rel}: contains a {name}")
        for url in re.findall(r'(?:href|src)="([^"]+)"', text):
            if url.startswith(("mailto:", "#")):
                continue
            if url.startswith("/"):
                if not internal_ok(url):
                    problems.append(f"{rel}: broken internal link {url}")
            elif url.startswith("http") and "sergiopaniego.com" not in url and "sergiopaniego.github.io" not in url:
                external.setdefault(url.replace("&amp;", "&"), rel)

    if not offline:
        todo = [u for u in external if not any(s in u for s in SKIP)]
        with ThreadPoolExecutor(12) as pool:
            for url, status in zip(todo, pool.map(external_status, todo)):
                if status != 200:
                    problems.append(f"{external[url]}: {status} {url}")
        print(f"checked {len(todo)} external URLs ({len(external) - len(todo)} skipped)")

    for p in problems:
        print("FAIL", p)
    print("OK" if not problems else f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main("--offline" in sys.argv))
