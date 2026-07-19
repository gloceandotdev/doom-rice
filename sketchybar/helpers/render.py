#!/usr/bin/env python3
"""DOOM status bar renderer for sketchybar.

Usage:
  render.py build                    pre-generate bg, faces, keys, spaces, geometry.env
  render.py vol <0-100>              big red number
  render.py bat <0-100>              big red number + %
  render.py time <HH:MM>             big red clock with colon glyph
  render.py stats <cpu> <ram> <ssd> <net>   small yellow values
  render.py preview                  sample frame for visual verification

"""
import os
import sys
import struct
import subprocess
import re
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # sketchybar/
ASSETS = os.path.join(ROOT, "assets")
GEN = os.path.join(ROOT, "gen")
CONF = os.path.join(ROOT, "doom.conf")

W, H = 320, 32

VOL_RX = 44          # right edge of volume digits
BAT_RX = 90          # digits end here. % drawn AT this x
TIME_SLOTS = [179, 193, 210, 224]   # digit slots
TIME_COLON_X = 207                  # colon's own 3px slot
Y_BIG = 3            # top of all large digits
SPACE_X = [111, 123, 135]
SPACE_Y = [4, 14]
KEYS_X = 242
KEYS_Y = [4, 14, 24]
STATS_RX = 315       # right edge of small stat values
STATS_Y = [5, 11, 17, 23]   # CPU RAM SSD NET rows
FACE_X, FACE_Y = 143, 0


# conf
def read_conf():
    conf = {}
    if os.path.exists(CONF):
        for line in open(CONF):
            line = line.split("#", 1)[0].strip()
            m = re.match(r"^([A-Z_]+)=(.*)$", line)
            if m:
                conf[m.group(1)] = m.group(2).strip().strip('"')
    return conf


def detect_main_display():
    """Return (width_pt, retina_factor) of the main display."""
    try:
        import ctypes, ctypes.util
        cg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics"))

        class CGRect(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double),
                        ("w", ctypes.c_double), ("h", ctypes.c_double)]

        cg.CGMainDisplayID.restype = ctypes.c_uint32
        cg.CGDisplayBounds.restype = CGRect
        cg.CGDisplayCopyDisplayMode.restype = ctypes.c_void_p
        cg.CGDisplayModeGetPixelWidth.restype = ctypes.c_size_t
        cg.CGDisplayModeGetPixelWidth.argtypes = [ctypes.c_void_p]
        did = cg.CGMainDisplayID()
        width_pt = int(cg.CGDisplayBounds(did).w)
        mode = cg.CGDisplayCopyDisplayMode(did)
        retina = max(1, round(cg.CGDisplayModeGetPixelWidth(mode) / width_pt))
        return width_pt, retina
    except Exception:
        pass
    out = subprocess.run(["system_profiler", "SPDisplaysDataType"],
                         capture_output=True, text=True, timeout=30).stdout
    # each display is an indented "Name:" header; split into per-display blocks
    blocks = re.split(r"\n(?=        \S[^\n]*:\s*\n)", out)
    for block in blocks:
        if "Main Display: Yes" not in block:
            continue
        ui = re.search(r"UI Looks like:\s*(\d+) x (\d+)", block)
        res = re.search(r"Resolution:\s*(\d+) x (\d+)", block)
        retina = 2 if ("Retina" in block or ui) else 1
        if ui:
            return int(ui.group(1)), retina
        if res:
            return int(res.group(1)) // retina, retina
    return 1512, 2  # fallback: 14" MacBook Pro default scaling


def geometry():
    """Device-pixel target size, from gen/geometry.env (written by build)."""
    env = {}
    with open(os.path.join(GEN, "geometry.env")) as f:
        for line in f:
            k, _, v = line.strip().partition("=")
            env[k] = v
    return int(env["DEV_W"]), int(env["DEV_H"])


# fonts
def load_font(dirname, pattern):
    font = {}
    for ch in "0123456789":
        font[ch] = Image.open(os.path.join(ASSETS, dirname, pattern % ch)).convert("RGBA")
    return font


def large_font():
    f = load_font("large_numbers", "sttnum%s.png")
    f["%"] = Image.open(os.path.join(ASSETS, "large_numbers", "sttprcnt.png")).convert("RGBA")
    f[":"] = Image.open(os.path.join(ASSETS, "large_numbers", "sttcolon.png")).convert("RGBA")
    return f


def small_font():
    return load_font("small_numbers", "stysnum%s.png")


def draw_num_right(cv, text, rx, y, font, pitch):
    x = rx
    for ch in reversed(text):
        p = font[ch]
        w = p.width if ch == ":" else pitch
        x -= w
        cv.paste(p, (x, y), p)
    return x


def draw_clock(cv, text, y, font):
    digits = [ch for ch in text if ch != ":"]
    for ch, x in zip(digits, TIME_SLOTS[4 - len(digits):]):
        cv.paste(font[ch], (x, y), font[ch])
    if ":" in text:
        cv.paste(font[":"], (TIME_COLON_X, y), font[":"])


# ---------------------------------------------------------------- output
def canvas():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def upscale(img):
    dev_w, dev_h = geometry()
    return img.resize((dev_w, dev_h), Image.NEAREST)


def save_atomic(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    img.save(tmp, "PNG")
    os.replace(tmp, path)


def prune_cache():
    cache = os.path.join(GEN, "cache")
    try:
        entries = [(e.stat().st_mtime, e.path) for e in os.scandir(cache)]
    except OSError:
        return
    if len(entries) > 2000:
        for _, path in sorted(entries)[:500]:
            try:
                os.remove(path)
            except OSError:
                pass


def emit(cv, path):
    save_atomic(upscale(cv), path)
    prune_cache()
    print(path)


def cached(name):
    path = os.path.join(GEN, "cache", name)
    if os.path.exists(path):
        print(path)
        return path
    return None


# ---------------------------------------------------------------- grAb
def grab_offsets(path):
    with open(path, "rb") as fh:
        data = fh.read()
    i = data.find(b"grAb")
    if i == -1:
        return (0, 0)
    return struct.unpack(">ii", data[i + 4:i + 12])


# ---------------------------------------------------------------- widgets
def render_vol(val):
    name = "vol_%d.png" % val
    if cached(name):
        return
    cv = canvas()
    draw_num_right(cv, str(val), VOL_RX, Y_BIG, large_font(), 14)
    emit(cv, os.path.join(GEN, "cache", name))


def render_bat(val):
    name = "bat_%d.png" % val
    if cached(name):
        return
    cv = canvas()
    f = large_font()
    cv.paste(f["%"], (BAT_RX, Y_BIG), f["%"])
    draw_num_right(cv, str(val), BAT_RX, Y_BIG, f, 14)
    emit(cv, os.path.join(GEN, "cache", name))


def render_time(hhmm):
    name = "time_%s.png" % hhmm.replace(":", "")
    if cached(name):
        return
    cv = canvas()
    draw_clock(cv, hhmm, Y_BIG, large_font())
    emit(cv, os.path.join(GEN, "cache", name))


def render_stats(cpu, ram, ssd, net):
    cv = canvas()
    f = small_font()
    for val, y in zip((cpu, ram, ssd, net), STATS_Y):
        val = max(0, min(val, 99999))
        draw_num_right(cv, str(val), STATS_RX, y, f, 4)
    # double-buffer: same-path updates can be deduped by sketchybar
    state = os.path.join(GEN, "state", "stats_buf")
    try:
        last = open(state).read().strip()
    except OSError:
        last = "b"
    cur = "a" if last == "b" else "b"
    os.makedirs(os.path.dirname(state), exist_ok=True)
    with open(state, "w") as fh:
        fh.write(cur)
    emit(cv, os.path.join(GEN, "cache", "stats_%s.png" % cur))


# ---------------------------------------------------------------- build
def build_faces():
    faces = [f for f in os.listdir(os.path.join(ASSETS, "faces")) if f.endswith(".png")]
    for f in faces:
        src = os.path.join(ASSETS, "faces", f)
        im = Image.open(src).convert("RGBA")
        gx, gy = grab_offsets(src)
        cv = canvas()
        cv.paste(im, (FACE_X - gx, FACE_Y - gy), im)
        save_atomic(upscale(cv), os.path.join(GEN, "faces", f.replace(".png", "").upper() + ".png"))


def build_keys():
    keys = [Image.open(os.path.join(ASSETS, "keycards", "stkeys%d.png" % i)).convert("RGBA")
            for i in range(3)]
    for b in (0, 1):
        for y in (0, 1):
            for r in (0, 1):
                cv = canvas()
                for bit, idx in ((b, 0), (y, 1), (r, 2)):
                    if bit:
                        cv.paste(keys[idx], (KEYS_X, KEYS_Y[idx]), keys[idx])
                save_atomic(upscale(cv), os.path.join(GEN, "keys", "keys_%d%d%d.png" % (b, y, r)))


def clean_cell_patch(bg, col, row):
    """Opaque crop of one grid cell with its baked maroon digit inpainted away
    (texture cloned vertically within each column, so the streaks survive)."""
    x0, y0 = SPACE_X[col] - 3, SPACE_Y[row] - 2
    x1, y1 = SPACE_X[col] + 7, SPACE_Y[row] + 8
    patch = bg.crop((x0, y0, x1, y1)).convert("RGB")
    px = patch.load()

    def maroon(p):
        return p[0] > p[1] + 12 and p[0] > p[2] + 12

    for x in range(patch.width):
        for y in range(patch.height):
            if maroon(px[x, y]):
                for d in range(1, patch.height):
                    for yy in (y - d, y + d):
                        if 0 <= yy < patch.height and not maroon(px[x, yy]):
                            px[x, y] = px[x, yy]
                            break
                    else:
                        continue
                    break
    return patch.convert("RGBA"), (x0, y0)


def build_spaces():
    f = small_font()
    bg = Image.open(os.path.join(ASSETS, "backgrounds", "bar_bg.png")).convert("RGBA")
    save_atomic(upscale(canvas()), os.path.join(GEN, "space", "space_0.png"))  # none active
    for n in range(1, 7):
        col, row = (n - 1) % 3, (n - 1) // 3
        cv = canvas()
        patch, pos = clean_cell_patch(bg, col, row)
        cv.paste(patch, pos)
        d = f[str(n)]
        cv.paste(d, (SPACE_X[col], SPACE_Y[row]), d)
        save_atomic(upscale(cv), os.path.join(GEN, "space", "space_%d.png" % n))


def target_geometry():
    conf = read_conf()
    if "DOOM_WIDTH_PT" in conf:
        return int(conf["DOOM_WIDTH_PT"]), int(conf.get("DOOM_RETINA", 2))
    return detect_main_display()


def ensure():
    """Build if assets are missing, the target display geometry changed, or
    bar_bg.png was edited since the last build. Prints 'rebuilt' only when it
    actually rebuilt (see plugins/display.sh)."""
    width_pt, retina = target_geometry()
    try:
        dev_w, _ = geometry()
        fresh = (os.path.getmtime(os.path.join(GEN, "bg.png"))
                 >= os.path.getmtime(os.path.join(ASSETS, "backgrounds", "bar_bg.png")))
    except OSError:
        dev_w, fresh = -1, False
    if dev_w != width_pt * retina or not fresh:
        build()
        print("rebuilt")


def build():
    width_pt, retina = target_geometry()
    bar_h_pt = round(H * width_pt / W)
    dev_w, dev_h = width_pt * retina, bar_h_pt * retina

    os.makedirs(GEN, exist_ok=True)
    # cached renders bake geometry in — a rebuild invalidates them all
    import shutil
    shutil.rmtree(os.path.join(GEN, "cache"), ignore_errors=True)
    with open(os.path.join(GEN, "geometry.env"), "w") as fh:
        fh.write("BAR_H_PT=%d\nDEV_W=%d\nDEV_H=%d\nIMG_SCALE=%s\n"
                 % (bar_h_pt, dev_w, dev_h, {1: "1.0", 2: "0.5", 3: "0.334"}[retina]))

    bg = Image.open(os.path.join(ASSETS, "backgrounds", "bar_bg.png")).convert("RGBA")
    save_atomic(bg.resize((dev_w, dev_h), Image.NEAREST), os.path.join(GEN, "bg.png"))

    build_faces()
    build_keys()
    build_spaces()
    os.makedirs(os.path.join(GEN, "cache"), exist_ok=True)
    os.makedirs(os.path.join(GEN, "state"), exist_ok=True)
    print("built: %dpt wide bar, %dpt tall, canvas %dx%d dev px (scale %.3fx)"
          % (width_pt, bar_h_pt, dev_w, dev_h, width_pt / W))


def preview():
    """Everything composited at native res + 6x zoom, for offline verification."""
    bg = Image.open(os.path.join(ASSETS, "backgrounds", "bar_bg.png")).convert("RGBA")
    f = large_font()
    sf = small_font()
    draw_num_right(bg, "40", VOL_RX, Y_BIG, f, 14)
    bg.paste(f["%"], (BAT_RX, Y_BIG), f["%"])
    draw_num_right(bg, "87", BAT_RX, Y_BIG, f, 14)
    draw_clock(bg, "21:38", Y_BIG, f)
    d = sf["3"]
    bg.paste(d, (SPACE_X[2], SPACE_Y[0]), d)
    keys = [Image.open(os.path.join(ASSETS, "keycards", "stkeys%d.png" % i)).convert("RGBA")
            for i in range(3)]
    bg.paste(keys[0], (KEYS_X, KEYS_Y[0]), keys[0])
    bg.paste(keys[2], (KEYS_X, KEYS_Y[2]), keys[2])
    for val, y in zip((37, 62, 81, 1284), STATS_Y):
        draw_num_right(bg, str(val), STATS_RX, y, sf, 4)
    face_src = os.path.join(ASSETS, "faces", "stfst01.png")
    im = Image.open(face_src).convert("RGBA")
    gx, gy = grab_offsets(face_src)
    bg.paste(im, (FACE_X - gx, FACE_Y - gy), im)
    out = os.path.join(GEN, "preview.png")
    os.makedirs(GEN, exist_ok=True)
    bg.resize((W * 6, H * 6), Image.NEAREST).save(out)
    print(out)


def main():
    cmd = sys.argv[1]
    if cmd == "build":
        build()
    elif cmd == "ensure":
        ensure()
    elif cmd == "vol":
        render_vol(int(sys.argv[2]))
    elif cmd == "bat":
        render_bat(int(sys.argv[2]))
    elif cmd == "time":
        render_time(sys.argv[2])
    elif cmd == "stats":
        render_stats(*(int(a) for a in sys.argv[2:6]))
    elif cmd == "preview":
        preview()
    else:
        sys.exit("unknown command: " + cmd)


if __name__ == "__main__":
    main()
