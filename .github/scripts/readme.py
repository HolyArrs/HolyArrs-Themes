"""Writes the list of themes into README.md, between the gallery markers.

    python .github/scripts/readme.py [--stats stats.json]
    python .github/scripts/readme.py --check     fails if README.md is out of date

Between <!-- gallery:start --> and <!-- gallery:end --> it writes the picture of
the first 3 themes, a "See all N themes" fold with the picture of the rest, and
an "As a table" fold with each theme's card. It also sets the themes count badge.
The pictures, the cards and the downloads badge number live on the published
branch, so README.md only changes when a theme is added, renamed or removed.

    python .github/scripts/readme.py --badges DIR --stats stats.json
        writes DIR/downloads.json, the shields.io endpoint file the downloads
        badge reads (the sum of every theme's downloads). publish.yml runs it.

The pictures themselves are drawn by gallery.py. Uses only the Python standard library.
"""
import json
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parents[2]
README = root / "README.md"
START, END = "<!-- gallery:start -->", "<!-- gallery:end -->"
FIRST = 3


def themes():
    out = []
    # Active themes only, official and community, by id (the order of the list).
    for f in sorted((root / "themes").glob("*/active/*/theme.json"), key=lambda f: f.parent.name):
        t = json.loads(f.read_text(encoding="utf-8"))
        desc = " ".join(str(t.get("description", "")).split())
        first = re.split(r"(?<=[.!?])\s", desc, maxsplit=1)[0]
        out.append({"id": f.parent.name, "path": f.parent.relative_to(root).as_posix(), "name": str(t.get("name", f.parent.name)), "blurb": first})
    return out


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def picture(stem, alt):
    a = "https://raw.githubusercontent.com/HolyArrs/HolyArrs-Themes/published/assets/"
    return (f'<a href="themes/"><picture><source media="(max-width: 600px) and (prefers-color-scheme: light)" '
            f'srcset="{a}{stem}-light-narrow.svg"><source media="(max-width: 600px)" srcset="{a}{stem}-dark-narrow.svg">'
            f'<source media="(prefers-color-scheme: light)" srcset="{a}{stem}-light.svg">'
            f'<img src="{a}{stem}-dark.svg" width="100%" alt="{alt}"></picture></a>')


def cell(t):
    c = f"https://raw.githubusercontent.com/HolyArrs/HolyArrs-Themes/published/assets/cards/{t['id']}"
    return (f'<td width="50%" align="center"><a href="{t["path"]}"><picture>'
            f'<source media="(prefers-color-scheme: light)" srcset="{c}-light.webp">'
            f'<img src="{c}-dark.webp" width="100%" alt="{esc(t["name"])} theme"></picture></a>'
            f'<br><b>{esc(t["name"])}</b><br><sub>{esc(t["blurb"])}</sub></td>')


def block(ts):
    n = len(ts)
    out = [START, picture("themes", "Themes you can install"), ""]
    if n > FIRST:
        out += ["<details>", f"<summary><b>See all {n} themes</b></summary>", "",
                picture("themes-more", "More themes"), "", "</details>", ""]
    rows = ["<table>"]
    for i in range(0, n, 2):
        rows += ["<tr>", *(cell(t) for t in ts[i:i + 2]), "</tr>"]
    rows.append("</table>")
    out += ["<details>", "<summary><sub>As a table</sub></summary>", "", *rows, "", "</details>", END]
    return "\n".join(out)


def badge(text, label, value, colour, alt):
    v = value.replace("-", "--").replace(" ", "%20").replace(",", "%2C")
    return re.sub(rf'<img src="https://img\.shields\.io/badge/{label}-[^"]*" alt="{label}: [^"]*">',
                  f'<img src="https://img.shields.io/badge/{label}-{v}-{colour}?style=flat-square" alt="{alt}">', text)


def render(text, ts):
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        raise SystemExit(f"README.md has no {START} ... {END} block")
    text = text[:a] + block(ts) + text[b + len(END):]
    text = badge(text, "themes", str(len(ts)), "24292f", f"themes: {len(ts)}")
    return text


def downloads(stats):
    return sum(s.get("downloads", 0) for s in stats.values()
               if isinstance(s, dict) and isinstance(s.get("downloads", 0), int))


def main(args):
    if "--badges" in args:
        p = pathlib.Path(args[args.index("--stats") + 1]) if "--stats" in args else None
        stats = json.loads(p.read_text(encoding="utf-8")) if p and p.is_file() else {}
        out = pathlib.Path(args[args.index("--badges") + 1])
        out.mkdir(parents=True, exist_ok=True)
        body = {"schemaVersion": 1, "label": "downloads", "message": f"{downloads(stats):,}", "color": "e5484d"}
        (out / "downloads.json").write_text(json.dumps(body) + "\n", encoding="utf-8", newline="\n")
        print(f"downloads badge: {body['message']}")
        return 0
    old = README.read_text(encoding="utf-8")
    new = render(old, themes())
    if "--check" in args:
        if new != old:
            print("README.md is out of date: run python .github/scripts/readme.py and commit it")
            return 1
        print(f"README.md is up to date: {len(themes())} theme(s)")
        return 0
    if new != old:
        README.write_text(new, encoding="utf-8", newline="\n")
        print("README.md updated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
