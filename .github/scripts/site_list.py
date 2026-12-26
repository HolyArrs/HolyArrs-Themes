"""Writes the theme list that holyarrs.com/add-ons/themes/ shows.

    python .github/scripts/site_list.py PUBLISHED
        writes PUBLISHED/assets/site.json from PUBLISHED/list/themes.payload.json, each theme's theme.json and the
        pictures in PUBLISHED/assets (PUBLISHED is a checkout of the published branch)

One entry per listed theme, ours first and then everyone else's, by name: id, name, author, version, description, size, needs (the first HolyArrs that can
install it) and full (whether its big pictures are there). .github/page/ puts them on the page.
"""
import json
import pathlib
import sys

import build

# Older versions can't read the list any more, whatever the theme itself would work with.
OLDEST = "1.4.7"


def number(version):
    return [int(n) for n in version.split(".")]


def entries(published):
    homes = build.folders()
    out = []
    for e in json.loads((published / "list/themes.payload.json").read_text(encoding="utf-8"))["entries"]:
        t = json.loads((homes[e["id"]] / "theme.json").read_text(encoding="utf-8"))
        pictures = [published / "assets/previews" / f"{e['id']}-{mode}.webp" for mode in ("light", "dark")]
        out.append({"id": e["id"], "name": e["name"], "author": t["author"], "version": e["version"],
                    "description": t.get("description", ""), "size": e["size"],
                    "needs": max(e["min_app_version"], OLDEST, key=number), "full": all(p.is_file() for p in pictures)})
    ours = lambda t: homes[t["id"]].parts[-3] == "official"
    return sorted(out, key=lambda t: (not ours(t), t["name"].casefold()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = pathlib.Path(sys.argv[1])
    found = entries(folder)
    (folder / "assets/site.json").write_bytes(build.dump(found))
    print(f"site.json: {len(found)} theme(s)")
