"""Download the data the site is built from into data/*.json.

Standard library only. Run from the site folder:  python3 scripts/fetch.py
Sources: Hugging Face activity API (articles), the sergiopaniego/talks README (talks),
the YouTube playlist feed (livestreams), GitHub search API (merged PR counts).
If a source fails, or returns far fewer items than last time, the previous JSON is kept.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
HF_USER = "sergiopaniego"
TALKS_RAW = "https://raw.githubusercontent.com/sergiopaniego/talks/main/"
UA = {"User-Agent": "personal-site-builder"}


def get(url, method="GET"):
    headers = dict(UA)
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(url, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read() if method == "GET" else r.status


def exists(url):
    try:
        return get(url, "HEAD") == 200
    except Exception:
        return False


THUMBS = ROOT / "static" / "thumbs"


def resize_to_jpeg(src, dst, width=480):
    """Shrink an image to a small JPEG with whatever the system has (sips on macOS, ImageMagick on Linux)."""
    if shutil.which("sips"):
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "80",
               "--resampleWidth", str(width), str(src), "--out", str(dst)]
    elif shutil.which("magick") or shutil.which("convert"):
        tool = "magick" if shutil.which("magick") else "convert"
        cmd = [tool, f"{src}[0]", "-resize", f"{width}x>", "-strip", "-quality", "80", str(dst)]
    else:
        raise RuntimeError("no image tool found (sips or ImageMagick)")
    subprocess.run(cmd, check=True, capture_output=True)


def cache_thumb(url, name):
    """Download a remote image once and keep a small local copy; return its site path."""
    if not url:
        return ""
    dst = THUMBS / f"{name}.jpg"
    if not dst.exists():
        THUMBS.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.write_bytes(get(url))
            try:
                resize_to_jpeg(src, dst)
            except Exception as err:
                print(f"  thumb {name}: {err}", file=sys.stderr)
                return url
    return f"/static/thumbs/{name}.jpg"


def save(name, obj):
    old = DATA / name
    if old.exists() and isinstance(obj, list):
        before = len(json.loads(old.read_text()))
        if len(obj) < 0.8 * before:  # a source changed format or half failed: do not wipe the site
            raise RuntimeError(f"{name}: got {len(obj)} items, had {before}; keeping the old file")
    (DATA / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote data/{name} ({len(obj)} items)")


def fetch_articles():
    base = (
        "https://huggingface.co/api/recent-activity?limit=100&activityType=article"
        f"&feedType=user&entity={HF_USER}"
    )
    found, cursor = {}, None
    for _ in range(50):
        url = base + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
        page = json.loads(get(url))
        for act in page.get("recentActivity", []):
            b = act.get("blog") or {}
            if b.get("slug"):
                found[b["slug"]] = b
        cursor = page.get("cursor")
        if not cursor or not page.get("recentActivity"):
            break

    old = {}
    if (DATA / "articles.json").exists():
        old = {a["slug"]: a for a in json.loads((DATA / "articles.json").read_text())}

    out = []
    for slug, b in found.items():
        authors = [a.get("name") for a in b.get("authorsData", [])]
        url = old.get(slug, {}).get("url")
        if not url:
            for cand in (
                f"https://huggingface.co/blog/{HF_USER}/{slug}",
                f"https://huggingface.co/blog/{slug}",
            ):
                if exists(cand):
                    url = cand
                    break
        if not url:
            print(f"  skip {slug}: no public URL", file=sys.stderr)
            continue
        thumb = b.get("thumbnail") or ""
        if thumb.startswith("/"):
            thumb = "https://huggingface.co" + thumb
        out.append(
            {
                "slug": slug,
                "title": " ".join(b["title"].split()),
                "date": b["publishedAt"][:10],
                "url": url,
                "thumb": cache_thumb(thumb, f"article-{slug}"),
                "own": authors[:1] == [HF_USER],
                "upvotes": b.get("upvotes", 0),
            }
        )
    out.sort(key=lambda a: a["date"], reverse=True)
    save("articles.json", out)


MONTHS = {m: i for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def links_in(cell):
    return dict(re.findall(r"\[([^\]]+)\]\(([^)]+)\)", cell))


def fetch_talks():
    readme = get(TALKS_RAW + "README.md").decode()
    covers = {}
    for href, src in re.findall(r'<a href="([^"]+)"><img src="([^"]+)"', readme):
        covers[href] = TALKS_RAW + src

    talks = []
    for line in readme.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not re.match(r"\d{1,2} \w{3} \d{4}", cells[1]):
            continue
        title, date, event, pdf, video, slides = cells
        d, mon, y = date.split()
        video_links = links_in(video)
        slide_links = links_in(slides)
        pdf_links = links_in(pdf)
        video_url = next(iter(video_links.values()), "")
        slides_url = next(iter(slide_links.values()), "")
        pdf_url = next(iter(pdf_links.values()), "")
        if pdf_url.startswith("./"):
            pdf_url = "https://github.com/sergiopaniego/talks/tree/main/" + pdf_url[2:]
        flag_event = re.sub(r"^\W+\s*", "", event)  # drop the flag emoji
        coauthor = ""
        m = re.search(r"\(with ([^)]+)\)", title)
        if m:
            coauthor = m.group(1)
        clean_title = re.sub(r"\s*\((with [^)]+|[^)]*Hugging Face[^)]*|Open alternative[^)]*)\)", "", title).strip()
        yt = re.search(r"(?:youtu\.be/|v=)([\w-]{11})", video_url)
        thumb = covers.get(video_url) or covers.get(slides_url) or ""
        if not thumb and yt:
            thumb = f"https://i.ytimg.com/vi/{yt.group(1)}/hqdefault.jpg"
        slug = re.sub(r"[^a-z0-9]+", "-", f"{y}-{mon}-{d}-{clean_title}".lower()).strip("-")[:60]
        thumb = cache_thumb(thumb, f"talk-{slug}")
        talks.append(
            {
                "title": clean_title,
                "with": coauthor,
                "date": f"{y}-{MONTHS[mon]:02d}-{int(d):02d}",
                "event": flag_event,
                "video": video_url,
                "spanish": "(Spanish)" in video,
                "slides": slides_url or pdf_url,
                "thumb": thumb,
            }
        )
    talks.sort(key=lambda t: t["date"], reverse=True)
    save("talks.json", talks)


PLAYLIST = "PLo2EIpI_JMQvQZm-kVlz4wY1vWF0LBcf5"


def fetch_lives():
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    feed = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?playlist_id={PLAYLIST}"))
    lives = []
    for entry in feed.findall("a:entry", ns):
        vid = entry.find("yt:videoId", ns).text
        lives.append({
            "id": vid,
            "title": " ".join(entry.find("a:title", ns).text.split()),
            "date": entry.find("a:published", ns).text[:10],
            "video": f"https://www.youtube.com/watch?v={vid}",
            "thumb": cache_thumb(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", f"live-{vid}"),
        })
    lives.sort(key=lambda x: x["date"], reverse=True)
    save("lives.json", lives)


def fetch_stats():
    stats = {}
    for key, repo in {"trl": "huggingface/trl", "openenv": "openenv/OpenEnv",
                      "cookbook": "huggingface/cookbook"}.items():
        q = urllib.parse.quote(f"author:{HF_USER} repo:{repo} is:pr is:merged")
        res = json.loads(get(f"https://api.github.com/search/issues?q={q}&per_page=1"))
        stats[key] = res["total_count"]
    save("stats.json", stats)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for step in (fetch_articles, fetch_talks, fetch_lives, fetch_stats):
        try:
            step()
        except Exception as e:  # keep the last good data
            print(f"{step.__name__} failed, keeping previous data: {e}", file=sys.stderr)
