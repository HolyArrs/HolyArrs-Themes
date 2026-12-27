"""Writes the pages and badge numbers that show the themes on GitHub, on the published branch.

    python .github/scripts/readme.py PUBLISHED [--stats stats.json]

PUBLISHED is a checkout of the published branch. publish.yml runs this after every publish and writes:
    README.md               the list page: a table with each theme's card
    badges/themes.json      how many themes there are
    badges/downloads.json   the sum of every theme's downloads
The README on main loads its badges and pictures from there and links to the list page, so it never changes when a
theme is added, renamed or removed. The pictures are drawn by gallery.py. Uses only the Python standard library.
"""
import json
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parents[2]
MAIN = "https://github.com/HolyArrs/HolyArrs-Themes"


def themes():
    out = []
    # Active themes only, official and community, by id (the order of the list).
    for f in sorted((root / "themes").glob("*/active/*/theme.json"), key=lambda f: f.parent.name):
        t = json.loads(f.read_text(encoding="utf-8"))
        desc = " ".join(str(t.get("description", "")).split())
        first = re.split(r"(?<=[.!?])\s", desc, maxsplit=1)[0]
        out.append({"id": f.parent.name, "path": f.parent.relative_to(root).as_posix(), "name": str(t.get("name", f.parent.name)),
                    "author": str(t.get("author", "")), "github": str(t.get("github", "")), "version": str(t.get("version", "")), "blurb": first})
    return out


def esc(s):
    """Plain text for the page: one line, and nothing GitHub reads as HTML or Markdown."""
    return re.sub(r"[^\w .,;:'\u2019-]|_", lambda m: f"&#{ord(m.group())};", " ".join(s.split()))


def cell(t):
    by = esc(t["author"])
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", t["github"]):
        by = f'<a href="https://github.com/{t["github"]}">{by}</a>'
    c = f"assets/cards/{t['id']}"
    return (f'<td width="50%" align="center"><a href="{MAIN}/tree/main/{t["path"]}"><picture>'
            f'<source media="(prefers-color-scheme: light)" srcset="{c}-light.webp">'
            f'<img src="{c}-dark.webp" width="100%" alt="{esc(t["name"])} theme"></picture></a>'
            f'<br><b>{esc(t["name"])}</b> {esc(t["version"])}<br>by {by}<br><sub>{esc(t["blurb"])}</sub></td>')


def page(ts):
    rows = []
    for i in range(0, len(ts), 2):
        rows += ["<tr>", *(cell(t) for t in ts[i:i + 2]), "</tr>"]
    return "\n".join([
        "# Themes you can install", "",
        f"{len(ts)} themes. Install one in HolyArrs under **Add-ons** > **Themes**, or see them on "
        "[holyarrs.com](https://holyarrs.com/add-ons/themes/).", "",
        "<table>", *rows, "</table>", "",
        "## What this branch is", "",
        f"It is written only by the publish workflow (`.github/workflows/publish.yml` on [`main`]({MAIN})), after every "
        "publish. Nothing here is edited by hand, and no workflow commits to `main`.", "",
        "| Folder | What it is |", "|---|---|",
        "| [`list/`](list/) | What HolyArrs downloads: the packs, the list before signing and the starting numbers. See [list/README.md](list/README.md). |",
        "| `assets/cards/`, `assets/previews/` | A small and a big picture of each theme, made with a real HolyArrs. |",
        "| `assets/themes-*.svg` | The pictures in the README on `main`. |",
        "| `assets/site.json` | The list that [holyarrs.com/add-ons/themes](https://holyarrs.com/add-ons/themes/) shows. |",
        "| `badges/` | The numbers behind the README badges. |", ""])


def downloads(stats):
    return sum(s.get("downloads", 0) for s in stats.values()
               if isinstance(s, dict) and isinstance(s.get("downloads", 0), int))


def main(args):
    if not args or args[0].startswith("-"):
        raise SystemExit(__doc__)
    out = pathlib.Path(args[0])
    p = pathlib.Path(args[args.index("--stats") + 1]) if "--stats" in args else None
    stats = json.loads(p.read_text(encoding="utf-8")) if p and p.is_file() else {}
    ts = themes()
    write = lambda name, text: (out / name).write_text(text, encoding="utf-8", newline="\n")
    badge = lambda label, message, color: json.dumps({"schemaVersion": 1, "label": label, "message": message, "color": color}) + "\n"
    (out / "badges").mkdir(parents=True, exist_ok=True)
    write("badges/downloads.json", badge("downloads", f"{downloads(stats):,}", "e5484d"))
    write("badges/themes.json", badge("themes", str(len(ts)), "24292f"))
    write("README.md", page(ts))
    print(f"list page and badges: {len(ts)} theme(s), {downloads(stats):,} downloads")


if __name__ == "__main__":
    main(sys.argv[1:])
