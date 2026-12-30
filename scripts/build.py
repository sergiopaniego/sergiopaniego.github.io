"""Build the static site into dist/ from content.toml and data/*.json.

Standard library only. Run from the site folder:  python3 scripts/build.py
"""

import datetime as dt
import html
import json
import re
import shutil
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
C = tomllib.loads((ROOT / "content.toml").read_text())
ARTICLES = json.loads((ROOT / "data/articles.json").read_text())
TALKS = json.loads((ROOT / "data/talks.json").read_text())
STATS = json.loads((ROOT / "data/stats.json").read_text())
FEED_LIVES = json.loads((ROOT / "data/lives.json").read_text())
SITE = C["site"]
TOPICS = {t["id"]: t for t in C["topics"]}
NAV = [("Writing", "/writing/"), ("Talks", "/talks/"), ("Teaching", "/teaching/"),
       ("Projects", "/projects/"), ("Research", "/research/")]
ICONS = json.loads((ROOT / "static/icons.json").read_text())
MAIL_ICON = ('<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
             'stroke-width="1.8" stroke-linejoin="round"><rect x="2.5" y="5" width="19" height="14" rx="2"/>'
             '<path d="m3 6.5 9 6.5 9-6.5"/></svg>')


# Extra padding per icon (in 24px units) so solid and thin logos read at the same size.
ICON_PAD = {"LinkedIn": 2.6, "GitHub": 0.8, "X": 1.4, "Scholar": 0.6, "Hugging Face": 0}


def icon(name):
    d = "".join(f'<path d="{p}"/>' for p in ICONS.get(name, []))
    pad = ICON_PAD.get(name, 0)
    box = f"{-pad} {-pad} {24 + 2 * pad} {24 + 2 * pad}"
    return f'<svg class="icon" viewBox="{box}" aria-hidden="true" fill="currentColor">{d}</svg>' if d else ""


def social_links():
    return "".join(f'<a href="{e(u)}">{icon(n)}<span>{e(n)}</span></a>' for n, u in SITE["links"])


def email_line():
    mails = f'<a href="mailto:{SITE["email"]}">personal</a>'
    if SITE.get("work_email"):
        mails += f', <a href="mailto:{SITE["work_email"]}">work</a>'
    return f'<span class="mail">{MAIL_ICON}<span>Email: {mails}</span></span>'


e = html.escape


# --------------------------------------------------------------------------- data

def guess_topics(title):
    found = []
    for pattern, topics in C.get("topic_keywords", {}).items():
        if re.search(pattern, title, re.I):
            found += [t for t in topics if t not in found]
    return found


for a in ARTICLES:
    a["kind"] = "article"
    a["guessed"] = a["slug"] not in C["article_topics"]
    a["topics"] = guess_topics(a["title"]) if a["guessed"] else C["article_topics"][a["slug"]]
    a["thumb"] = a["thumb"] or C.get("article_thumbs", {}).get(a["slug"], "")

for t in TALKS:
    t["kind"] = "talk"
    t["topics"] = []
    for pattern, topics in C["talk_topics"].items():
        if re.search(pattern, t["title"], re.I):
            t["topics"] = topics
            break
    t["url"] = t["video"] or t["slides"]

# The same talk given at several events becomes one row, dated by its latest event.
TALK_EVENTS = TALKS
_by_title = {}
for t in sorted(TALKS, key=lambda x: x["date"], reverse=True):
    _by_title.setdefault(t["title"].lower(), []).append(t)
TALKS = []
for events in _by_title.values():
    talk = dict(events[0], events=events)
    talk["thumb"] = next((x["thumb"] for x in events if x["thumb"]), "")
    talk["url"] = next((x["video"] for x in events if x["video"]), "") or events[0]["url"]
    TALKS.append(talk)
TALKS.sort(key=lambda x: x["date"], reverse=True)

LIVES, NEW_LIVES = [], []
for lv in FEED_LIVES:
    extra = C["teaching"]["lives"].get(lv["id"])
    if extra is None:
        NEW_LIVES.append(lv)
    elif not extra.get("hide"):
        LIVES.append({**lv, "topics": [], **extra, "kind": "live", "url": lv["video"]})

ARTICLE_BY_SLUG = {a["slug"]: a for a in ARTICLES}
# "Updated" is the date of the newest article, talk or livestream, not the build date.
UPDATED = dt.date.fromisoformat(max(x["date"] for x in ARTICLES + TALKS + LIVES))


def month(d):
    return dt.date.fromisoformat(d).strftime("%b %Y")


# --------------------------------------------------------------------------- pieces

def topic_links(ids, current=None):
    out = [f'<a href="/topics/{i}/">{e(TOPICS[i]["name"])}</a>' for i in ids if i != current]
    return f'<span class="tags">{", ".join(out)}</span>' if out else ""


def row(date, title, url, meta="", thumb="", tags="", date_fmt=month):
    img = f'<img src="{e(thumb)}" alt="" loading="lazy" decoding="async">' if thumb else '<span class="noimg"></span>'
    meta_html = f'<span class="meta">{meta}</span>' if meta else ""
    return (f'<li><time datetime="{date}">{date_fmt(date)}</time>'
            f'<div><a href="{e(url)}">{e(title)}</a>{meta_html}{tags}</div>{img}</li>')


def short(d):
    return dt.date.fromisoformat(d).strftime("%b")


def article_row(a, current_topic=None, date_fmt=month):
    meta = "" if a["own"] else "With colleagues at Hugging Face"
    return row(a["date"], a["title"], a["url"], meta, a["thumb"], topic_links(a["topics"], current_topic), date_fmt)


def talk_meta(t):
    if len(t["events"]) > 1:
        return "".join(f'<span class="event">{month(x["date"])}: {event_meta(x)}</span>' for x in t["events"])
    return event_meta(t)


def event_meta(t):
    bits = [e(t["event"])]
    if t["with"]:
        bits.append("with " + e(t["with"]))
    links = []
    if t["video"]:
        links.append(f'<a href="{e(t["video"])}">Video</a>' + (" (Spanish)" if t["spanish"] else ""))
    if t["slides"] and t["slides"] != t["video"]:
        links.append(f'<a href="{e(t["slides"])}">Slides</a>')
    text = ", ".join(bits)
    return text + (". " + ", ".join(links) if links else "")


def talk_row(t, current_topic=None, date_fmt=month):
    return row(t["date"], t["title"], t["url"], talk_meta(t), t["thumb"], topic_links(t["topics"], current_topic), date_fmt)


def live_row(lv, current_topic=None):
    return row(lv["date"], lv["title"], lv["url"], e(lv.get("meta", "Livestream, Training Agents")), lv["thumb"],
               topic_links(lv["topics"], current_topic))


def item_row(x):
    return {"article": article_row, "talk": talk_row, "live": live_row}[x["kind"]](x)


def rows(items, fn=item_row, cls="rows"):
    return f'<ul class="{cls}">' + "".join(fn(x) for x in items) + "</ul>"


def by_year(items, fn):
    out, year = [], None
    for x in items:
        y = x["date"][:4]
        if y != year:
            if year:
                out.append("</ul>")
            out.append(f'<h3 class="year">{y}</h3><ul class="rows">')
            year = y
        out.append(fn(x, None, short))
    out.append("</ul>")
    return "".join(out)


def topics_line(current=None):
    links = []
    for t in C["topics"]:
        if t["id"] == current:
            links.append(f'<strong>{e(t["name"])}</strong>')
        else:
            links.append(f'<a href="/topics/{t["id"]}/">{e(t["name"])}</a>')
    return f'<p class="topics">By topic: {", ".join(links)}</p>'


# --------------------------------------------------------------------------- page shell

def page(path, title, body, description=None, home=False):
    full_title = SITE["name"] if home else f'{title} | {SITE["name"]}'
    desc = description or SITE["description"]
    url = SITE["url"] + path
    nav = "".join(
        f'<a href="{href}"{" aria-current=page" if path.startswith(href) else ""}>{name}</a>'
        for name, href in NAV)
    top = "" if home else f'<a class="home" href="/">{e(SITE["name"])}</a>'
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE["url"]}/static/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Sergio Paniego, Machine Learning Engineer at Hugging Face">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@sergiopaniego">
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/static/fonts/source-serif-4.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/static/style.css">
</head>
<body>
<header class="site">{top}<nav aria-label="Sections">{nav}</nav></header>
<main>
{body}
</main>
<footer class="site"><div class="links">{social_links()}</div><div class="links contact">{email_line()}</div>
<p>Updated {UPDATED.strftime("%B %Y")}. Built from <a href="https://github.com/sergiopaniego/sergiopaniego.github.io">this repository</a>.</p></footer>
</body>
</html>
"""
    out = DIST / path.lstrip("/") / "index.html" if path.endswith("/") else DIST / path.lstrip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)


# --------------------------------------------------------------------------- pages

def start_here_image(img):
    if img.startswith("from-article:"):
        return ARTICLE_BY_SLUG[img.split(":", 1)[1]]["thumb"]
    return img


def build_home():
    picks = "".join(
        f'<li><a class="pick" href="{e(p["url"])}"><img src="{e(start_here_image(p["image"]))}" alt="" loading="lazy">'
        f'<span><b>{e(p["title"])}</b><span class="meta">{e(p["text"])}</span></span></a></li>'
        for p in C["start_here"])
    latest = sorted(ARTICLES + TALKS + LIVES, key=lambda x: x["date"], reverse=True)[:6]
    body = f"""
<section class="intro">
  <div>
    <h1>{e(SITE["name"])}</h1>
    <p>{SITE["intro"]}</p>
  </div>
  <img src="/static/me.jpg" alt="Portrait of Sergio Paniego" width="176" height="176">
  <p class="links">{social_links()}</p>
  <p class="links contact">{email_line()}</p>
</section>

<section>
  <h2>Now</h2>
  <p>{SITE["now"]}</p>
</section>

<section>
  <h2>Start here</h2>
  <ul class="picks">{picks}</ul>
</section>

<section>
  <h2>Latest</h2>
  {rows(latest)}
  <p class="more">Everything else: <a href="/writing/">{len(ARTICLES)} articles</a>, <a href="/talks/">{len(TALKS)} talks</a>, <a href="/teaching/">a course and livestreams</a>, <a href="/projects/">projects</a> and <a href="/research/">research</a>.</p>
  {topics_line()}
</section>
"""
    page("/", SITE["name"], body, home=True)


def build_writing():
    own = sum(a["own"] for a in ARTICLES)
    body = f"""
<h1>Writing</h1>
<p class="lede">{len(ARTICLES)} articles, {own} of them my own and the rest written with colleagues at Hugging Face. Almost all are on the <a href="https://huggingface.co/blog">Hugging Face blog</a>.</p>
{topics_line()}
{by_year(ARTICLES, article_row)}
"""
    page("/writing/", "Writing", body, f"{len(ARTICLES)} articles on post-training, RL environments and TRL.")


def build_talks():
    videos = sum(bool(t["video"]) for t in TALK_EVENTS)
    body = f"""
<h1>Talks</h1>
<p class="lede">{len(TALKS)} talks, given {len(TALK_EVENTS)} times since 2025, {videos} of them recorded. Slides are under CC BY 4.0 in <a href="https://github.com/sergiopaniego/talks">sergiopaniego/talks</a>. If you would like me to speak at your event, <a href="mailto:{SITE["email"]}">write to me</a>.</p>
{topics_line()}
{by_year(TALKS, talk_row)}
"""
    page("/talks/", "Talks", body, "Talks on post-training, RL environments and open AI.")


def build_teaching():
    t = C["teaching"]
    res = "".join(f'<li><a href="{e(r["url"])}">{e(r["title"])}</a><span class="meta">{e(r["text"])}</span></li>'
                  for r in t["resources"])
    body = f"""
<h1>Teaching</h1>
<section class="first">
  <h2><a href="{e(t["course_url"])}">{e(t["course_title"])}</a></h2>
  <p>{e(t["course_text"])}</p>
</section>
<section>
  <h2>Livestreams</h2>
  <p>The course grew out of a <a href="{e(t["playlist"])}">series of livestreams</a> where we train models live and explain each step.</p>
  {rows(sorted(LIVES, key=lambda x: x["date"], reverse=True), live_row)}
</section>
<section>
  <h2>Notebooks and recipes</h2>
  <ul class="plain">{res}</ul>
</section>
<section>
  <h2>Earlier</h2>
  <p>{e(t["earlier"]["text"])}</p>
</section>
"""
    page("/teaching/", "Teaching", body, "The Training Agents course, livestreams, notebooks and recipes.")


def project_item(p, current_topic=None):
    img = start_here_image(p["image"]) if p.get("image") else ""
    img_html = f'<img src="{e(img)}" alt="" loading="lazy" decoding="async">' if img else '<span class="noimg"></span>'
    return (f'<li><div><a href="{e(p["url"])}">{e(p["title"])}</a><span class="meta">{e(p["text"])}</span>'
            f'{topic_links(p["topics"], current_topic)}</div>{img_html}</li>')


def build_projects():
    groups = {}
    for p in C["projects"]:
        groups.setdefault(p["group"], []).append(p)
    parts = "".join(f'<section><h2>{e(g)}</h2><ul class="rows projects">{"".join(project_item(p) for p in ps)}</ul></section>'
                    for g, ps in groups.items())
    body = f"""
<h1>Projects</h1>
<p class="lede">Most of my code goes into <a href="https://github.com/huggingface/trl/pulls?q=author%3Asergiopaniego+is%3Amerged">TRL</a> ({STATS["trl"]} merged pull requests) and <a href="https://github.com/openenv/OpenEnv/pulls?q=author%3Asergiopaniego+is%3Amerged">OpenEnv</a> ({STATS["openenv"]}). These are the pieces I would show first.</p>
{parts}
"""
    page("/projects/", "Projects", body, "Environments, training recipes and demos.")


def build_research():
    r = C["research"]
    papers = "".join(
        f'<li><time>{p["year"]}</time><div><a href="{e(p["url"])}">{e(p["title"])}</a>'
        f'<span class="meta">{e(p["venue"])}</span></div></li>' for p in r["papers"])
    body = f"""
<h1>Research</h1>
<p class="lede">{r["text"]}</p>
<ul class="rows nothumb">{papers}</ul>
<p class="more">Citations on <a href="https://scholar.google.com/citations?user=e5E1i-AAAAAJ">Google Scholar</a>.</p>
"""
    page("/research/", "Research", body, "PhD research on end-to-end autonomous driving.")


def build_topics():
    for tid, t in TOPICS.items():
        arts = [a for a in ARTICLES if tid in a["topics"]]
        talks = [x for x in TALKS if tid in x["topics"]]
        lives = [x for x in LIVES if tid in x["topics"]]
        projs = [p for p in C["projects"] if tid in p["topics"]]
        parts = []
        if arts:
            parts.append(f'<section><h2>Articles</h2>{rows(arts, lambda a: article_row(a, tid))}</section>')
        if talks or lives:
            mixed = sorted(talks + lives, key=lambda x: x["date"], reverse=True)
            parts.append('<section><h2>Talks and livestreams</h2>'
                         + rows(mixed, lambda x: (talk_row if x["kind"] == "talk" else live_row)(x, tid)) + "</section>")
        if projs:
            parts.append('<section><h2>Projects</h2><ul class="rows projects">'
                         + "".join(project_item(p, tid) for p in projs) + "</ul></section>")
        body = f"""
<h1>{e(t["name"])}</h1>
<p class="lede">{e(t["blurb"])}</p>
{topics_line(tid)}
{"".join(parts)}
"""
        page(f"/topics/{tid}/", t["name"], body, t["blurb"])


OLD_URLS = {"/cv/": "/", "/publications/": "/research/", "/teaching_and_activities/": "/teaching/",
            "/open_source_contributions/": "/projects/"}


def build_redirects():
    for old, new in OLD_URLS.items():
        out = DIST / old.lstrip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f'<!DOCTYPE html><meta charset="utf-8"><title>Moved</title>'
                       f'<link rel="canonical" href="{SITE["url"]}{new}">'
                       f'<meta http-equiv="refresh" content="0; url={new}">'
                       f'<p>This page moved to <a href="{new}">{SITE["url"]}{new}</a>.</p>')


def build_sitemap():
    pages = sorted("/" + str(p.relative_to(DIST).parent).replace(".", "").strip("/") for p in DIST.rglob("index.html"))
    pages = [p if p == "/" else p + "/" for p in pages if p.rstrip("/") + "/" not in OLD_URLS]
    urls = "".join(f"<url><loc>{SITE['url']}{p}</loc></url>" for p in pages)
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>'
                                      f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE['url']}/sitemap.xml\n")


def build_404():
    body = '<h1>Not found</h1><p class="lede">This page does not exist, or it moved when the site was rebuilt. Try the <a href="/">home page</a>.</p>'
    page("/404.html", "Not found", body)


if __name__ == "__main__":
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "static", DIST / "static")
    (DIST / ".nojekyll").write_text("")
    for b in (build_home, build_writing, build_talks, build_teaching, build_projects,
              build_research, build_topics, build_redirects, build_404, build_sitemap):
        b()
    print("built", sum(1 for _ in DIST.rglob("*.html")), "pages into dist/")
