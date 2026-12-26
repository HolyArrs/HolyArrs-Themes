"""Draws the theme gallery pictures for the README, in a dark and a light version.

    python .github/scripts/gallery.py [--stats stats.json] [--out docs/assets]
    python .github/scripts/gallery.py --alt     print the picture's alt text

Reads the active themes (themes/*/active/*/theme.json) and, if given, stats.json (download counts, like the
live https://api.holyarrs.com/addons/themes/stats.json). Writes themes-{dark,light}.svg with
the first 3 themes and themes-more-{dark,light}.svg with the rest, each with a
narrow -narrow.svg pair for phones. The pictures hold no outside links (GitHub
blocks those inside SVG) and no time stamp, so a file only changes when a theme
or a download count changes. Each theme's mark is drawn from its own dark colours;
our own themes carry the HolyArrs avatar. A theme's author is a name, not a GitHub
login, so everyone else gets their initial.
"""
import argparse
import base64
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pixel_glyphs import GLYPHS  # noqa: E402
from xml.sax.saxutils import escape

root = pathlib.Path(__file__).resolve().parents[2]
MAX_ROWS = 100
W, ROW, TOP = 880, 76, 60

# holyarrs.com tokens (retro.css)
THEMES = {
    "dark": dict(bg="#1C1F22", vig="#16181B", card="#25292D", line="#EDEDEA", rule="#454B51", text="#EDEDEA",
                 muted="#B8BCC1", accent="#E5483C", on="#0B0D10", chip="#16181B", dither="#2C3135", icon="#3A4045",
                 scan="#000000", scano=".22", dto=".8", grain=".09"),
    "light": dict(bg="#F3F3F1", vig="#E9E9E6", card="#FFFFFF", line="#0B0D10", rule="#C9C9C5", text="#0B0D10",
                  muted="#4A4E55", accent="#C9271D", on="#FFFFFF", chip="#E9E9E6", dither="#D6D6D2", icon="#C4C4BF",
                  scan="#0B0D10", scano=".035", dto=".6", grain=".07"),
}
ICONS = {  # small pixel pictures scattered on the background, as on holyarrs.com
    "note": ["...####", "...#..#", "...#..#", "...#..#", ".###.##", "####.##", ".##...."],
    "star": ["...#...", "..###..", "#######", ".#####.", ".##.##.", "##...##"],
    "play": ["#....", "###..", "#####", "###..", "#...."],
    "tv": [".#...#.", "..#.#..", "#######", "#.....#", "#.....#", "#######"],
}


def x(s):
    return escape(str(s), {'"': "&quot;"})


def cut(s, n=90):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1].rstrip(" ,.;") + "…"


def count(n):
    for size, unit in ((1_000_000, "M"), (1000, "k")):
        if n >= size:
            return f"{n / size:.1f}".rstrip("0").rstrip(".") + unit
    return str(n)


MAX_PIC = 20_000


def fetch(url):
    """The bytes at url, or None."""
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            return r.read() if r.status == 200 else None
    except Exception:
        return None


def data(raw, kind):
    """A data: link for small PNG, JPEG, WebP or SVG bytes, else ""."""
    if not raw or len(raw) > MAX_PIC:
        return ""
    mime = ("image/png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg" if raw[:3] == b"\xff\xd8\xff"
            else "image/webp" if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
            else "image/svg+xml" if kind == "svg" and b"<svg" in raw[:400] and b"<script" not in raw.lower() else "")
    return f"data:{mime};base64," + base64.b64encode(raw).decode() if mime else ""


def avatar(login):
    if not all(ch.isalnum() or ch == "-" for ch in login) or not login:
        return ""
    return data(fetch(f"https://github.com/{login}.png?size=64"), "png")


FIRST = 3  # themes in the first picture; the rest go in the "more" picture


def mark(t):
    """A small square in the theme's own dark background and accent colours."""
    d = t.get("dark") or t.get("light") or {}
    ok = lambda v, dflt: v if isinstance(v, str) and len(v) <= 40 and all(ch.isalnum() or ch in "#(),./% " for ch in v) else dflt
    bg, ac = ok(d.get("bg"), "#111111"), ok(d.get("accent"), "#e5483c")
    raw = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 26 26"><rect width="26" height="26" fill="{bg}"/>'
           f'<rect x="7" y="7" width="12" height="12" fill="{ac}"/></svg>').encode()
    return data(raw, "svg")


def load(folder, stats, pictures=True):
    """The themes to show, in the order of the list (by id)."""
    out = []
    for f in sorted(pathlib.Path(folder).glob("*/active/*/theme.json"), key=lambda f: f.parent.name):
        try:
            t = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(t, dict):
            continue
        tid = str(t.get("id") or f.parent.name)
        s = stats.get(tid) if isinstance(stats, dict) else None
        d = s.get("downloads", 0) if isinstance(s, dict) else 0
        authors = [str(t["author"])] if t.get("author") else []
        out.append(dict(id=tid, name=str(t.get("name", tid)), desc=t.get("description", ""), authors=authors,
                        tag=str(t.get("version", "")), downloads=d if isinstance(d, int) else 0,
                        logo=mark(t) if pictures else "", avatar=avatar("HolyArrs") if f.parents[2].name == "official" and pictures else ""))
    return out


def alt(items, lead="Themes you can install"):
    if not items:
        return f"{lead}: none yet"
    return f"{lead}: " + "; ".join(
        f"{p['name']} by {', '.join(p['authors']) or 'unknown'}, version {p['tag']}" for p in items)


def wrap(s, n, lines):
    """Splits s into at most `lines` lines of about n characters, cutting the last one."""
    words, out, cur = " ".join(str(s).split()).split(" "), [], ""
    for i, w in enumerate(words):
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
            if len(out) == lines:
                return out[:-1] + [cut(out[-1] + " " + " ".join(words[i:]), n)]
        else:
            cur = (cur + " " + w).strip()
    return out + [cur] if cur else out


def pixel(text, x0, y, size, fill, used, anchor="start"):
    """Pixel-font text drawn as outline paths (no font file); None when a character has no glyph."""
    t = str(text).upper()
    if not t or any(ch not in GLYPHS for ch in t):
        return None
    k, track = size / 100, size * .16
    adv = [GLYPHS[ch][0] * k + track for ch in t]
    width = sum(adv) - track
    cx = x0 - (width / 2 if anchor == "middle" else width if anchor == "end" else 0)
    out = []
    for ch, a in zip(t, adv):
        if GLYPHS[ch][1]:
            used.add(ch)
            out.append(f'<use href="#p{ord(ch)}" transform="translate({cx:.1f} {y:.1f}) scale({k:.2f})"/>')
        cx += a
    return f'<g fill="{fill}">' + "".join(out) + "</g>", width


def icon(name, x0, y, s, col):
    d = "".join(f"M{cx} {r}h1v1h-1z" for r, row in enumerate(ICONS[name]) for cx, ch in enumerate(row) if ch == "#")
    return f'<path transform="translate({x0} {y}) scale({s})" d="{d}" fill="{col}" shape-rendering="crispEdges"/>'


def background(w, h, c):
    """The holyarrs.com backdrop: 4px dither, scanlines, a soft vignette, a faint grain and pixel pictures."""
    defs = (f'<pattern id="dt" width="4" height="4" patternUnits="userSpaceOnUse"><path d="M0 0h2v2H0zM2 2h2v2H2z" fill="{c["dither"]}" fill-opacity="{c["dto"]}"/></pattern>'
            f'<pattern id="sl" width="3" height="3" patternUnits="userSpaceOnUse"><rect y="2" width="3" height="1" fill="{c["scan"]}" fill-opacity="{c["scano"]}"/></pattern>'
            f'<radialGradient id="v" cx=".5" cy=".45" r=".75"><stop offset=".5" stop-color="{c["vig"]}" stop-opacity="0"/><stop offset="1" stop-color="{c["vig"]}" stop-opacity=".9"/></radialGradient>'
            '<filter id="gr" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="7" stitchTiles="stitch"/>'
            '<feColorMatrix values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 2.2 0 0 0 -1"/><feComposite in="SourceGraphic" operator="in"/></filter>')
    body = [f'<rect width="{w}" height="{h}" rx="6" fill="{c["bg"]}"/>', f'<rect width="{w}" height="{h}" rx="6" fill="url(#dt)"/>',
            f'<rect width="{w}" height="{h}" rx="6" fill="url(#v)"/>', f'<rect width="{w}" height="{h}" rx="6" fill="url(#sl)"/>',
            f'<rect width="{w}" height="{h}" rx="6" fill="{c["text"]}" filter="url(#gr)" opacity="{c["grain"]}"/>']
    names = ("star", "note", "play", "tv")
    spots = [(names[i % 4], round(w * f), 5) for i, f in enumerate((.18, .47, .81))]
    spots += [(names[(i + 2) % 4], round(w * f), h - 19) for i, f in enumerate((.09, .56, .9))]
    body += [icon(n, sx, sy, 2, c["icon"]) for n, sx, sy in spots]
    return defs, body


def chip(label, tx, y, c, used):
    """Chunky pixel version tag: red block with an ink offset shadow."""
    pt = pixel(label, 0, 0, 13, "#FFFFFF", set())
    bw = (pt[1] if pt else 7.5 * len(label)) + 16
    o = [f'<rect x="{tx + 3:.0f}" y="{y + 3}" width="{bw:.0f}" height="22" fill="{c["line"]}"/>',
         f'<rect x="{tx:.0f}" y="{y}" width="{bw:.0f}" height="22" fill="{c["accent"]}"/>']
    if pt:
        o.append(pixel(label, tx + bw / 2, y + 16, 13, "#FFFFFF", used, "middle")[0])
    else:
        o.append(f'<text x="{tx + bw / 2:.0f}" y="{y + 15.5}" text-anchor="middle" class="v" fill="#FFFFFF">{x(label)}</text>')
    return o


def svg(items, theme, narrow=False, lead="Themes you can install"):
    c = THEMES[theme]
    w = 440 if narrow else W
    lines = 3 if narrow else 2
    per = 46 if narrow else 84
    shown = items[:MAX_ROWS]
    more = len(items) - len(shown)
    rowh = 58 + lines * 21 + (24 if narrow else 0)
    pad, gap = 24, 16
    h = pad + max(len(shown), 1) * (rowh + gap) + (44 if more else 0) + pad - gap + 4
    used, rows = set(), []
    if not shown:
        rows.append(f'<text x="{w / 2}" y="{pad + rowh / 2 + 6:.0f}" text-anchor="middle" class="nm" fill="{c["muted"]}">No themes yet</text>')
    for i, p in enumerate(shown):
        y = pad + i * (rowh + gap)
        cw = w - 2 * pad - 4
        name = cut(p["name"], 22 if narrow else 28)
        tag = cut(p["tag"], 16)
        rows += [f'<g class="r" style="animation-delay:{i * 80}ms">',
                 f'<rect x="{pad + 4}" y="{y + 4}" width="{cw}" height="{rowh}" fill="{c["accent"]}"/>',
                 f'<rect x="{pad + .75}" y="{y + .75}" width="{cw - 1.5}" height="{rowh - 1.5}" fill="{c["card"]}" stroke="{c["line"]}" stroke-width="1.5"/>',
                 f'<rect x="{pad + 15.5}" y="{y + 13.5}" width="31" height="31" fill="{c["chip"]}" stroke="{c["line"]}"/>']
        if p.get("logo", "").startswith("data:"):
            rows.append(f'<image x="{pad + 18}" y="{y + 16}" width="26" height="26" href="{x(p["logo"])}"/>')
        else:
            rows += [f'<rect x="{pad + 16}" y="{y + 14}" width="30" height="30" fill="{c["accent"]}"/>',
                     f'<text x="{pad + 31}" y="{y + 35}" text-anchor="middle" class="i" fill="{c["on"]}">{x((p["name"] or "?")[0].upper())}</text>']
        nx = pad + 60
        # The pixel font has capitals only, so a name is written in normal letters, as its author wrote it. textLength
        # keeps the version tag next to it whatever font the reader has.
        nw = sum(17 if ord(ch) > 0x2E80 else 5.5 if ch in " iIjl.,'" else 7.5 if ch in "frt-()" else 15.5 if ch in "mwMW" else 12.5 if ch.isupper() else 10.6 for ch in name)
        rows.append(f'<text x="{nx}" y="{y + 37}" class="nm" textLength="{nw:.0f}" fill="{c["text"]}">{x(name)}</text>')
        if tag:
            rows += chip("V" + tag if tag[:1].isdigit() else tag, nx + nw + 14, y + 17, c, used)
        for j, ln in enumerate(wrap(p["desc"], per, lines)):
            rows.append(f'<text x="{pad + 18}" y="{y + 70 + j * 21}" class="d" fill="{c["muted"]}">{x(ln)}</text>')
        by = x(cut(", ".join(p["authors"]), 24))
        dl = f"{count(p['downloads'])} downloads" if p["downloads"] > 0 else ""
        if narrow:
            meta = " · ".join(v for v in (f"by {by}" if by else "", dl) if v)
            rows.append(f'<text x="{pad + 18}" y="{y + rowh - 16}" class="d" fill="{c["text"]}">{meta}</text>')
        else:
            ex = w - pad - 22
            rows.append(f'<text x="{ex}" y="{y + 35}" text-anchor="end" class="d" fill="{c["text"]}">{by}</text>')
            bx = ex - 8.4 * len(by) - 20
            if by and p.get("avatar", "").startswith("data:"):
                rows += [f'<image x="{bx - 11:.0f}" y="{y + 18}" width="22" height="22" href="{x(p["avatar"])}"/>',
                         f'<rect x="{bx - 11.5:.0f}" y="{y + 17.5}" width="23" height="23" fill="none" stroke="{c["line"]}"/>']
            elif by:
                rows += [f'<rect x="{bx - 11.5:.0f}" y="{y + 17.5}" width="23" height="23" fill="{c["chip"]}" stroke="{c["line"]}"/>',
                         f'<text x="{bx:.0f}" y="{y + 33.5}" text-anchor="middle" class="v" fill="{c["text"]}">{x(by[0].upper())}</text>']
            if dl:
                rows.append(f'<text x="{bx - 20:.0f}" y="{y + 35}" text-anchor="end" class="d" fill="{c["muted"]}">{dl} ·</text>')
        rows.append("</g>")
    if more:
        y = pad + len(shown) * (rowh + gap)
        rows.append(f'<text x="{w / 2}" y="{y + 24}" text-anchor="middle" class="d" fill="{c["muted"]}">+{more} more on the list</text>')
    bdefs, back = background(w, h, c)
    glyphs = "".join(f'<path id="p{ord(ch)}" d="{GLYPHS[ch][1]}"/>' for ch in sorted(used))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{x(alt(items, lead))}">',
         "<style>text{font-family:-apple-system,BlinkMacSystemFont,\"Segoe UI\",system-ui,\"Noto Sans\",Ubuntu,sans-serif}"
         ".nm{font-size:19px;font-weight:600}.d{font-size:16px}.v{font-size:13px;font-weight:700}.i{font-size:15px;font-weight:700}"
         "@media (prefers-reduced-motion:no-preference){.r{animation:in .3s steps(3,end) backwards}}"
         "@keyframes in{from{opacity:.4;transform:translateY(6px)}}</style>",
         f"<defs>{glyphs}{bdefs}</defs>", *back, *rows, "</svg>"]
    return "\n".join(o) + "\n"


def draw(themes, out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for n, part in (("themes", themes[:FIRST]), ("themes-more", themes[FIRST:])):
        for t in THEMES:
            for narrow, sfx in ((False, ""), (True, "-narrow")):
                f = out / f"{n}-{t}{sfx}.svg"
                if part:
                    f.write_text(svg(part, t, narrow=narrow), encoding="utf-8", newline="\n")
                elif n == "themes-more" and f.exists():
                    f.unlink()


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--stats")
    a.add_argument("--out", default=str(root / "docs" / "assets"))
    a.add_argument("--themes", default=str(root / "themes"))
    a.add_argument("--alt", action="store_true")
    o = a.parse_args(argv)
    stats = {}
    if o.stats and pathlib.Path(o.stats).exists():
        try:
            stats = json.loads(pathlib.Path(o.stats).read_text(encoding="utf-8"))
        except Exception:
            stats = {}
    themes = load(o.themes, stats, pictures=not o.alt)
    if o.alt:
        print(alt(themes))
        return
    draw(themes, o.out)
    print(f"gallery: {len(themes)} theme(s) drawn to {o.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
