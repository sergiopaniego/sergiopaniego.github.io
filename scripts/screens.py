"""Screenshot pages at several widths with headless Chrome, for a visual check.

Run with the site served locally (cd dist && python3 -m http.server 8765):
  python3 scripts/screens.py OUT_DIR [/path/ ...]
Each page is loaded inside an iframe of the exact width, because headless Chrome
will not shrink its window below about 500px.
"""

import subprocess
import sys
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE = "http://127.0.0.1:8765"
WIDTHS = {"phone-s": 360, "phone": 390, "tablet": 768, "laptop": 1280, "desktop": 1600}
DIST = Path(__file__).resolve().parent.parent / "dist"
DEFAULT_PAGES = ["/", "/writing/", "/talks/", "/teaching/", "/projects/", "/research/",
                 "/topics/rl-environments/"]


def shoot(out, page, name, width, height=1800):
    harness = DIST / "_screen.html"
    harness.write_text(
        f'<!DOCTYPE html><body style="margin:0"><iframe src="{page}" width="{width}" '
        f'height="{height}" style="border:0;display:block"></iframe></body>')
    slug = page.strip("/").replace("/", "_") or "home"
    target = out / f"{slug}-{name}.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={max(width, 520)},{height}", "--virtual-time-budget=8000",
                    f"--screenshot={target}", f"{BASE}/_screen.html"],
                   capture_output=True, check=False)
    harness.unlink(missing_ok=True)
    return target


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    pages = sys.argv[2:] or DEFAULT_PAGES
    for page in pages:
        for name, width in WIDTHS.items():
            print(shoot(out, page, name, width))
