"""Procedural ASCII eclipse: the animated art on the left of the profile card.

Every frame is computed, not traced from an image: a void-black moon, a bright
rim, a corona of streamers that turns slowly, a "diamond ring" bead that orbits
the rim, and a sparse starfield that twinkles. Deterministic, so rebuilding the
card never changes the art.

    python3 scripts/eclipse.py        # prints frame 0
"""

from __future__ import annotations

import math
import random

COLS, ROWS = 38, 24
CELL_W, CELL_H = 9.6, 20.0  # px per character cell at 16px/20px
FRAMES = 24

CX, CY = COLS * CELL_W / 2, ROWS * CELL_H / 2
MOON_R = 86.0
RAMP = " .,:;i1tfLCG08@"


def _streamers(theta: float, t: float) -> float:
    """Angular brightness of the corona: a few long streamers plus fine texture."""
    # Integer multiples of one full turn per loop, so the last frame flows into the first.
    turn = t * 2 * math.pi / FRAMES
    long_rays = 0.55 + 0.45 * math.sin(3 * theta + turn) * math.sin(2 * theta - turn + 1.3)
    fine = 0.5 + 0.5 * math.sin(11 * theta - 2 * turn) * math.sin(7 * theta + turn + 0.4)
    return max(0.0, 0.7 * long_rays + 0.3 * fine)


def frame(t: int) -> list[str]:
    bead = 2 * math.pi * t / FRAMES - math.pi / 3  # diamond-ring position on the rim
    rng = random.Random(7)  # same star positions every frame
    stars = {(rng.randrange(COLS), rng.randrange(ROWS)): rng.random() for _ in range(34)}
    twinkle = random.Random(1000 + t)
    rows = []
    for r in range(ROWS):
        line = []
        for c in range(COLS):
            x = (c + 0.5) * CELL_W - CX
            y = (r + 0.5) * CELL_H - CY
            d = math.hypot(x, y)
            theta = math.atan2(y, x)
            # Rows are twice as tall as columns, so the rim band is sized to the
            # cell's extent along the radius; a fixed width leaves gaps at the poles.
            band = 0.55 * math.hypot(CELL_W * math.cos(theta), CELL_H * math.sin(theta))
            h = d - MOON_R
            if h < -band:
                line.append(" ")  # the moon is pure void
                continue
            if h <= band:
                v = 1.0  # the rim
            else:
                # A tight glow hugging the rim, plus long streamers with high
                # angular contrast so the corona reads as rays, not a halo.
                glow = 0.8 * math.exp(-h / 14.0)
                rays = 1.35 * math.exp(-h / 48.0) * _streamers(theta, t) ** 3
                v = glow + rays
            # Diamond ring: a hot bead on the rim with a short flare.
            gap = math.atan2(math.sin(theta - bead), math.cos(theta - bead))
            v += 1.4 * math.exp(-(gap / 0.22) ** 2) * math.exp(-max(0.0, d - MOON_R) / 16.0)
            v = min(v, 1.0)
            ch = RAMP[int(v * (len(RAMP) - 1))]
            if ch == " " and (c, r) in stars:
                ch = "+" if stars[(c, r)] > 0.85 and twinkle.random() > 0.4 else "." if twinkle.random() > 0.25 else " "
            line.append(ch)
        rows.append("".join(line).rstrip())
    return rows


def frames() -> list[list[str]]:
    return [frame(t) for t in range(FRAMES)]


if __name__ == "__main__":
    print("\n".join(frame(0)))
