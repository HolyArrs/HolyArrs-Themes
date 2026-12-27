"""Checks theme files.

    python .github/scripts/check.py
        every theme under themes/official and themes/community, active and
        inactive, and the layout itself (what the pull request check runs)
    python .github/scripts/check.py themes/<official|community>/<active|inactive>/<id>
        one theme

Uses only the Python standard library. Prints every problem, exits 1 if there is one.
The rules come from themes/schema.json, the same file HolyArrs checks against, and
the pack limits are the ones HolyArrs uses when it installs a theme.
"""
import json
import pathlib
import re
import sys
import unicodedata

root = pathlib.Path(__file__).resolve().parents[2]
themes = root / "themes"
# themes/<owner>/<state>/<id>/theme.json
OWNERS = ("official", "community")
STATES = ("active", "inactive")
cards = root / "docs/assets/cards"
schema = json.loads((themes / "schema.json").read_text(encoding="utf-8"))

KB = 1024
# HolyArrs' pack limits (theme_packs.go): per file by kind, 40 files, 4 MB unpacked.
ASSET_CAPS = {"webp": 512 * KB, "avif": 512 * KB, "png": 512 * KB, "mp4": 2048 * KB, "webm": 2048 * KB,
              "woff2": 256 * KB, "ogg": 2048 * KB}
PACK_FILES = 40
PACK_TOTAL = 4096 * KB
CARD_CAP = 32 * KB
COLOUR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|(rgb|hsl)a?\([^()]{1,60}\))$")
ASSET_RE = re.compile(r"^([a-z0-9][a-z0-9-]{0,31}/)?[a-z0-9][a-z0-9_-]{0,63}\.([a-z0-9]{2,5})$")
DIR_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}/$")
GITHUB_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
CONTACT_RE = re.compile(r"https://\S+|[^\s@]+@[^\s@]+\.[^\s@]+")
# Our address, site and GitHub page (HolyArrs view.ts theirContact).
OURS_RE = re.compile(r"(@|//)([^/]*\.)?holyarrs\.com\.?([/:?#]|$)|//(www\.)?github\.com/holyarrs([/?#]|$)", re.I)
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
FIXED = ("type", "shape", "effects")
TOP = {"format", "id", "name", "author", "version", "description", "github", "contact", "light", "dark", "overrides",
       *FIXED, *schema["sections"]}


# Written in capitals in any name.
CAPITALS = {"AMOLED", "ASCII", "CRT", "HD", "HDR", "II", "III", "IV", "LCARS", "LED", "NASA", "OLED", "RGB", "TV", "UI", "VHS"}


def written(name):
    """A name all in capitals or all in small letters, written as a title: "KOKO BLUE" and "koko blue" are Koko Blue.
    Every other name stays as its author wrote it."""
    name = unicodedata.normalize("NFC", name)
    if not (name.isupper() or name.islower()) or not re.search("[A-Za-z]", name):
        return name
    if name.isupper() and " " not in name.strip() and sum(ch.isalpha() for ch in name) <= 4:
        return name  # one short word, such as NASA
    word = lambda m: m.group() if m.group() in CAPITALS else m.group()[0].upper() + m.group()[1:].lower()
    return re.sub(r"(?<![^\W_])[^\W\d_]+(?:['\u2019][^\W\d_]+)*", word, name)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def allowed(rule, value, used):
    """A rule is a list of choices, a [min, max, default] range, a switch, or a kind of value."""
    if isinstance(rule, list):
        if len(rule) == 3 and all(is_num(x) for x in rule):
            return is_num(value) and rule[0] <= value <= rule[1]
        return value in rule
    if isinstance(rule, bool):
        return isinstance(value, bool)
    if not isinstance(value, str):
        return False
    if rule == "colour":
        return bool(COLOUR_RE.match(value.strip()))
    if rule == "dir":
        used.append(value)
        return bool(DIR_RE.match(value))
    if rule.startswith("text:"):
        return 0 < len(value) <= int(rule[5:])
    if rule.startswith("asset:"):
        m = ASSET_RE.match(value)
        used.append(value)
        return bool(m) and m.group(2) in schema["assets"][rule[6:]]
    return False


def check_block(say, where, rules, block, used):
    if not isinstance(block, dict):
        say(f"{where} must be an object")
        return
    for k, v in block.items():
        rule = rules.get(k)
        if rule is None:
            say(f"{where}: unknown key {k!r}")
        elif isinstance(rule, dict):
            check_block(say, f"{where}.{k}", rule, v, used)
        elif not allowed(rule, v, used):
            say(f"{where}.{k} = {v!r} is not allowed (see themes/schema.json)")


def check_theme(path):
    problems = []
    say = lambda msg: problems.append(f"{path.relative_to(root).as_posix()}: {msg}")
    raw = path.read_bytes()
    if len(raw) > schema["maxBytes"]:
        say(f"is {len(raw)} bytes, the cap is {schema['maxBytes']}")
    try:
        t = json.loads(raw)
    except ValueError as e:
        say(f"is not valid JSON ({e})")
        return problems
    if not isinstance(t, dict):
        say("must be a JSON object")
        return problems
    for k in sorted(set(t) - TOP):
        say(f"unknown key {k!r}")
    if t.get("format") != schema["format"]:
        say(f"format must be {schema['format']}")
    tid = t.get("id")
    if not isinstance(tid, str) or not re.match(schema["idPattern"], tid):
        say("id must be lowercase letters, numbers and dashes, up to 40 characters")
    elif tid != path.parent.name:
        say(f"id {tid!r} must match the folder name")
    for key, cap in (("name", schema["nameMax"]), ("author", schema["authorMax"]), ("version", schema["versionMax"])):
        v = t.get(key)
        if not isinstance(v, str) or not v.strip() or len(v) > cap:
            say(f"{key} must be text, 1 to {cap} characters")
    for key in ("name", "author"):
        v = t.get(key)
        if isinstance(v, str) and (not v.isprintable() or v != " ".join(v.split())):
            say(f"{key} must be one line, with no hidden characters and no extra spaces")
    author = t.get("author")
    if isinstance(author, str) and path.parents[2].name != "official":
        if "".join(ch for ch in unicodedata.normalize("NFKC", author).casefold() if ch.isalnum()) == "holyarrs":
            say("author HolyArrs is only for the themes in themes/official; use your own name")
        github = t.get("github")
        if "github" in t and (not isinstance(github, str) or not GITHUB_RE.fullmatch(github) or github.casefold() == "holyarrs"):
            say("github must be your GitHub name, without @ or a link; your name on the theme opens that profile")
        if OURS_RE.search(str(t.get("contact", ""))):
            say("contact must be your own, not one of HolyArrs")
    if "contact" in t and not (isinstance(t["contact"], str) and len(t["contact"]) <= 200 and CONTACT_RE.fullmatch(t["contact"])):
        say("contact must be an email or an https link, up to 200 characters")
    name = t.get("name")
    if isinstance(name, str) and written(name) != unicodedata.normalize("NFC", name):
        say(f"name {name!r} should be written like {written(name)!r}")
    if isinstance(t.get("version"), str) and not VERSION_RE.match(t["version"]):
        say("version must be three numbers, like 1.0.0 (the list and the pack use it)")
    for mode in ("light", "dark"):
        pal = t.get(mode)
        if not isinstance(pal, dict):
            say(f"{mode} palette is missing")
            continue
        for k in sorted(set(pal) - set(schema["palette"])):
            say(f"{mode}: unknown colour {k!r}")
        for k in schema["palette"]:
            if k in pal and not (isinstance(pal[k], str) and COLOUR_RE.match(pal[k].strip())):
                say(f"{mode}.{k} is not a colour")
    used = []
    for sec in FIXED:
        if sec in t:
            rules = dict(schema[sec])
            if sec == "effects":
                rules["tintColour"] = "colour"  # the colour for tint "custom"
            check_block(say, sec, rules, t[sec], used)
    for sec, rules in schema["sections"].items():
        if sec in t:
            check_block(say, sec, rules, t[sec], used)
    over = t.get("overrides")
    if over is not None:
        if not isinstance(over, dict) or set(over) - {"light", "dark"}:
            say("overrides holds only light and dark")
        else:
            for mode, block in over.items():
                if not isinstance(block, dict):
                    say(f"overrides.{mode} must be an object")
                    continue
                for sec, v in block.items():
                    if sec not in schema["overridable"]:
                        say(f"overrides.{mode}: {sec!r} can't change per mode")
                    else:
                        check_block(say, f"overrides.{mode}.{sec}", schema["sections"][sec], v, used)
    if isinstance(tid, str):
        problems += check_files(tid, path.parent, used)
    return problems


def check_files(tid, home, used):
    """The cards, and the theme's files/ folder: every file it names is there, nothing else is.

    Cards are made after the merge (publish.yml), so a pull request needn't
    bring them; any it does bring must fit the cap, and are replaced."""
    problems = []
    for mode in ("light", "dark"):
        card = cards / f"{tid}-{mode}.webp"
        if card.is_file() and card.stat().st_size > CARD_CAP:
            problems.append(f"card {card.name} is {card.stat().st_size // KB} KB, the cap is {CARD_CAP // KB} KB")
    where = home.relative_to(root).as_posix()
    # A link could put a file from outside the theme into the pack.
    links = [x for x in (home, *sorted(home.rglob("*"))) if x.is_symlink()]
    if links:
        return [f"{x.relative_to(root).as_posix()}: is a link; send the file itself" for x in links]
    for f in sorted(home.iterdir()):
        if f.name not in ("theme.json", "files"):
            problems.append(f"{where}/{f.name}: a theme's folder holds only theme.json and files/ (pictures and video go in files/)")
    folder = home / "files"
    files = sorted(f for f in folder.rglob("*") if f.is_file()) if folder.is_dir() else []
    names = {f.relative_to(folder).as_posix() for f in files}
    for u in used:
        if u.endswith("/"):
            if not any(n.startswith(u) for n in names):
                problems.append(f"{where}/theme.json: folder {u} is empty or missing in {where}/files/")
        elif u not in names:
            problems.append(f"{where}/theme.json: {u} is missing from {where}/files/")
    total = 0
    for f in files:
        rel = f.relative_to(root).as_posix()
        name = f.relative_to(folder).as_posix()
        size = f.stat().st_size
        total += size
        cap = ASSET_CAPS.get(f.suffix.lower().lstrip("."))
        if not ASSET_RE.match(name) or cap is None:
            problems.append(f"{rel}: not a file a theme may hold (lowercase names, one folder deep, "
                            f"{', '.join(sorted(ASSET_CAPS))})")
        elif size > cap:
            problems.append(f"{rel}: is {size // KB} KB, the cap is {cap // KB} KB")
        if not any(name == u or (u.endswith("/") and name.startswith(u)) for u in used):
            problems.append(f"{rel}: the theme file never uses it")
    if len(files) + 1 > PACK_FILES:
        problems.append(f"{where}/files/: {len(files)} files, a pack holds up to {PACK_FILES - 1} besides the theme")
    if total > PACK_TOTAL - schema["maxBytes"]:
        problems.append(f"{where}/files/: {total // KB} KB together, a pack holds up to {PACK_TOTAL // KB} KB")
    return problems


def check_layout():
    """Only themes/<official|community>/<active|inactive>/<id>/ folders, plus the READMEs and .gitkeep files."""
    problems = []
    shape = "a theme goes in themes/<official|community>/<active|inactive>/<id>/theme.json"
    for x in sorted(themes.iterdir()):
        if x.is_file():
            if x.name not in ("schema.json", "README.md"):
                problems.append(f"themes/{x.name}: {shape}")
        elif x.name not in OWNERS:
            problems.append(f"themes/{x.name}/: {shape}")
    for owner in OWNERS:
        if not (themes / owner).is_dir():
            continue
        for x in sorted((themes / owner).iterdir()):
            rel = x.relative_to(root).as_posix()
            if x.is_file():
                if x.name not in ("README.md", ".gitkeep"):
                    problems.append(f"{rel}: {shape}")
            elif x.name not in STATES:
                problems.append(f"{rel}/: {shape}")
            else:
                for y in sorted(x.iterdir()):
                    yrel = y.relative_to(root).as_posix()
                    if y.is_file() and y.name != ".gitkeep":
                        problems.append(f"{yrel}: {shape}")
                    elif y.is_dir() and not (y / "theme.json").is_file():
                        problems.append(f"{yrel}/: no theme.json in this folder")
    return problems


def main(args):
    if args:
        paths = [p / "theme.json" if p.is_dir() else p for p in (pathlib.Path(a).resolve() for a in args)]
    else:
        paths = sorted(themes.glob("*/*/*/theme.json"))
    problems = []
    for p in paths:
        problems += check_theme(p)
    # The layout, and folders and cards that belong to no theme.
    if not args:
        problems += check_layout()
        ids = {p.parent.name for p in paths}
        seen = {}
        for p in paths:
            seen.setdefault(p.parent.name, []).append(p.parent.relative_to(root).as_posix())
        for tid, homes in sorted(seen.items()):
            if len(homes) > 1:
                problems.append(f"{tid}: one id, more than one folder ({', '.join(homes)})")
        for c in sorted(cards.glob("*.webp")):
            if c.stem.rsplit("-", 1)[0] not in ids:
                problems.append(f"docs/assets/cards/{c.name}: no theme with this id")
    for p in problems:
        print(p)
    print(f"{len(paths)} theme(s) checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
