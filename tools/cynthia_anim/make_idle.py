#!/usr/bin/env python3
"""
Cynthia's fluid idle loop (32 frames, 64x2048) built from her 64x64 base sprite with
squash & stretch and overlapping action, in the spirit of Gen 5 animated sprites.

Usage: python3 tools/cynthia_anim/make_idle.py [base_sprite.png]
  (default: graphics/trainers/front_pics/champion_cynthia.png, the sprite the user provided)

Every frame is the base sprite's own pixels, moved and resampled with NEAREST (no new colours):
  * squash & stretch: the whole body, anchored at the feet, squashes up to 2 px and widens to keep
    its volume, then stretches back (the base is the fully stretched pose: her head touches the top)
  * hair: a wave travels down the long blonde strand on the left, tips moving the most
  * coat: the hem flutters a beat after the body
  * arm: the forearm on the right follows the body with a small delay
Writes graphics/trainers/front_pics/cynthia_idle.png and cynthia_idle_preview.gif (x6).
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_throw import prepare_base, forearm_mask, left_hair_rows, HAIR, COAT, SIZE  # noqa: E402

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "graphics/trainers/front_pics/champion_cynthia.png"
OUT = ROOT / "graphics/trainers/front_pics/cynthia_idle.png"
GIF = ROOT / "cynthia_idle_preview.gif"

FRAMES = 32
TICKS = 4                 # per frame: 32 x 4 = 128 ticks, a ~2.1 s loop at 60 fps
SQUASH = 2.0              # px
HAIR_AMP = 2.0            # px at the tips
COAT_AMP = 1.0
ARM_AMP = 1.0


def wave_hair(a, t):
    """Travelling wave down the left strand: each row lags the one above."""
    out = a.copy()
    for r, x0, x1 in left_hair_rows(a):
        if r < 24:
            continue
        depth = min(1.0, (r - 24) / 20)                       # 0 at the shoulder, 1 at the tips
        dx = round(HAIR_AMP * depth * math.sin(2 * math.pi * t - (r - 24) * 0.22))
        if dx == 0:
            continue
        seg = a[r, x0:x1]
        out[r, x0:x1] = 0
        if dx > 0:   # outwards (left): the strand stretches so it stays attached
            new = np.concatenate([seg, np.repeat(seg[-1:], dx)])
            lo = max(0, x0 - dx)
            out[r, lo:x1] = new[-(x1 - lo):]
        else:        # inwards: the strand slides over the coat edge
            s = -dx
            dst = out[r, x0 + s:x1 + s]
            src = seg[:len(dst)]
            keep = src != 0
            dst[keep] = src[keep]
            out[r, x0:x0 + s] = 0
    return out


def flutter_coat(a, t, rows=range(47, 56), xmax=30):
    """The left coat flap swings 1 px a beat after the body."""
    dx = round(COAT_AMP * math.sin(2 * math.pi * t - 1.2))
    if dx == 0:
        return a
    out = a.copy()
    for r in rows:
        row = a[r, :xmax].copy()
        mask = np.isin(row, list(COAT))
        if not mask.any():
            continue
        shifted = np.zeros_like(row)
        idx = np.nonzero(row)[0]
        for x in idx:
            nx = x - dx
            if 0 <= nx < xmax:
                shifted[nx] = row[x]
        # fill the inner end so the flap stays joined to the coat
        if dx < 0:
            shifted[xmax - 1 + dx:xmax] = row[xmax - 1]
        out[r, :xmax] = shifted
    return out


def move_arm(a, arm, t):
    dy = round(ARM_AMP * math.sin(2 * math.pi * t - 0.9))
    if dy == 0:
        return a
    out = a.copy()
    ys, xs = np.nonzero(arm)
    if dy > 0:            # arm drops: stretch the sleeve so it stays joined at the elbow
        out[ys + dy, xs] = a[ys, xs]
    else:
        out[arm] = 0
        out[ys + dy, xs] = a[ys, xs]
    return out


def pick_lines(a, n, axis, bands):
    """n fixed rows/columns, one per band, where the sprite is most redundant (a line equal to its
    neighbour can be removed or doubled without anyone noticing)."""
    lines = []
    for lo, hi in bands[:n]:
        def cost(i):
            x = np.take(a, i, axis=axis)
            return min((x != np.take(a, j, axis=axis)).sum() for j in (i - 1, i + 1))
        lines.append(min(range(lo, hi), key=cost))
    return lines


def squash(a, amount, rows, cols):
    """Squash by `amount` px (0 = base), anchored at the feet: the first `amount` chosen rows are
    removed (everything above drops 1 px per row) and the first `amount` chosen columns are doubled
    (the body widens to keep its volume). Only whole rows/columns move, so pixels never shuffle."""
    if amount <= 0:
        return a
    out = np.delete(a, sorted(rows[:amount]), axis=0)
    out = np.vstack([np.zeros((amount, SIZE), a.dtype), out])
    for c in sorted(cols[:amount], reverse=True):
        out = np.insert(out, c, out[:, c], axis=1)
    # keep the width: drop empty columns at the sides (the sprite has a margin on both)
    for k in range(amount):
        out = np.delete(out, 0 if k % 2 == 0 else out.shape[1] - 1, axis=1)
    return out


def build(base):
    arm = forearm_mask(base)
    rows = pick_lines(base, 2, 0, [(14, 30), (34, 50)])    # one in the torso, one in the coat
    cols = pick_lines(base, 2, 1, [(22, 30), (31, 40)])    # either side of the body's centre
    frames = []
    for i in range(FRAMES):
        t = i / FRAMES
        f = wave_hair(base, t)
        f = flutter_coat(f, t)
        f = move_arm(f, arm, t)
        amt = round(SQUASH * (1 - math.cos(2 * math.pi * t)) / 2)   # 0 -> 2 -> 0 px, smooth in/out
        frames.append(squash(f, amt, rows, cols))
    return frames


def main():
    base, pal = prepare_base(SRC)
    frames = build(base)
    flat = [v for c in pal for v in c] + [0] * (768 - 48)
    sheet = Image.fromarray(np.vstack(frames), "P")
    sheet.putpalette(flat)
    sheet.save(OUT)
    gif = []
    for f in frames:
        x = Image.fromarray(f, "P")
        x.putpalette(flat)
        gif.append(x.convert("RGB").resize((SIZE * 6, SIZE * 6), Image.NEAREST))
    gif[0].save(GIF, save_all=True, append_images=gif[1:], loop=0, duration=int(TICKS * 1000 / 60))
    print(f"{OUT.relative_to(ROOT)}: {sheet.size}; {GIF.relative_to(ROOT)}: x6, real speed")


if __name__ == "__main__":
    main()
