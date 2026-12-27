"""Tests for check.py and build.py: the real themes pass, and broken copies fail."""
import json
import pathlib
import shutil
import sys
import tempfile

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import build  # noqa: E402
import check  # noqa: E402
import readme  # noqa: E402
import site_list  # noqa: E402

failed = 0


def expect(name, ok, problems):
    global failed
    if bool(problems) == ok:
        failed += 1
        print(f"FAIL {name}: {problems}")


real = sorted(check.themes.glob("*/*/*/theme.json"))
for p in real:
    expect(p.parent.name, True, check.check_theme(p))

md = readme.esc("[x](http://y) <b> `c` *d*\n\n# e @f https://g")
expect("the list page shows a name as plain text", True, [md] if set(md) & set("[](<>`*@/\n") else [])

# Retro has no pictures, so a broken copy fails only for what the case breaks.
base = json.loads((check.themes / "official/active/retro/theme.json").read_text(encoding="utf-8"))
base["author"], base["github"] = "Koko", "koko"  # the copies are community themes
tid = base["id"]
cases = {
    "unknown key": lambda t: t.update(extra=1),
    "bad id": lambda t: t.update(id="Bad Id"),
    "name in capitals": lambda t: t.update(name="KOKO BLUE"),
    "name in small letters": lambda t: t.update(name="koko blue"),
    "name on two lines": lambda t: t.update(name="Koko\n\n# Blue"),
    "hidden character in the author": lambda t: t.update(author="Ko\u202eko"),
    "a link instead of a GitHub name": lambda t: t.update(github="https://github.com/koko"),
    "our GitHub name on a community theme": lambda t: t.update(github="HolyArrs"),
    "our email on a community theme": lambda t: t.update(contact="support@holyarrs.com"),
    "our site on a community theme": lambda t: t.update(contact="https://holyarrs.com/x"),
    "a contact that is neither email nor link": lambda t: t.update(contact="call me"),
    "our name on a community theme": lambda t: t.update(author="Holy Arrs"),
    "long name": lambda t: t.update(name="x" * 41),
    "bad colour": lambda t: t["light"].update(bg="red; }"),
    "unknown colour": lambda t: t["dark"].update(sparkle="#fff"),
    "radius out of range": lambda t: t["shape"].update(radius=99),
    "unknown particles": lambda t: t["effects"].update(particles="fireworks"),
    "too big": lambda t: t.update(author="y" * 9000),
    "bad version": lambda t: t.update(version="1"),
    "unknown section key": lambda t: t.update(surface={"sparkle": 1}),
    "bad tint colour": lambda t: t["effects"].update(tintColour="url(x)"),
    "missing picture": lambda t: t.update(backdrop={"light": {"image": "nope.webp"}}),
    "font as a picture": lambda t: t.update(backdrop={"light": {"image": "x.woff2"}}),
    "override not allowed": lambda t: t.update(overrides={"dark": {"backdrop": {}}}),
}
for name, want in {"KOKO BLUE": "Koko Blue", "koko blue": "Koko Blue", "MATRIX": "Matrix", "DOOM II": "Doom II", "AMOLED BLACK": "AMOLED Black",
                   "CATPPUCCIN FRAPPÉ": "Catppuccin Frappé", "DON'T PANIC": "Don't Panic", "BLUE-GREEN": "Blue-Green",
                   "the wrong one": "The Wrong One", "Koko Blue": "Koko Blue", "Captain The Wrong": "Captain The Wrong",
                   "OLED": "OLED", "OLED Black": "OLED Black", "Lord of the Rings": "Lord of the Rings", "iPhone": "iPhone",
                   "AMOLED Black": "AMOLED Black", "Nord v2": "Nord v2", "Vincent van Gogh": "Vincent van Gogh",
                   "Café del Mar": "Café del Mar", "Sci-fi": "Sci-fi", "თბილისი": "თბილისი", "Theme 2B": "Theme 2B", "80s Neon": "80s Neon", "深海": "深海", "Ночь": "Ночь"}.items():
    expect(f"{name} is written {want}", True, [] if check.written(name) == want else [check.written(name)])
home = check.themes / "community/active" / f"zz-test-{tid}"
test = home / "theme.json"
home.mkdir()
for name, change in cases.items():
    t = json.loads(json.dumps(base))
    t["id"] = home.name
    change(t)
    test.write_text(json.dumps(t, indent="\t"), encoding="utf-8")
    try:
        # The test copy has no cards; only the file itself is under test here.
        expect(name, False, [p for p in check.check_theme(test) if "card" not in p])
    finally:
        test.unlink()

# Cards are optional (made after the merge), but one that is there must fit the cap.
t = json.loads(json.dumps(base))
t["id"] = home.name
test.write_text(json.dumps(t, indent="\t"), encoding="utf-8")
big = check.cards / f"{home.name}-light.webp"
try:
    expect("no cards", True, [p for p in check.check_theme(test) if p.startswith("card ")])
    made = not big.parent.exists()  # cards live on the published branch, so main has no folder for them
    big.parent.mkdir(parents=True, exist_ok=True)
    big.write_bytes(b"x" * (check.CARD_CAP + 1))
    expect("card too big", False, [p for p in check.check_theme(test) if p.startswith("card ")])
    big.unlink()
    if made:
        big.parent.rmdir()
    expect("good copy", True, check.check_theme(test))
    # A published version never changes: an edit needs a higher version.
    unraised = lambda published: [p for p in build.unraised(build.build({})[1], published) if home.name in p]
    before = build.build({})[1]
    new = {"entries": [e for e in before["entries"] if e["id"] != home.name]}
    expect("brand new theme", True, unraised(new))
    expect("unchanged theme", True, unraised(before))
    t["author"] = "Someone else"
    test.write_text(json.dumps(t, indent="\t"), encoding="utf-8")
    expect("edit, same version", False, unraised(before))
    with tempfile.TemporaryDirectory() as tmp:
        listed = pathlib.Path(tmp) / "published.json"
        listed.write_bytes(build.dump(before))
        # The website's list: ours first, the author from the theme, big pictures only when both are there.
        pub = pathlib.Path(tmp) / "pub"
        (pub / "list").mkdir(parents=True)
        (pub / "assets/previews").mkdir(parents=True)
        (pub / "list/themes.payload.json").write_bytes(build.dump(before))
        (pub / "assets/previews/retro-light.webp").write_bytes(b"x")
        (pub / "assets/previews/ocean-light.webp").write_bytes(b"x")
        (pub / "assets/previews/ocean-dark.webp").write_bytes(b"x")
        shown = site_list.entries(pub)
        expect("website list: every theme", True, [] if len(shown) == len(before["entries"]) else shown)
        expect("website list: ours first", True, [] if {e["id"] for e in shown[:5]} == {"christmas", "glass", "matrix", "ocean", "retro"} else shown)
        expect("website list: big pictures", True, [] if [e["id"] for e in shown if e["full"]] == ["ocean"] else shown)
        # Stops before it writes anything to list/.
        expect("build refuses the edit", False, build.main(["--published", str(listed)]))
        expect("nothing built", True, list((build.out / "themes").glob(f"{home.name}-*")))
    t["version"] = "99.0.0"
    test.write_text(json.dumps(t, indent="\t"), encoding="utf-8")
    expect("edit, higher version", True, unraised(before))
    # A picture next to theme.json, where it would be left out of the pack.
    stray = home / "light.webp"
    stray.write_bytes(b"x")
    expect("picture outside files/", False, check.check_theme(test))
    stray.unlink()
    try:
        (home / "files").symlink_to(check.themes / "official/active/ocean/files", target_is_directory=True)
    except OSError:
        print("links not tested: this system can't make them")
    else:
        expect("linked folder", False, [p for p in check.check_theme(test) if "is a link" in p])
        (home / "files").unlink()
    # The layouts before official/ and community/: a loose file, and a folder right under themes/.
    old = check.themes / "zz-test-old.json"
    old.write_text("{}", encoding="utf-8")
    try:
        expect("theme outside a folder", False, check.main([]))
    finally:
        old.unlink()
    flat = check.themes / "zz-test-flat"
    flat.mkdir()
    try:
        (flat / "theme.json").write_text("{}", encoding="utf-8")
        expect("theme not under official or community", False, check.check_layout())
    finally:
        shutil.rmtree(flat)
    # The same id in two places.
    twin = check.themes / "official/inactive" / home.name
    twin.mkdir()
    try:
        shutil.copy(test, twin / "theme.json")
        expect("one id in two folders", False, check.main([]))
    finally:
        shutil.rmtree(twin)
    # Inactive themes are checked but not built.
    asleep = check.themes / "community/inactive/zz-test-inactive"
    asleep.mkdir()
    try:
        t["id"] = asleep.name
        (asleep / "theme.json").write_text(json.dumps(t, indent="\t"), encoding="utf-8")
        expect("inactive theme checks", True, check.check_theme(asleep / "theme.json"))
        expect("inactive left out of the list", True,
               [e for e in build.build({})[1]["entries"] if e["id"] == asleep.name])
    finally:
        shutil.rmtree(asleep)
finally:
    big.unlink(missing_ok=True)
    shutil.rmtree(home)

print("ok" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
