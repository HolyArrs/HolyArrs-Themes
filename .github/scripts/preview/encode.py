"""Turns what capture.spec.ts saved into the preview files.

    python encode.py RAW OUT id [id ...]

For each id and mode it writes to OUT:
    cards/<id>-<mode>.webp              720x450, 32 KB or less (the README and list cards)
    previews/<id>-<mode>.webp, .2x.webp the full photo, 1440x900 and 2880x1800
    previews/<id>-<mode>.mp4, .webm     a 6 s seamless loop, no sound
    previews/<id>-<mode>.poster.webp    its first frame
    previews/<id>-<mode>-closeup.*      a 720x450 loop of the part that moves,
                                        only when the motion is small on the full page
Needs ffmpeg (libx264, libvpx-vp9, libwebp) and Pillow.
"""
import pathlib
import subprocess
import sys

from PIL import Image, ImageChops

CARD_CAP = 32 * 1024
W, H = 1440, 900
CW, CH = 720, 450
BITRATE = "1700k"


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def card(png, dst):
    """The photo at half size, as WebP, stepping the quality down until it fits."""
    img = Image.open(png).convert("RGB").resize((CW, CH), Image.LANCZOS)
    for q in range(82, 20, -6):
        img.save(dst, "WEBP", quality=q, method=6)
        if dst.stat().st_size <= CARD_CAP:
            return
    raise SystemExit(f"{dst.name} stays above {CARD_CAP // 1024} KB")


def moving_box(frames):
    """The box (in page pixels) where the frames differ, and how much of the page that is."""
    shots = sorted(frames.glob("*.jpg"))
    if len(shots) < 3:
        return None, 0.0
    small = (W // 10, H // 10)
    pick = [shots[len(shots) * k // 6] for k in range(1, 6)]
    base = Image.open(shots[len(shots) // 8]).convert("L").resize(small)
    acc = Image.new("L", small)
    for s in pick:
        d = ImageChops.difference(base, Image.open(s).convert("L").resize(small)).point(lambda v: 255 if v > 18 else 0)
        acc = ImageChops.lighter(acc, d)
    box = acc.getbbox()
    share = sum(1 for v in acc.getdata() if v) / (small[0] * small[1])
    if not box:
        return None, 0.0
    return tuple(v * 10 for v in box), share


def loop(raw, dst, crop=""):
    """6 s that loop: 1.5-7.5 s of the recording, its last second faded into 0.5-1.5 s."""
    c = f",crop={crop}" if crop else ""
    graph = (f"[0]trim=1.5:7.5,setpts=PTS-STARTPTS{c}[a];[0]trim=0.5:1.5,setpts=PTS-STARTPTS{c}[b];"
             "[a][b]xfade=duration=1:offset=5,format=yuv420p[v]")
    log = str(dst.with_suffix(""))
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
       "-b:v", BITRATE, "-pass", "1", "-passlogfile", log, "-f", "mp4", "/dev/null" if sys.platform != "win32" else "NUL")
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
       "-b:v", BITRATE, "-maxrate", "2500k", "-bufsize", "3000k", "-pass", "2", "-passlogfile", log,
       "-movflags", "+faststart", str(dst.with_suffix(".mp4")))
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libvpx-vp9", "-b:v", BITRATE,
       "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", str(dst.with_suffix(".webm")))
    ff("-i", str(dst.with_suffix(".mp4")), "-frames:v", "1", "-c:v", "libwebp", "-quality", "82",
       str(dst.with_suffix(".poster.webp")))
    for f in dst.parent.glob(dst.name + "*.log*"):
        f.unlink()


def main(raw, out, ids):
    raw, out = pathlib.Path(raw), pathlib.Path(out)
    (out / "cards").mkdir(parents=True, exist_ok=True)
    (out / "previews").mkdir(parents=True, exist_ok=True)
    for tid in ids:
        for mode in ("light", "dark"):
            key = f"{tid}-{mode}"
            card(raw / f"{key}.png", out / "cards" / f"{key}.webp")
            Image.open(raw / f"{key}.png").convert("RGB").save(out / "previews" / f"{key}.webp", "WEBP", quality=85, method=6)
            Image.open(raw / f"{key}@2x.png").convert("RGB").save(out / "previews" / f"{key}.2x.webp", "WEBP", quality=80, method=6)
            frames = raw / f"{key}-frames"
            video = frames / "raw.mp4"
            ff("-f", "concat", "-safe", "0", "-i", str(frames / "list.txt"), "-fps_mode", "cfr", "-r", "30",
               "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(video))
            loop(video, out / "previews" / key)
            box, share = moving_box(frames)
            # A close-up when the motion is a small part of the page, so it can be seen on the site.
            if box and share < 0.15:
                cx = min(max((box[0] + box[2]) // 2 - CW // 2, 0), W - CW)
                cy = min(max((box[1] + box[3]) // 2 - CH // 2, 0), H - CH)
                loop(video, out / "previews" / f"{key}-closeup", f"{CW}:{CH}:{cx}:{cy}")
            print(f"{key}: motion over {share:.0%} of the page{', close-up made' if box and share < 0.15 else ''}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
