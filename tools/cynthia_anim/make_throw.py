#!/usr/bin/env python3
"""
Cynthia's Poké Ball throw: 8 frames (64x512) built from her clean 64x64 base sprite, following
.claude/skills/pokemon-pixel-animator/SKILL.md.

Usage: python3 tools/cynthia_anim/make_throw.py [base_sprite.png]
  (default: graphics/trainers/front_pics/champion_cynthia.png)

The right arm (image right) is never moved as a block of pixels: it is removed from the base and
redrawn on every frame as an articulated limb (shoulder -> elbow -> hand). Each segment is a tapered
capsule rasterised with 4x4 supersampling, shaded from its own normal (sleeve light / mid / black) and
outlined with 1 px of black; the hand is redrawn closed (holding the Poké Ball) or open.

  F0 base | F1 anticipation: torso down 1 px, shoulder back, ball at the hip
  F2 wind-up: arm bent up behind the shoulder, torso turns, hair lifts 1 px
  F3 whip over the head with a 2 px smear arc, torso forward
  F4 release: arm extended forward and up, open hand (the game draws the real ball)
  F5 overshoot: arm drops in front, hair and coat skirt swing out
  F6 settle: arm back at the side, hair falls (sub-pixel shift of the shading) | F7 = F0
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


# ---------- 2. articulated arm ----------
SKIN = {3, 6, 8, 10}
WHITE, LIGHT_GREY, MID_GREY = 1, 4, 9
SLEEVE_LIGHT, SLEEVE, SLEEVE_DARK = 11, 12, 13
SKIN_LIGHT, SKIN_MID, SKIN_DARK = 3, 6, 8
LIGHT_DIR = np.array([-0.6, -0.8])          # light from the upper left (x, y)


def whole_arm_mask(a):
    """Original right arm (image right): sleeve, forearm and hand, right of the gap to the coat."""
    gap = {}
    for r in range(26, SIZE):
        nz = np.nonzero(a[r, 34:50] == 0)[0]
        gap[r] = 34 + nz[0] if len(nz) else None
    m = np.zeros_like(a, bool)
    for r in range(26, 44):
        g = gap[r] if gap[r] is not None and r >= 31 else 37
        m[r, g:] = a[r, g:] > 0
    keep = np.zeros_like(m)
    stack = [(40, 44)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < SIZE and 0 <= x < SIZE and m[y, x] and not keep[y, x]:
            keep[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return keep


def remove_arm(a, arm):
    """Take the arm off and close the torso: exposed coat pixels next to the hole become outline."""
    out = a.copy()
    out[arm] = 0
    body = out > 0
    nb_bg = np.zeros_like(body)
    for dy, dx in ((0, 1), (-1, 0), (1, 0)):
        nb_bg |= ~np.roll(np.roll(body, dy, 0), dx, 1)
    near = np.zeros_like(body)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= np.roll(np.roll(arm, dy, 0), dx, 1)
    fix = body & nb_bg & near & np.isin(out, list(COAT))
    out[fix] = BLACK
    return out


def seg_dist(px, py, a, b):
    """Distance from points to segment a-b, and the parameter t along it."""
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
    cx, cy = ax + t * vx, ay + t * vy
    return np.hypot(px - cx, py - cy), t, cx, cy


SS = 4
_g = (np.arange(SIZE * SS) + 0.5) / SS
GX, GY = np.meshgrid(_g, _g)                  # supersampled pixel centres


def coverage(mask_ss):
    return mask_ss.reshape(SIZE, SS, SIZE, SS).mean((1, 3))


def limb(points, radii):
    """Union of tapered capsules through the joints. Returns pixel mask and per-pixel light (-1..1)."""
    best = np.full(GX.shape, np.inf)
    light = np.zeros(GX.shape)
    for (p0, p1), (r0, r1) in zip(zip(points, points[1:]), zip(radii, radii[1:])):
        d, t, cx, cy = seg_dist(GX, GY, p0, p1)
        r = r0 + (r1 - r0) * t
        inside = d / r
        upd = inside < best
        best = np.where(upd, inside, best)
        nx, ny = (GX - cx) / (d + 1e-9), (GY - cy) / (d + 1e-9)
        light = np.where(upd, (nx * LIGHT_DIR[0] + ny * LIGHT_DIR[1]) * np.minimum(1, inside), light)
    m = coverage(best <= 1) >= 0.5
    lt = light.reshape(SIZE, SS, SIZE, SS).mean((1, 3))
    return m, lt


def disc(c, r):
    m = coverage(np.hypot(GX - c[0], GY - c[1]) <= r) >= 0.5
    return m


def outline(m):
    """Pixels of m touching something that is not m (4-neighbourhood)."""
    e = np.zeros_like(m)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        e |= ~np.roll(np.roll(m, dy, 0), dx, 1)
    return m & e


def clean(m):
    """Fill 1 px holes and drop pixels with fewer than 2 neighbours: no orphans."""
    for _ in range(2):
        nb = sum(np.roll(np.roll(m, dy, 0), dx, 1).astype(int) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        m = (m | (nb >= 3)) & ~(m & (nb < 2))
    return m


def paint(dst, mask, colour, under=False):
    if under:
        mask = mask & (dst == 0)
    dst[mask] = colour


def draw_arm(a, S, E, H, hand="closed", ball=False, behind=False, smear=None):
    """Redraw the arm: upper arm S->E, forearm E->H, hand at H. behind=True: only where the body
    does not cover it (arm behind the head/shoulder)."""
    out = a.copy()
    S, E, H = (np.array(p, float) for p in (S, E, H))
    d = (H - E) / (np.linalg.norm(H - E) + 1e-9)
    wrist = H - d * 2.6
    # smear: 2 px motion arc behind the limb (light streaks on the trailing side)
    if smear is not None:
        cen, rad, a0, a1 = smear
        ang = np.arctan2(GY - cen[1], GX - cen[0])
        lo, hi = min(a0, a1), max(a0, a1)
        band = (np.abs(np.hypot(GX - cen[0], GY - cen[1]) - rad) <= 1.0) & (ang >= lo) & (ang <= hi)
        sm = coverage(band) >= 0.5
        inner = coverage((np.abs(np.hypot(GX - cen[0], GY - cen[1]) - rad + 0.5) <= 0.5) & (ang >= lo) & (ang <= hi)) >= 0.5
        paint(out, sm & ~inner, LIGHT_GREY, under=True)
        paint(out, sm & inner, WHITE, under=True)
    sleeve, lt = limb([S, E, wrist], [3.0, 2.6, 2.1])
    sleeve = clean(sleeve)
    hand_m = clean(disc(H, 2.9) | (limb([wrist, H], [2.0, 2.6])[0]))
    if hand == "open":                                   # fingers spread along the throw direction
        perp = np.array([-d[1], d[0]])
        for k in (-1.3, 0, 1.3):
            tip = H + d * 3.2 + perp * k * 1.4
            hand_m |= limb([H + perp * k * 0.8, tip], [0.75, 0.6])[0]
        hand_m = clean(hand_m)
    hand_m &= ~sleeve
    bc = H + d * 0.8 + np.array([2.4, 0.4])     # in the palm, on the outer side
    ball_m = disc(bc, 2.8) if ball else np.zeros_like(sleeve)
    whole = sleeve | hand_m | ball_m
    limit = (out == 0) if behind else np.ones_like(whole)
    # sleeve shading from its normal, sub-pixel highlight stripe on the lit side
    sl = np.where(lt > 0.35, SLEEVE_LIGHT, SLEEVE)
    sl = np.where(lt < -0.55, SLEEVE_DARK, sl)
    # hand shading
    hx, hy = np.meshgrid(np.arange(SIZE) + 0.5, np.arange(SIZE) + 0.5)
    hl = (hx - H[0]) * LIGHT_DIR[0] + (hy - H[1]) * LIGHT_DIR[1]
    sk = np.where(hl > 0.9, SKIN_LIGHT, np.where(hl < -1.0, SKIN_DARK, SKIN_MID))
    layer = np.zeros_like(a)
    layer[sleeve] = sl[sleeve]
    if ball:                                            # ball first, the hand closes over it
        bt = np.where(hy < bc[1] - 0.2, RED, WHITE)
        bt = np.where(np.abs(hy - bc[1]) < 0.5, BLACK, bt)
        bt = np.where((hy < bc[1] - 1.5) & (hx < bc[0] - 0.5), 1, bt)   # shine
        layer[ball_m] = bt[ball_m]
        layer[outline(ball_m)] = BLACK
    layer[hand_m] = sk[hand_m]
    layer[outline(sleeve) & hand_m] = SKIN_DARK          # cuff edge on the hand side
    if ball:
        layer[outline(hand_m) & ball_m] = BLACK          # fingers separated from the ball
    # 1 px black outline around everything that moved; the shoulder blends into the torso
    edge = outline(whole)
    joint = np.hypot(hx - S[0], hy - S[1]) < 2.6
    if not behind:
        edge &= ~(joint & (a > 0))
    layer[edge] = BLACK
    # the hand's outline toward the sleeve stays as the cuff line
    put = whole & limit
    out[put] = layer[put]
    return out


# ---------- 3. follow-through helpers ----------
def coat_flutter(a, amp, top=45, bottom=56):
    """Coat skirt swings outwards: the outer columns of the hem are stretched amp px, more at the
    bottom, keeping the outline on the outside."""
    out = a.copy()
    for r in range(top, bottom):
        dx = round(amp * (r - top + 1) / (bottom - top))
        if dx <= 0:
            continue
        nz = np.nonzero(a[r])[0]
        if not len(nz):
            continue
        x0, x1 = nz[0], nz[-1]
        out[r, x0 - dx:x0] = a[r, x0 + 1]          # coat colour
        out[r, x0 - dx] = BLACK
        out[r, x1 + 1:x1 + 1 + dx] = a[r, x1 - 1]
        out[r, x1 + dx] = BLACK
    return out


def hair_subpixel(a, dy=1, rows=(20, 47)):
    """Sub-pixel fall: the shading inside the long hair moves dy px down, the outline stays put."""
    out = a.copy()
    for r in range(rows[1], rows[0], -1):
        for x in range(SIZE):
            if a[r, x] in (2, 5) and a[r - dy, x] in (2, 5, 7) and a[r, x - 1] != 0:
                out[r, x] = a[r - dy, x] if a[r - dy, x] != 7 else 5
    return out


def hair_lift(a, px=1, rows=(28, 47)):
    """The long hair tips rise px: rows of the left strand move up, the gap left below is closed."""
    out = a.copy()
    strand = {r: (x0, x1) for r, x0, x1 in left_hair_rows(a) if rows[0] <= r < rows[1]}
    for r in sorted(strand):
        x0, x1 = strand[r]
        out[r, x0:x1] = 0
    for r in sorted(strand):
        x0, x1 = strand[r]
        out[r - px, x0:x1] = np.where(a[r, x0:x1] > 0, a[r, x0:x1], out[r - px, x0:x1])
    return out


def dip(a, px):
    """Anticipation: the torso goes down px rows (one redundant row removed above the waist)."""
    out = a
    for _ in range(px):
        r = min(range(16, 30), key=lambda r: (out[r] != out[r + 1]).sum())
        out = np.vstack([np.zeros((1, SIZE), a.dtype), np.delete(out, r, axis=0)])
    return out


# ---------- 4. the 8 frames ----------
S0 = (39.5, 27.5)                    # shoulder (x, y)
TICKS = 4
RELEASE_FRAME = 4


def build(base):
    arm = whole_arm_mask(base)
    body = remove_arm(base, arm)
    f = [base]
    # F1 anticipation: torso 1 px down, shoulder back, hand with the ball at the hip
    b = dip(body, 1)
    f.append(draw_arm(b, (S0[0] + 0.5, S0[1] + 1), (44.5, 34.5), (46.5, 40.5), ball=True))
    # F2 wind-up: arm bent up behind the shoulder, torso turns back, hair up 1 px
    b = lean(hair_lift(dip(body, 1), 1), 1)
    f.append(draw_arm(b, (S0[0] + 1, S0[1] + 0.5), (47.5, 22.5), (45.5, 13.5), ball=True, behind=True))
    # F3 whip: arm over the head with a 2 px smear arc, torso forward
    b = lean(hair_lift(body, 1), -1)
    f.append(draw_arm(b, (S0[0] - 0.5, S0[1]), (45.0, 14.5), (38.5, 4.5),
                      smear=((40.0, 20.0), 15.5, -1.55, -0.7)))
    # F4 release: arm extended forward and up, open hand, no ball
    b = lean(hair_swing(body, 1), -1)
    f.append(draw_arm(b, (S0[0] - 0.5, S0[1]), (46.0, 21.5), (51.5, 15.5), hand="open"))
    # F5 overshoot: arm drops in front, hair and coat skirt swing out
    b = coat_flutter(hair_swing(body, 2), 1)
    f.append(draw_arm(b, S0, (43.0, 33.5), (39.5, 39.0)))
    # F6 settle: arm back at her side, hair falls (shading moves 1 px down)
    b = hair_subpixel(hair_swing(body, 1))
    f.append(draw_arm(b, S0, (42.5, 33.5), (45.0, 39.5)))
    f.append(base.copy())                      # F7 = F0
    return f


def main():
    base, pal = prepare_base(SRC)
    frames = build(base)
    flat = [v for c in pal for v in c] + [0] * (768 - 48)
    sheet = Image.fromarray(np.vstack(frames).astype(np.uint8), "P")
    sheet.putpalette(flat)
    sheet.save(OUT)
    assert sheet.size == (64, 64 * 8) and max(np.array(sheet).ravel()) < 16
    gif = []
    for fr in frames:
        x = Image.fromarray(fr.astype(np.uint8), "P")
        x.putpalette(flat)
        gif.append(x.convert("RGB").resize((SIZE * 6, SIZE * 6), Image.NEAREST))
    gif[0].save(GIF, save_all=True, append_images=gif[1:], loop=0,
                duration=[int(TICKS * 1000 / 60)] * len(frames))   # real speed: 4 ticks = 67 ms
    print(f"{OUT.relative_to(ROOT)}: {sheet.size}, {len(set(np.array(sheet).ravel()))} colours used")
    print(f"{GIF.relative_to(ROOT)}: x6")


if __name__ == "__main__":
    main()
