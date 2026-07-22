#!/usr/bin/env python3
"""Mouse-follow for DOOM_FACE_MODE=follow. Polls the cursor, writes a gaze zone
to gen/state/mouse_dir:

    LL  far left (STFTL)
    L   glance left (STFST_2)
    C   on face, straight (STFST_1)
    R   glance right (STFST_0)
    RR  far right (STFTR)

C fires only inside the face's on-screen box (X and Y). Elsewhere, offset from
face centre picks a side, and distance past TURN picks glance vs full turn.

CGEventGetLocation does not require accessibility permission thankfully.
"""
import ctypes
import ctypes.util
import os
import signal
import sys
import time

GEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen")
STATE = os.path.join(GEN, "state", "mouse_dir")
PIDFILE = os.path.join(GEN, "state", "mouse_dir.pid")

W_COMPOSITE = 320
FACE_L, FACE_R = 148, 172    # face box x in composite px (centre = 160)
FACE_T, FACE_B = 2, 31       # face box y in composite px
TURN = 0.25         # |offset| (fraction of display width) past which he fully turns
HYST = 0.02         # hysteresis margin on the turn edge
SIGN_HOLD = 0.02    # keep the current side when dead-centre but off the face box
EDGE_HOLD = 2       # composite px the face box grows by while already straight
POLL = 0.05         # 20 Hz cursor poll
GEOM_EVERY = 40     # re-read display bounds every ~2 s (handles display changes)
ZONES = {-2: "LL", -1: "L", 0: "C", 1: "R", 2: "RR"}


class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class CGRect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double),
                ("w", ctypes.c_double), ("h", ctypes.c_double)]


def load_cg():
    cg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics"))
    cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
    cg.CGMainDisplayID.restype = ctypes.c_uint32
    cg.CGDisplayBounds.restype = CGRect
    cg.CGDisplayBounds.argtypes = [ctypes.c_uint32]
    cg.CGEventCreate.restype = ctypes.c_void_p
    cg.CGEventCreate.argtypes = [ctypes.c_void_p]
    cg.CGEventGetLocation.restype = CGPoint
    cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    return cg, cf


def single_instance():
    try:
        with open(PIDFILE) as f:
            old = int(f.read().strip())
        if old != os.getpid():
            os.kill(old, 15)
    except Exception:
        pass
    os.makedirs(os.path.dirname(PIDFILE), exist_ok=True)
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))


def write_dir(d):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        f.write(d)
    os.replace(tmp, STATE)


def zone(cx, cy, bx, by, bw, bh, position, cur):
    """Gaze zone (-2..2) from the cursor position, in display points.

    Inside the face box -> 0. Otherwise the sign of the horizontal offset from
    face centre picks the side, its size picks glance (+-1) vs full turn (+-2).
    """
    s = bw / W_COMPOSITE
    bar_top = by if position == "top" else by + bh - 32.0 * s
    m = EDGE_HOLD * s if cur == 0 else 0.0
    if (bx + FACE_L * s - m) <= cx <= (bx + FACE_R * s + m) and \
       (bar_top + FACE_T * s - m) <= cy <= (bar_top + FACE_B * s + m):
        return 0
    o = (cx - (bx + 160 * s)) / bw
    a = abs(o)
    if a < SIGN_HOLD and cur:
        side = 1 if cur > 0 else -1
    else:
        side = 1 if o >= 0 else -1
    edge = TURN - HYST if abs(cur) == 2 else TURN + HYST
    return side * (2 if a >= edge else 1)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    position = sys.argv[1] if len(sys.argv) > 1 else "bottom"
    single_instance()
    try:
        cg, cf = load_cg()
    except Exception:
        return

    cur = 0
    write_dir(ZONES[cur])
    bx = by = bw = bh = 0.0
    tick = 0
    while True:
        if os.getppid() == 1:
            break
        if tick % GEOM_EVERY == 0:
            b = cg.CGDisplayBounds(cg.CGMainDisplayID())
            bx, by, bw, bh = b.x, b.y, (b.w or 1.0), b.h
        ev = cg.CGEventCreate(None)
        loc = cg.CGEventGetLocation(ev)
        cf.CFRelease(ev)

        z = zone(loc.x, loc.y, bx, by, bw, bh, position, cur)
        if z != cur:
            cur = z
            write_dir(ZONES[cur])
        tick += 1
        time.sleep(POLL)


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            with open(PIDFILE) as f:
                if int(f.read().strip()) == os.getpid():
                    os.remove(PIDFILE)
        except Exception:
            pass
    sys.exit(0)
