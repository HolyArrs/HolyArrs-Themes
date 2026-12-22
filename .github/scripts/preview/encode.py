"""Turns what capture.spec.ts saved into the preview files.

    python encode.py RAW OUT id [id ...]

For each id and mode it writes to OUT:
    cards/<id>-<mode>.webp              720x450, 32 KB or less (the README and list cards)
    previews/<id>-<mode>.webp, .2x.webp the full photo, 1440x900 and 2880x1800
    previews/<id>-<mode>.mp4, .webm     a 6 s seamless loop, no sound
    previews/<id>-<mode>.poster.webp    its first frame
    previews/<id>-<mode>-closeup.*      a 720x450 loop of the quarter that moves the most,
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
BITRATE = "2400k"
# The recorded frames are JPEGs, which use the full range of brightness. Video normally uses a narrower one, and many
# players take that for granted: they burn out the whites and turn dark areas black. So the recording is converted
# once, and every file says which range and colours it has.
TO_VIDEO = "scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,format=yuv420p"
COLOURS = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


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


def moving_quarter(frames):
    """The quarter of the page that moves the most, as the corner of its crop, and how much of the whole page moves."""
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
    def moving(img):
        return sum(img.histogram()[1:])
    if not moving(acc):
        return None, 0.0
    corners = [(x, y) for y in (0, H - CH) for x in (0, W - CW)]
    best = max(corners, key=lambda c: moving(acc.crop((c[0] // 10, c[1] // 10, (c[0] + CW) // 10, (c[1] + CH) // 10))))
    return best, moving(acc) / (small[0] * small[1])


def loop(raw, dst, crop=""):
    """6 s that loop: 1.5-7.5 s of the recording, its last second faded into 0.5-1.5 s."""
    c = f",crop={crop}" if crop else ""
    graph = (f"[0]trim=1.5:7.5,setpts=PTS-STARTPTS{c}[a];[0]trim=0.5:1.5,setpts=PTS-STARTPTS{c}[b];"
             "[a][b]xfade=duration=1:offset=5,format=yuv420p[v]")
    log = str(dst.with_suffix(""))
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
       "-b:v", BITRATE, "-pass", "1", "-passlogfile", log, "-f", "mp4", "/dev/null" if sys.platform != "win32" else "NUL")
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
       *COLOURS, "-b:v", BITRATE, "-maxrate", "3600k", "-bufsize", "4800k", "-pass", "2", "-passlogfile", log,
       "-movflags", "+faststart", str(dst.with_suffix(".mp4")))
    ff("-i", str(raw), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libvpx-vp9", *COLOURS, "-b:v", BITRATE,
       "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", str(dst.with_suffix(".webm")))
    # A WebP picture is read as BT.601, like a JPEG, and the video is BT.709.
    ff("-i", str(dst.with_suffix(".mp4")), "-frames:v", "1", "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt601",
       "-c:v", "libwebp", "-quality", "82", str(dst.with_suffix(".poster.webp")))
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
               "-vf", TO_VIDEO, "-c:v", "libx264", "-crf", "8", *COLOURS, str(video))
            loop(video, out / "previews" / key)
            corner, share = moving_quarter(frames)
            # A close-up when the motion is a small part of the page, so it can be seen on the site.
            if corner and share < 0.15:
                loop(video, out / "previews" / f"{key}-closeup", f"{CW}:{CH}:{corner[0]}:{corner[1]}")
            print(f"{key}: motion over {share:.1%} of the page{', close-up made' if corner and share < 0.15 else ''}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
