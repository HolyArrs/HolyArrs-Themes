"""Builds what HolyArrs downloads: one pack per theme, the list and the numbers.

    python .github/scripts/build.py
        writes list/themes/<id>-<version>.theme, list/themes.payload.json and
        list/stats.json (new themes only; numbers already there are kept)
    python .github/scripts/build.py --check
        builds in memory and fails if anything in list/ is out of date
    python .github/scripts/build.py --published <file>
        first compares with the list already published (the themes.payload.json
        on main) and fails if a theme changed but its version did not

Only active themes are built: themes/official/active/<id>/ and
themes/community/active/<id>/. Those in inactive/ are kept but not listed.

A pack is a zip of theme.json and assets/<the files in the theme's files/>. It is
stored, not compressed, with fixed dates, so the same theme always gives the
same bytes and the same sha256.

list/themes.payload.json is the list before signing. HolyArrs reads
list/themes.json, which is this payload wrapped with its signature by the
signing step (see list/README.md). Nothing here signs or reads a key.

Uses only the Python standard library.
"""
import datetime
import hashlib
import io
import json
import pathlib
import sys
import zipfile

root = pathlib.Path(__file__).resolve().parents[2]
themes = root / "themes"
out = root / "list"
# The first HolyArrs that installs theme packs.
MIN_APP = "1.4.0"
DATE = (2026, 1, 1, 0, 0, 0)


def folders():
    """Each active theme's folder by id: themes/official/active/<id> and themes/community/active/<id>."""
    return {p.parent.name: p.parent for p in sorted(themes.glob("*/active/*/theme.json"))}


def pack(home):
    src = home / "theme.json"
    # LF always, so a Windows checkout builds the same bytes.
    files = [("theme.json", src.read_bytes().replace(b"\r\n", b"\n"))]
    folder = home / "files"
    if folder.is_dir():
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                files.append(("assets/" + f.relative_to(folder).as_posix(), f.read_bytes()))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, data in files:
            info = zipfile.ZipInfo(name, DATE)
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, data)
    return buf.getvalue()


def build(old_stats):
    homes = folders()
    ids = sorted(homes)
    packs, entries = {}, []
    for tid in ids:
        t = json.loads((homes[tid] / "theme.json").read_text(encoding="utf-8"))
        data = pack(homes[tid])
        name = f"themes/{tid}-{t['version']}.theme"
        packs[name] = data
        entries.append({"id": tid, "version": t["version"], "sha256": hashlib.sha256(data).hexdigest(),
                        "size": len(data), "name": t["name"], "min_app_version": MIN_APP})
    payload = {"kind": "themes", "counter": 0, "entries": entries}
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    stats = {}
    for tid in ids:
        stats[tid] = old_stats.get(tid) or {"downloads": 0, "week": 0, "listed": today}
    return packs, payload, stats


def unraised(payload, published):
    """A message per theme whose pack differs from the published one with the same version."""
    old = {(e["id"], e["version"]): e["sha256"] for e in published["entries"]}
    homes = folders()
    where = lambda tid: homes[tid].relative_to(root).as_posix() if tid in homes else f"themes/.../{tid}"
    return [f"{where(e['id'])}/ changed, but its version is still {e['version']}, which is already published "
            f"and can't change. Raise \"version\" in {where(e['id'])}/theme.json."
            for e in payload["entries"] if old.get((e["id"], e["version"]), e["sha256"]) != e["sha256"]]


def dump(obj):
    return (json.dumps(obj, indent="\t", ensure_ascii=False) + "\n").encode("utf-8")


def main(args):
    check = "--check" in args
    pay_path, stat_path = out / "themes.payload.json", out / "stats.json"
    old_stats = json.loads(stat_path.read_text(encoding="utf-8")) if stat_path.is_file() else {}
    packs, payload, stats = build(old_stats)
    if "--published" in args:
        published = json.loads(pathlib.Path(args[args.index("--published") + 1]).read_text(encoding="utf-8"))
        problems = unraised(payload, published)
        for p in problems:
            print(p)
        if problems:
            return 1
    # The counter goes up by one whenever the entries change; the signing step uses it as is.
    old = json.loads(pay_path.read_text(encoding="utf-8")) if pay_path.is_file() else None
    payload["counter"] = old["counter"] if old and old["entries"] == payload["entries"] else (old["counter"] + 1 if old else 1)
    want = {pay_path: dump(payload), stat_path: dump(stats)}
    want.update({out / n: b for n, b in packs.items()})
    stale = sorted(p for p in (out / "themes").glob("*.theme") if p not in want) if (out / "themes").is_dir() else []
    if check:
        bad = [p.relative_to(root).as_posix() for p, b in want.items() if not p.is_file() or p.read_bytes() != b]
        bad += [f"{p.relative_to(root).as_posix()} (no theme makes it)" for p in stale]
        for b in bad:
            print(f"out of date: {b}")
        if bad:
            print("run python .github/scripts/build.py and commit list/")
            return 1
        print(f"list/ is up to date: {len(packs)} pack(s), {sum(map(len, packs.values())) // 1024} KB")
        return 0
    (out / "themes").mkdir(parents=True, exist_ok=True)
    for p in stale:
        p.unlink()
    for p, b in want.items():
        p.write_bytes(b)
    for n, b in sorted(packs.items()):
        print(f"{n}  {len(b) // 1024} KB")
    print(f"counter {payload['counter']}, {sum(map(len, packs.values())) // 1024} KB in all")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
