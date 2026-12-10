#!/usr/bin/env python3
"""
Cynthia's Poké Ball throw animation (6 frames, 64x384) generated from her 64x64 base sprite.

Usage: python3 tools/cynthia_anim/make_throw.py [base_sprite.png]
  (default: graphics/trainers/front_pics/champion_cynthia.png)

1. Prepares the base: rescales to exactly 64x64 with NEAREST if needed and snaps every pixel to a
   strict 16-colour palette (background green at index 0, Poké Ball red at index 14).
2. Builds the 6 frames from the base's own pixels (body, face and palette are copied, never redrawn):
     0 base pose
     1 anticipation: right forearm (image right) raised holding a Poké Ball, torso leans back 1 px
     2 wind-up: arm further back, blonde hair tips and coat hem lifted 1-2 px
     3 release: arm forward and up, no ball (the game's own Poké Ball appears on this frame)
     4 follow-through: arm comes down, the long hair on the left swings outwards late
     5 recovery: back to the base pose, hair settling
3. Writes graphics/trainers/front_pics/cynthia.png (indexed, 16 colours) and cynthia_preview.gif (x6).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "graphics/trainers/front_pics/champion_cynthia.png"
OUT = ROOT / "graphics/trainers/front_pics/cynthia.png"
GIF = ROOT / "cynthia_preview.gif"

SIZE = 64
BG_GREEN = (32, 176, 72)
BALL_RED = (232, 56, 48)
RED, WHITE, BLACK = 14, 1, 13          # palette slots used by the Poké Ball
HAIR = {2, 5, 7}                      # blonde shades
COAT = {11, 12, 13}                   # coat greys/black
DURATIONS = [4, 6, 6, 5, 6, 6]        # ticks, same as the ANIMCMD_FRAMEs in src/data/graphics/trainers.h


# ---------- 1. base sprite: 64x64, strict 16-colour palette, green at index 0 ----------
def prepare_base(path):
    img = Image.open(path).convert("RGBA")
    if img.size != (SIZE, SIZE):
        img = img.resize((SIZE, SIZE), Image.NEAREST)
    rgba = np.array(img)
    rgb = rgba[:, :, :3].astype(int)
    opaque = rgba[:, :, 3] > 127
    bg = tuple(rgb[0, 0])
    # colours present, most used first; background (corner colour) is forced to slot 0
    cols, counts = np.unique(rgb[opaque].reshape(-1, 3), axis=0, return_counts=True)
    cols = [tuple(c) for c, _ in sorted(zip(cols, counts), key=lambda t: -t[1])]
    cols = [c for c in cols if sum(abs(a - b) for a, b in zip(c, bg)) > 24]
    if len(cols) > 13:
        raise SystemExit(f"{len(cols)} colours: a GBA sprite needs at most 13 + background + red")
    if path.suffix == ".png" and Image.open(path).mode == "P" and len(cols) <= 13:
        # keep the existing order of an already clean indexed sprite (the game's palette)
        p = Image.open(path)
        pal = [tuple(p.getpalette()[i * 3:i * 3 + 3]) for i in range(16)]
    else:
        pal = [BG_GREEN] + cols
    pal = (pal + [(0, 0, 0)] * 16)[:16]
    pal[0] = BG_GREEN
    pal[RED] = BALL_RED
    pal_arr = np.array(pal[:RED])
    d = np.abs(rgb[:, :, None, :] - pal_arr[None, None]).sum(3)
    d[:, :, 0] = np.abs(rgb - np.array(bg)).sum(2)          # anything like the background -> 0
    idx = d.argmin(2).astype(np.uint8)
    idx[~opaque] = 0
    return idx, pal


# ---------- helpers ----------
def forearm_mask(a):
    """Sleeve + hand on the image right: everything right of the gap next to the coat, below the elbow."""
    sub = a.copy()
    sub[:31] = 0
    for r in range(31, SIZE):
        gaps = np.nonzero(sub[r, 38:50] == 0)[0]
        if len(gaps):
            sub[r, :38 + gaps[0]] = 0
        else:
            sub[r] = 0
    m = np.zeros_like(a, bool)
    stack = [(40, 44)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < SIZE and 0 <= x < SIZE and not m[y, x] and sub[y, x]:
            m[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return m


def move(a, mask, dx, dy, on_top=True, stretch=False):
    out = a.copy()
    if not stretch:          # stretch: leave the old pixels behind so the sleeve stays joined
        out[mask] = 0
    ys, xs = np.nonzero(mask)
    ny, nx = ys + dy, xs + dx
    ok = (ny >= 0) & (ny < SIZE) & (nx >= 0) & (nx < SIZE)
    if on_top:
        out[ny[ok], nx[ok]] = a[ys[ok], xs[ok]]
    else:
        free = out[ny[ok], nx[ok]] == 0
        out[ny[ok][free], nx[ok][free]] = a[ys[ok][free], xs[ok][free]]
    return out


def lean(a, top, pivot=44):
    """Tilt the torso: row r shifts top*(pivot-r)/pivot px, feet stay planted."""
    out = np.zeros_like(a)
    for r in range(SIZE):
        s = int(round(top * max(0, pivot - r) / pivot))
        if s > 0:
            out[r, s:] = a[r, :SIZE - s]
        elif s < 0:
            out[r, :SIZE + s] = a[r, -s:]
        else:
            out[r] = a[r]
    return out


def ball(a, x, y):
    out = a.copy()
    shape = [" KKK ", "KRRRK", "KKWKK", "KWWWK", " KKK "]
    for j, line in enumerate(shape):
        for i, c in enumerate(line):
            if c != " ":
                out[y + j, x + i] = {"K": BLACK, "R": RED, "W": WHITE}[c]
    return out


def left_hair_rows(a):
    """For each row, the strand of long hair hanging on the left: (row, x0, x1)."""
    runs = []
    for r in range(SIZE):
        nz = np.nonzero(a[r])[0]
        if not len(nz):
            continue
        x0 = x = nz[0]
        while x < SIZE and (a[r, x] == 0 or a[r, x] in HAIR):
            x += 1
        if x > x0 and any(v in HAIR for v in a[r, x0:x]):
            runs.append((r, x0, x))
    return runs


def hair_swing(a, amp, start=31):
    """Long hair on the left swings outwards: amp px at the tips, less higher up."""
    out = a.copy()
    for r, x0, x1 in left_hair_rows(a):
        if r < start:
            continue
        dx = 0 if amp == 0 else max(1, round(amp * (r - start) / (46 - start))) if r >= start + 4 else 0
        if not dx:
            continue
        seg = a[r, x0:x1]
        new = np.concatenate([seg, np.repeat(seg[-1:], dx)])   # stretch so the strand stays attached
        lo = max(0, x0 - dx)
        out[r, lo:x1] = new[-(x1 - lo):]
    return out


def lift_hair_tips(a, px):
    """Hair tips (bottom rows of the left strand) lifted px rows."""
    out = a.copy()
    tips = [(r, x0, x1) for r, x0, x1 in left_hair_rows(a) if r >= 40]
    for r, x0, x1 in tips:
        for x in range(x0, x1):
            if a[r, x] in HAIR and r - px >= 0:
                out[r, x] = 0
    for r, x0, x1 in tips:
        for x in range(x0, x1):
            if a[r, x] in HAIR and r - px >= 0 and out[r - px, x] in (0, *HAIR):
                out[r - px, x] = a[r, x]
    return out


def lift_coat_hem(a, px=1, rows=range(46, 56), xs=range(12, 46)):
    """Coat hem lifted px: coat rows move up, the hem line loses px rows (legs show under it)."""
    out = a.copy()
    for _ in range(px):
        src = out.copy()
        for r in rows:
            for x in xs:
                below = src[r + 1, x]
                if src[r, x] in COAT or below in COAT:
                    out[r, x] = below if (below in COAT or r + 1 >= rows.stop) else 0
    return out


# ---------- 2. frames ----------
def build(base):
    arm = forearm_mask(base)
    f0 = base
    f1 = lean(ball(move(base, arm, 0, -2), 43, 35), +1)                    # anticipation
    f2 = lean(ball(move(lift_coat_hem(lift_hair_tips(base, 2)), arm, 2, -4), 45, 33), +1)  # wind-up
    f3 = lean(move(hair_swing(base, 1), arm, -1, -6), -1)                    # release, no ball
    f4 = lean(move(hair_swing(base, 2), arm, 0, 1, stretch=True), -1)        # follow-through
    f5 = hair_swing(base, 1)                                                 # recovery
    return [f0, f1, f2, f3, f4, f5]


def main():
    base, pal = prepare_base(SRC)
    frames = build(base)
    flat = [v for c in pal for v in c] + [0] * (768 - 48)
    sheet = Image.fromarray(np.vstack(frames), "P")
    sheet.putpalette(flat)
    sheet.save(OUT)
    assert sheet.size == (64, 384) and max(np.array(sheet).ravel()) < 16
    gif = []
    for f in frames:
        x = Image.fromarray(f, "P")
        x.putpalette(flat)
        gif.append(x.convert("RGB").resize((SIZE * 6, SIZE * 6), Image.NEAREST))
    gif[0].save(GIF, save_all=True, append_images=gif[1:], loop=0,
                duration=[int(t * 1000 / 60) * 4 for t in DURATIONS])   # GIF shown 4x slower to see each frame
    print(f"{OUT.relative_to(ROOT)}: {sheet.size}, {len(set(np.array(sheet).ravel()))} colours used")
    print(f"{GIF.relative_to(ROOT)}: x6")


if __name__ == "__main__":
    main()
