#!/usr/bin/env python3
"""
Cynthia's Poké Ball throw animation (15 frames, 64x960) generated from her 64x64 base sprite.

Usage: python3 tools/cynthia_anim/make_throw.py [base_sprite.png]
  (default: graphics/trainers/front_pics/champion_cynthia.png)

1. Prepares the base: rescales to exactly 64x64 with NEAREST if needed and snaps every pixel to a
   strict 16-colour palette (background green at index 0).
2. Builds an overhand throw from the base's own pixels (body, face and palette are copied, never
   redrawn). The whole right arm (image right, shoulder to hand) rotates around the shoulder and is
   squashed/stretched along its length, following the keyframes in KEYS: anticipation (body dips),
   wind-up (arm rises behind her head, squashed, with hang time), a fast stretched whip forwards,
   release with the arm out and up, overshoot, follow-through and settle. The body squashes and leans
   with it and the long hair swings out late. The Poké Ball is not drawn: the game animates the real
   one, from the release frame.
3. Writes graphics/trainers/front_pics/cynthia.png (indexed, 16 colours) and cynthia_preview.gif (x6,
   real speed).
"""
import math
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
RED, BLACK = 14, 13                   # palette slots: red kept for the Poké Ball colour, black outline
HAIR = {2, 5, 7}                      # blonde shades
COAT = {11, 12, 13}                   # coat greys/black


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


# ---------- 2. frames ----------
SHOULDER = (26.5, 39.0)   # (row, col) pivot of her right arm (image right): top of the sleeve


def whole_arm_mask(a):
    """Whole right arm (image right): upper arm + forearm + hand, everything right of the gap that
    separates it from the coat, from the shoulder down."""
    gap = {}
    for r in range(26, SIZE):
        nz = np.nonzero(a[r, 34:50] == 0)[0]
        gap[r] = 34 + nz[0] if len(nz) else None
    m = np.zeros_like(a, bool)
    for r in range(26, 44):
        g = gap[r] if gap[r] is not None and r >= 31 else 37   # rows 26-30: the sleeve below the shoulder
        m[r, g:] = a[r, g:] > 0
    # keep only what is connected to the hand
    keep = np.zeros_like(m)
    stack = [(40, 44)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < SIZE and 0 <= x < SIZE and m[y, x] and not keep[y, x]:
            keep[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return keep


SKIN = {3, 6, 8, 10}   # hand colours (kept as they are on the edge, no black outline over them)


def pose_arm(a, arm, angle, stretch, ss=4):
    """Rotate the arm `angle` degrees around the shoulder (0 = as drawn, + = outwards/up to the right)
    and scale it `stretch` along its length (squash & stretch).
    Each output pixel takes ss x ss samples of the original arm and keeps the majority colour
    (RotSprite-style), so the arm keeps clean shapes and only its own colours; then single-pixel
    holes are filled, stray pixels removed and the sleeve keeps its black outline."""
    out = a.copy()
    out[arm] = 0
    ys, xs = np.nonzero(arm)
    pr, pc = SHOULDER
    ax = np.array([xs.mean() - pc, ys.mean() - pr])
    ax /= np.linalg.norm(ax)
    perp = np.array([-ax[1], ax[0]])
    t = math.radians(angle)
    c, s = math.cos(t), math.sin(t)
    offs = [(k + 0.5) / ss for k in range(ss)]
    posed = np.zeros_like(a)
    for y in range(SIZE):
        for x in range(SIZE):
            votes = {}
            for oy in offs:
                for ox in offs:
                    dx, dy = x + ox - pc, y + oy - pr
                    rx = dx * c - dy * s
                    ry = dx * s + dy * c
                    u = (rx * ax[0] + ry * ax[1]) / stretch
                    w = rx * perp[0] + ry * perp[1]
                    ix = int(math.floor(pc + u * ax[0] + w * perp[0]))
                    iy = int(math.floor(pr + u * ax[1] + w * perp[1]))
                    v = a[iy, ix] if 0 <= ix < SIZE and 0 <= iy < SIZE and arm[iy, ix] else 0
                    votes[v] = votes.get(v, 0) + 1
            covered = ss * ss - votes.get(0, 0)
            if covered * 2 >= ss * ss:
                votes.pop(0, None)
                posed[y, x] = max(votes, key=votes.get)
    m = posed > 0
    # fill 1-pixel holes, drop pixels with fewer than 2 arm neighbours
    for _ in range(2):
        nb = sum(np.roll(np.roll(m, dy, 0), dx, 1) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        holes = ~m & (nb >= 3)
        for y, x in zip(*np.nonzero(holes)):
            around = [posed[y + dy, x + dx] for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if 0 <= y + dy < SIZE and 0 <= x + dx < SIZE and posed[y + dy, x + dx]]
            posed[y, x] = max(set(around), key=around.count)
        m = posed > 0
        nb = sum(np.roll(np.roll(m, dy, 0), dx, 1) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        posed[m & (nb < 2)] = 0
        m = posed > 0
    # black outline on the sleeve where it meets the background
    nb_bg = np.zeros_like(m)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb_bg |= ~np.roll(np.roll(m | (out > 0), dy, 0), dx, 1)
    edge = m & nb_bg & ~np.isin(posed, list(SKIN))
    posed[edge] = BLACK
    out[m] = posed[m]
    return out


def squash_body(a, amount, rows=(22, 40)):
    """Body squash anchored at the feet: remove `amount` redundant rows (torso, then coat)."""
    out = a
    for k in range(amount):
        lo, hi = (14, 30) if k == 0 else (34, 50)
        r = min(range(lo, hi), key=lambda r: (out[r] != out[r + 1]).sum())
        out = np.vstack([np.zeros((1, SIZE), a.dtype), np.delete(out, r, axis=0)])
    return out


# keyframes: arm angle, arm stretch, body squash px, lean px (+ back / - forward), hair swing px, ticks
# Overhand throw: the arm goes up behind her head, whips forwards and ends extended out and up.
KEYS = [
    (0,    1.00, 0,  0, 0, 3),   # base
    (25,   0.95, 1,  1, 0, 4),   # anticipation: body dips, arm starts to rise
    (80,   0.92, 1,  1, 0, 3),   # wind-up
    (135,  0.90, 1,  1, 1, 3),
    (165,  0.90, 1,  1, 1, 6),   # top of the wind-up, arm squashed, a beat of hang time
    (135,  1.12, 0,  0, 1, 2),   # whip forwards (stretched smear)
    (105,  1.15, 0, -1, 2, 2),
    (95,   1.15, 0, -2, 2, 4),   # release: arm out forwards and up, the Poké Ball leaves her hand
    (82,   1.08, 0, -2, 2, 4),   # overshoot
    (70,   1.00, 0, -1, 2, 4),   # follow-through, hair still swinging out
    (50,   1.00, 1, -1, 1, 4),
    (28,   1.00, 1,  0, 1, 4),   # arm comes down, body settles
    (10,   1.00, 0,  0, 1, 4),
    (-5,   1.00, 0,  0, 0, 4),   # small overshoot past the rest pose
    (0,    1.00, 0,  0, 0, 4),   # recovery
]
RELEASE_FRAME = 7
DURATIONS = [k[5] for k in KEYS]


def build(base):
    arm = whole_arm_mask(base)
    frames = []
    for angle, stretch, sq, lean_px, hair, _ in KEYS:
        f = hair_swing(base, hair) if hair else base
        f = pose_arm(f, arm, angle, stretch)
        f = squash_body(f, sq)
        f = lean(f, lean_px)
        frames.append(f)
    return frames


def main():
    base, pal = prepare_base(SRC)
    frames = build(base)
    flat = [v for c in pal for v in c] + [0] * (768 - 48)
    sheet = Image.fromarray(np.vstack(frames), "P")
    sheet.putpalette(flat)
    sheet.save(OUT)
    assert sheet.size == (64, 64 * len(frames)) and max(np.array(sheet).ravel()) < 16
    gif = []
    for f in frames:
        x = Image.fromarray(f, "P")
        x.putpalette(flat)
        gif.append(x.convert("RGB").resize((SIZE * 6, SIZE * 6), Image.NEAREST))
    gif[0].save(GIF, save_all=True, append_images=gif[1:], loop=0,
                duration=[max(20, int(t * 1000 / 60)) for t in DURATIONS])   # real speed
    print(f"{OUT.relative_to(ROOT)}: {sheet.size}, {len(set(np.array(sheet).ravel()))} colours used")
    print(f"{GIF.relative_to(ROOT)}: x6")


if __name__ == "__main__":
    main()
