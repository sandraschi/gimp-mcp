"""Render the vase in src/gimp_mcp/demos/samples: a small ray marcher, no model, no photo.

Usage: uv run python scripts/render_sample_vase.py <output.jpg>
"""

import sys

import numpy as np
from PIL import Image

WIDTH, HEIGHT, SUPERSAMPLE = 1200, 900, 2
FLOOR = -1.0
# Height and radius of the vase, from foot to lip.
PROFILE_Y = np.array([-1.0, -0.96, -0.75, -0.45, -0.1, 0.25, 0.5, 0.7, 0.85, 0.97, 1.03])
PROFILE_R = np.array([0.30, 0.33, 0.47, 0.60, 0.62, 0.48, 0.31, 0.215, 0.205, 0.26, 0.31])


def smooth_profile():
    """Spline-like lookup table: linear knots blurred into a round contour."""
    y = np.linspace(-1.0, 1.03, 800)
    r = np.interp(y, PROFILE_Y, PROFILE_R)
    kernel = np.hanning(300)
    padded = np.pad(r, 150, mode="reflect", reflect_type="odd")
    return y, np.convolve(padded, kernel / kernel.sum(), mode="same")[150:-150]


Y_TABLE, R_TABLE = smooth_profile()


def distance(p):
    """Lower bound of the distance from points p to the vase."""
    side = np.hypot(p[:, 0], p[:, 2]) - np.interp(p[:, 1], Y_TABLE, R_TABLE)
    cap = np.abs(p[:, 1] - 0.015) - 1.015
    return np.maximum(side * 0.62, cap)


def normals(p):
    e = 1e-3
    grad = [distance(p + np.eye(3)[i] * e) - distance(p - np.eye(3)[i] * e) for i in range(3)]
    n = np.stack(grad, axis=1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


def glaze(p):
    """Deep teal that breaks to raw clay at the foot, with fine throwing rings."""
    teal, deep, clay = np.array([0.02, 0.27, 0.30]), np.array([0.01, 0.10, 0.17]), np.array([0.30, 0.105, 0.05])
    angle = np.arctan2(p[:, 2], p[:, 0])
    edge = -0.66 + 0.035 * np.sin(angle * 5) + 0.02 * np.sin(angle * 11 + 1)
    down = np.clip((p[:, 1] + 0.6) / 1.5, 0, 1)[:, None]
    rings = 1 + 0.05 * np.sin(p[:, 1] * 95)[:, None]
    mix = 1 / (1 + np.exp(-(p[:, 1] - edge) * 90))[:, None]
    return (clay * (1 - mix) + (teal * down + deep * (1 - down)) * mix) * rings, mix[:, 0]


def softbox(d, center, size):
    """Brightness of a rectangular studio light seen in direction d."""
    side = unit(np.cross([0, 1, 0], center))
    up = np.cross(center, side)
    facing = d @ center
    u, v = d @ side / np.maximum(facing, 1e-3), d @ up / np.maximum(facing, 1e-3)
    edges = [np.clip((np.abs(x) - s) * 60, -50, 50) for x, s in ((u, size[0]), (v, size[1]))]
    inside = 1 / (1 + np.exp(edges[0])) / (1 + np.exp(edges[1]))
    return inside * (facing > 0)


def render():
    w, h = WIDTH * SUPERSAMPLE, HEIGHT * SUPERSAMPLE
    px, py = np.meshgrid((np.arange(w) + 0.5 - w / 2) / h, (h / 2 - np.arange(h) - 0.5) / h)
    # Seamless paper: a soft pool of light around the subject.
    glow = np.exp(-((px + 0.05) ** 2 / 0.42 + (py - 0.05) ** 2 / 0.3))
    paper = np.array([0.80, 0.78, 0.75]) * (0.70 + 0.30 * glow)[..., None]
    # Shadow on the paper: a wide one to the right and a tight one at the foot.
    foot = -0.373
    wide = 0.24 * np.exp(-(((px - 0.13) / 0.30) ** 2 + ((py - foot + 0.015) / 0.040) ** 2))
    tight = 0.38 * np.exp(-(((px - 0.01) / 0.135) ** 2 + ((py - foot) / 0.016) ** 2))
    image = (paper * (1 - np.clip(wide + tight, 0, 0.8))[..., None]).reshape(-1, 3)

    origin = np.array([0.0, 0.42, 6.2])
    forward = unit(np.array([0.0, 0.0, 0.0]) - origin)
    right = unit(np.cross(forward, [0, 1, 0]))
    up = np.cross(right, forward)
    rays = forward * 2.25 + px.reshape(-1, 1) * right + py.reshape(-1, 1) * up
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    active = np.flatnonzero(np.abs(px.reshape(-1)) < 0.28)
    depth = np.full(active.size, 4.8)
    alive = np.ones(active.size, dtype=bool)
    hit = np.zeros(active.size, dtype=bool)
    for _ in range(110):
        index = np.flatnonzero(alive)
        if not index.size:
            break
        step = distance(origin + rays[active[index]] * depth[index, None])
        depth[index] += step
        hit[index[step < 4e-4]] = True
        alive[index] = (step >= 4e-4) & (depth[index] < 7.6)
    d = rays[active[hit]]
    p = origin + d * depth[hit][:, None]
    n = normals(p)
    base, glossy = glaze(p)
    key, fill = unit([-0.75, 0.55, 0.65]), unit([0.9, 0.15, 0.35])
    light = 1.5 * np.clip(n @ key, 0, 1) + 0.30 * np.clip(n @ fill, 0, 1) + 0.35 + 0.12 * n[:, 1]
    mirror = d - 2 * np.sum(d * n, axis=1, keepdims=True) * n
    fresnel = 0.045 + 0.955 * (1 - np.clip(-np.sum(d * n, axis=1), 0, 1)) ** 5
    studio = 0.30 + 0.25 * np.clip(mirror[:, 1], 0, 1)
    shine = fresnel * studio * 0.9 + 0.62 * softbox(mirror, key, (0.22, 0.55)) + 0.16 * softbox(mirror, fill, (0.12, 0.7))
    color = base * light[:, None] + (shine * (0.12 + 0.88 * glossy))[:, None]
    # The inside of the neck, seen through the lip.
    opening = p[:, 1] > 1.02
    radius = np.hypot(p[:, 0], p[:, 2])
    color[opening & (radius < 0.235)] *= 0.10
    image[active[hit]] = color

    image = np.clip(image, 0, 1).reshape(h, w, 3)
    image = image.reshape(HEIGHT, SUPERSAMPLE, WIDTH, SUPERSAMPLE, 3).mean(axis=(1, 3))
    encoded = np.where(image <= 0.0031308, image * 12.92, 1.055 * image ** (1 / 2.4) - 0.055)
    grain = np.random.default_rng(7).normal(0, 0.004, encoded.shape[:2])[..., None]
    return Image.fromarray((np.clip(encoded + grain, 0, 1) * 255).round().astype(np.uint8))


if __name__ == "__main__":
    render().save(sys.argv[1], quality=93)
