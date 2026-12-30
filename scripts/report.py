"""List what needs a human after a data refresh: new items and anything without topics.

Standard library only. Run from the site folder:  python3 scripts/report.py [--since data-old-dir]
Prints Markdown (used as the body of the weekly update pull request).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build as b  # noqa: E402  (reads content.toml and data/*.json)


def old_keys(folder, name, key):
    f = Path(folder) / name
    return {x[key] for x in json.loads(f.read_text())} if f.exists() else set()


def main():
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else None
    out = []
    if since:
        new_a = [a for a in b.ARTICLES if a["slug"] not in old_keys(since, "articles.json", "slug")]
        new_t = [t for t in b.TALK_EVENTS if (t["date"], t["title"]) not in
                 {(x["date"], x["title"]) for x in json.loads((Path(since) / "talks.json").read_text())}]
        if new_a:
            out.append("## New articles\n" + "\n".join(f"- {a['date']} [{a['title']}]({a['url']})" for a in new_a))
        if new_t:
            out.append("## New talks\n" + "\n".join(f"- {t['date']} {t['title']} ({t['event']})"
                                                for t in new_t)
                       + ("\n\nNo topic yet for: " + ", ".join(t["title"] for t in new_t if not t["topics"])
                          + ". Add a pattern under `[talk_topics]` if one fits."
                          if any(not t["topics"] for t in new_t) else ""))
    guessed = [a for a in b.ARTICLES if a["guessed"]]
    if guessed:
        out.append("## Articles with guessed topics\nConfirm or change them under `[article_topics]` in content.toml.\n"
                   + "\n".join(f'- `"{a["slug"]}" = {json.dumps(a["topics"])}`  {a["title"]}' for a in guessed))
    if b.NEW_LIVES:
        out.append("## Playlist videos not on the site yet\nAdd `[teaching.lives.<id>]` with a title and topics, "
                   "or `hide = true`.\n" + "\n".join(f"- `{v['id']}` {v['date']} {v['title']}" for v in b.NEW_LIVES))
    nothumb = [a["slug"] for a in b.ARTICLES if not a["thumb"]]
    if nothumb:
        out.append("## Articles without a thumbnail\nAdd one under `[article_thumbs]`.\n"
                   + "\n".join(f"- {s}" for s in nothumb))
    print("\n\n".join(out) if out else "Nothing needs attention.")


if __name__ == "__main__":
    main()
