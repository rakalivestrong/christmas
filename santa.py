"""
Santa's sleigh & flying reindeer made of 3D ASCII characters in Tkinter.
Features:
- Progressive build-up animation starting from the reindeer's nose -> sleigh -> Santa
- Continuous drop of 3D wrapped presents & falling code/sparkle particles
- No Christmas tree (pure night sky flight)

    py -m pip install numpy
    py santa.py

Controls:  SPACE = pause   R = replay build-up   ESC = quit
"""
import math
import time
import numpy as np

W = H = 805
rng = np.random.default_rng(42)

CAM_DIST, FOCAL, TILT = 6.4, 1920.0 * 805 / 900, 0.10

# ----------------------------------------------------------------- palette --
RED = (225, 40, 45)
DARK_RED = (155, 22, 28)
GOLD = (255, 205, 70)
WHITE = (245, 245, 250)
SKIN = (245, 195, 165)
BLACK = (35, 35, 42)
FUR = (175, 115, 65)
PALE = (235, 200, 155)
HARNESS = (210, 45, 45)
NOSE_RED = (255, 50, 50)
MOON_COL = (245, 242, 220)
CODE_GREEN = (90, 245, 140)
CODE_CYAN = (95, 215, 255)

GIFT_STYLES = [
    ((150, 100, 210), GOLD),
    ((60, 170, 90), RED),
    (RED, GOLD),
    ((60, 100, 230), RED),
    ((235, 120, 40), GOLD),
]


def rot_y(p, a):
    c, s = math.cos(a), math.sin(a)
    return p @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]).T


def ellipsoid(center, radii, n):
    v = rng.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    pts = np.asarray(center, float) + v * np.asarray(radii, float)
    nrm = v / np.asarray(radii, float)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    return pts, nrm


def tube(pts_path, r0, r1, n):
    path = np.asarray(pts_path, float)
    segs = path[1:] - path[:-1]
    lens = np.linalg.norm(segs, axis=1)
    cum = np.concatenate([[0.0], np.cumsum(lens)])
    total = cum[-1]

    u = rng.random(n)
    dist = u * total
    idx = np.clip(np.searchsorted(cum, dist, side="right") - 1, 0, len(segs) - 1)
    local_t = (dist - cum[idx]) / np.maximum(lens[idx], 1e-8)
    spine = path[idx] + segs[idx] * local_t[:, None]

    tang = segs[idx] / np.maximum(lens[idx, None], 1e-8)
    up = np.where((np.abs(tang[:, 1]) < 0.9)[:, None], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0])
    b1 = np.cross(tang, up)
    b1 /= np.linalg.norm(b1, axis=1, keepdims=True)
    b2 = np.cross(tang, b1)

    ang = rng.random(n) * 2 * math.pi
    rad = r0 + (r1 - r0) * u
    nrm = b1 * np.cos(ang)[:, None] + b2 * np.sin(ang)[:, None]
    pts = spine + nrm * rad[:, None]
    return pts, nrm, u


def box_surface(size, n):
    """Points on the surface of a 3D gift box centered at origin."""
    sx, sy, sz = size
    areas = np.array([sy * sz, sy * sz, sx * sz, sx * sz, sx * sy, sx * sy])
    face = rng.choice(6, n, p=areas / areas.sum())
    pts = rng.uniform(-0.5, 0.5, (n, 3)) * np.array(size)
    nrm = np.zeros((n, 3))
    for f in range(6):
        m = face == f
        axis, sign = f // 2, (1 if f % 2 else -1)
        pts[m, axis] = sign * size[axis] / 2
        nrm[m, axis] = sign
    return pts, nrm


class Rig:
    """Collects 3D points, colors, wave amplitude, and spawn time (t0)."""

    def __init__(self):
        self._p, self._c, self._amp, self._t0 = [], [], [], []

    def add(self, pts, col, wave_amp=0.0, t_offset=0.0, x_spread=1.0):
        pts = np.asarray(pts, float).reshape(-1, 3)
        n = len(pts)
        self._p.append(pts)
        self._c.append(np.broadcast_to(np.asarray(col, float), (n, 3)).copy())
        self._amp.append(np.broadcast_to(np.asarray(wave_amp, float), (n,)).copy())
        # Spawn front-to-back (higher X appears earlier)
        spawn = t_offset + np.maximum(0.0, (0.55 - pts[:, 0])) * x_spread + rng.random(n) * 0.18
        self._t0.append(spawn)

    def finish(self):
        self.pos = np.concatenate(self._p)
        self.col = np.clip(np.concatenate(self._c), 0, 255)
        self.amp = np.concatenate(self._amp)
        self.t0 = np.concatenate(self._t0)
        return self


def build_deer():
    """Builds the reindeer; spawns first from nose (t=0.0) to tail (t~1.3s)."""
    q = Rig()

    # Rudolph's glowing red nose (appears first!)
    p, _ = ellipsoid((0.52, 0.215, 0.0), (0.028, 0.028, 0.028), 200)
    q.add(p, NOSE_RED, wave_amp=0.05, t_offset=0.0, x_spread=1.2)

    # head & snout
    p, _ = ellipsoid((0.38, 0.23, 0.0), (0.11, 0.075, 0.065), 850)
    q.add(p, FUR, wave_amp=0.05, t_offset=0.1, x_spread=1.2)
    p, _ = ellipsoid((0.46, 0.21, 0.0), (0.06, 0.045, 0.045), 350)
    q.add(p, PALE, wave_amp=0.05, t_offset=0.05, x_spread=1.2)

    # ears & antlers
    for sgn in (-1, 1):
        p, _ = ellipsoid((0.33, 0.29, sgn * 0.065), (0.045, 0.02, 0.015), 140)
        q.add(p, FUR, wave_amp=0.05, t_offset=0.25, x_spread=1.2)
        main_antler = [(0.35, 0.30, sgn * 0.03), (0.33, 0.42, sgn * 0.08), (0.36, 0.52, sgn * 0.11)]
        p, _, _ = tube(main_antler, 0.012, 0.006, 260)
        q.add(p, PALE, wave_amp=0.05, t_offset=0.3, x_spread=1.2)
        branch = [(0.34, 0.39, sgn * 0.06), (0.41, 0.45, sgn * 0.09)]
        p, _, _ = tube(branch, 0.009, 0.005, 130)
        q.add(p, PALE, wave_amp=0.05, t_offset=0.35, x_spread=1.2)

    # neck & collar
    p, n, u = tube([(0.16, 0.04, 0.0), (0.33, 0.19, 0.0)], 0.08, 0.06, 950)
    throat = (n[:, 0] * 0.7 + n[:, 1] * 0.7) > 0.35
    collar = u < 0.18
    rgb = np.where(collar[:, None], HARNESS, np.where(throat[:, None], PALE, FUR))
    q.add(p, rgb, wave_amp=0.05, t_offset=0.25, x_spread=1.2)

    # body
    p, n = ellipsoid((0.0, 0.0, 0.0), (0.28, 0.13, 0.11), 2400)
    pale = (n[:, 1] < -0.45) | ((n[:, 0] > 0.7) & (n[:, 1] < 0.25))
    strap = np.abs(p[:, 0] - 0.10) < 0.022
    rgb = np.where(strap[:, None], HARNESS, np.where(pale[:, None], PALE, FUR))
    q.add(p, rgb, wave_amp=0.04, t_offset=0.35, x_spread=1.2)

    # tail
    p, _ = ellipsoid((-0.29, 0.06, 0.0), (0.05, 0.035, 0.03), 180)
    q.add(p, PALE, wave_amp=0.06, t_offset=0.55, x_spread=1.2)

    # 4 galloping legs
    legs = [
        [(0.18, -0.06, 0.07), (0.30, -0.16, 0.07), (0.40, -0.22, 0.07)],
        [(0.18, -0.06, -0.07), (0.24, -0.18, -0.07), (0.29, -0.27, -0.07)],
        [(-0.18, -0.05, 0.07), (-0.28, -0.17, 0.07), (-0.37, -0.24, 0.07)],
        [(-0.18, -0.05, -0.07), (-0.23, -0.18, -0.07), (-0.27, -0.27, -0.07)],
    ]
    for path in legs:
        p, _, u = tube(path, 0.032, 0.020, 320)
        hoof = u > 0.85
        rgb = np.where(hoof[:, None], BLACK, FUR)
        q.add(p, rgb, wave_amp=0.07, t_offset=0.45, x_spread=1.2)

    return q.finish()


def build_sleigh_and_santa():
    """Builds the reins, sleigh, Santa, and gift sack; spawns AFTER the reindeer."""
    q = Rig()

    # Golden reins appear right as reindeer finishes (t ~ 1.1 -> 1.8)
    for sgn in (-1, 1):
        rein = [(0.30, 0.17, sgn * 0.08), (0.72, 0.14, sgn * 0.07), (1.18, 0.24, sgn * 0.05)]
        p, _, _ = tube(rein, 0.006, 0.006, 280)
        q.add(p, GOLD, wave_amp=0.035, t_offset=1.05, x_spread=0.9)

    # Sleigh golden runners & struts (t ~ 1.4 -> 2.6)
    for sgn in (-1, 1):
        runner_pts = [
            (-0.68, -0.28, sgn * 0.21),
            (-0.20, -0.28, sgn * 0.21),
            (0.32, -0.28, sgn * 0.21),
            (0.55, -0.22, sgn * 0.21),
            (0.66, -0.09, sgn * 0.21),
            (0.60, -0.02, sgn * 0.21),
        ]
        p, _, _ = tube(runner_pts, 0.016, 0.013, 520)
        q.add(p, GOLD, wave_amp=0.015, t_offset=1.45, x_spread=1.1)

        for sx in (-0.38, 0.05, 0.36):
            p, _, _ = tube([(sx, -0.28, sgn * 0.21), (sx, -0.14, sgn * 0.19)], 0.011, 0.011, 120)
            q.add(p, GOLD, wave_amp=0.015, t_offset=1.60, x_spread=1.1)

    # Sleigh body (t ~ 1.6 -> 2.8)
    n = 4200
    u = rng.uniform(-0.65, 0.55, n)
    v = rng.uniform(-1.0, 1.0, n)
    w = rng.random(n)

    rim_y = 0.28 * np.exp(-((u + 0.55) / 0.28) ** 2) + 0.22 * np.exp(-((u - 0.50) / 0.22) ** 2) + 0.05
    base_y = -0.16 + 0.14 * np.maximum(0.0, u - 0.15) ** 1.5
    half_w = 0.26 * (1.0 - 0.35 * np.maximum(0.0, u - 0.1) ** 2)

    is_floor = rng.random(n) < 0.25
    x = u
    y = np.where(is_floor, base_y, base_y + w * (rim_y - base_y))
    z = np.where(is_floor, v * half_w, np.sign(v) * half_w * (0.85 + 0.15 * w))

    is_gold_trim = (~is_floor) & ((w > 0.86) | (w < 0.10))
    is_swirl = (~is_floor) & (np.abs(np.sin(u * 9.0) * 0.35 - (w - 0.45)) < 0.07)
    rgb = np.where((is_gold_trim | is_swirl)[:, None], GOLD, RED)
    q.add(np.stack([x, y, z], 1), rgb, wave_amp=0.015, t_offset=1.60, x_spread=1.1)

    # Santa Claus (t ~ 2.0 -> 2.8)
    p, n = ellipsoid((0.02, 0.12, 0.0), (0.17, 0.21, 0.18), 1800)
    belt = np.abs(p[:, 1] - 0.05) < 0.026
    buckle = belt & (n[:, 0] > 0.88) & (np.abs(p[:, 2]) < 0.04)
    fur_trim = (n[:, 0] > 0.85) & (~belt) & (np.abs(p[:, 2]) < 0.03)
    rgb = np.where(buckle[:, None], GOLD,
          np.where(belt[:, None], BLACK,
          np.where(fur_trim[:, None], WHITE, RED)))
    q.add(p, rgb, wave_amp=0.018, t_offset=2.05, x_spread=0.8)

    p, _ = ellipsoid((0.04, 0.38, 0.0), (0.095, 0.095, 0.095), 750)
    q.add(p, SKIN, wave_amp=0.02, t_offset=2.20, x_spread=0.8)

    p, _ = ellipsoid((0.10, 0.31, 0.0), (0.08, 0.11, 0.09), 900)
    q.add(p, WHITE, wave_amp=0.022, t_offset=2.15, x_spread=0.8)

    p, _, _ = tube([(0.03, 0.44, 0.0), (0.04, 0.47, 0.0)], 0.102, 0.102, 320)
    q.add(p, WHITE, wave_amp=0.02, t_offset=2.30, x_spread=0.8)
    hat_path = [(0.03, 0.46, 0.0), (-0.03, 0.56, 0.0), (-0.13, 0.59, -0.02), (-0.20, 0.52, -0.03)]
    p, _, _ = tube(hat_path, 0.092, 0.022, 650)
    q.add(p, RED, wave_amp=0.025, t_offset=2.35, x_spread=0.8)
    p, _ = ellipsoid((-0.21, 0.50, -0.03), (0.035, 0.035, 0.035), 220)
    q.add(p, WHITE, wave_amp=0.03, t_offset=2.55, x_spread=0.8)

    for sgn in (-1, 1):
        p, _, u = tube([(0.04, 0.24, sgn * 0.16), (0.19, 0.18, sgn * 0.13), (0.30, 0.17, sgn * 0.08)], 0.045, 0.038, 360)
        cuff = u > 0.80
        q.add(p, np.where(cuff[:, None], WHITE, RED), wave_amp=0.02, t_offset=1.85, x_spread=0.9)

    # Toy sack behind Santa (appears last, t ~ 2.5 -> 3.3)
    p, _ = ellipsoid((-0.34, 0.12, 0.0), (0.22, 0.24, 0.21), 1500)
    q.add(p, DARK_RED, wave_amp=0.015, t_offset=2.45, x_spread=0.9)
    for gx, gy, gz, gcol in [
        (-0.38, 0.34, 0.07, GOLD),
        (-0.28, 0.32, -0.08, (70, 175, 95)),
        (-0.42, 0.30, -0.05, (75, 135, 245)),
    ]:
        box = rng.uniform(-0.06, 0.06, (220, 3)) + np.array([gx, gy, gz])
        q.add(box, gcol, wave_amp=0.015, t_offset=2.65, x_spread=0.9)

    return q.finish()


def build_gift_template(size=(0.24, 0.20, 0.22), box_col=RED, rib_col=GOLD):
    """Builds a reusable 3D gift box + ribbon + bow point cloud."""
    sx, sy, sz = size
    pts, nrm = box_surface(size, 650)
    w = 0.07 * (sx + sz) / 1.0
    is_rib = ((np.abs(pts[:, 0]) < w) & (nrm[:, 0] == 0)) | ((np.abs(pts[:, 2]) < w) & (nrm[:, 2] == 0))
    col = np.where(is_rib[:, None], np.array(rib_col, float), np.array(box_col, float))
    col *= rng.uniform(0.88, 1.08, (len(pts), 1))

    # little bow on top
    bow_pts, bow_cols = [], []
    for sgn in (-1, 1):
        b = rng.normal(size=(35, 3))
        b /= np.linalg.norm(b, axis=1, keepdims=True)
        b = np.array([sgn * 0.035, sy / 2 + 0.02, 0.0]) + b * 0.028
        bow_pts.append(b)
        bow_cols.append(np.tile(rib_col, (len(b), 1)))

    all_p = np.vstack([pts] + bow_pts)
    all_c = np.vstack([col] + bow_cols)
    return all_p, all_c


def build_backdrop():
    """Builds the glowing full moon and starry sky."""
    n = 1600
    r = 0.36 * np.sqrt(rng.random(n))
    a = rng.random(n) * 2 * math.pi
    moon_pts = np.stack([0.22 + r * np.cos(a), 1.46 + r * np.sin(a), np.full(n, -1.6)], 1)
    crater = np.sin(moon_pts[:, 0] * 14.0) * np.cos(moon_pts[:, 1] * 14.0)
    moon_col = np.array(MOON_COL) * (0.85 + 0.15 * crater[:, None])

    n_stars = 280
    stars = np.stack([
        rng.uniform(-3.6, 3.6, n_stars),
        rng.uniform(-2.0, 2.2, n_stars),
        rng.uniform(-2.5, -0.5, n_stars),
    ], 1)
    return moon_pts, moon_col, stars


FOREST_SPAN = 5.2


def ground_height(x, z):
    """Periodic rolling snow-hill height so scrolling wraps seamlessly."""
    phase = x * (2.0 * math.pi / FOREST_SPAN)
    return -1.36 + 0.09 * np.sin(phase + z * 1.4) + 0.05 * np.cos(2.0 * phase - z * 0.9) - 0.10 * np.maximum(0.0, -z)


def build_forest():
    """Builds 3D snow-dusted pine trees and rolling snowy hills."""
    pts_list, col_list = [], []

    # Snowy rolling terrain
    n_ground = 3600
    gx = rng.uniform(-FOREST_SPAN / 2, FOREST_SPAN / 2, n_ground)
    gz = rng.uniform(-1.45, 0.55, n_ground)
    gy = ground_height(gx, gz) + rng.normal(0.0, 0.015, n_ground)
    pts_list.append(np.stack([gx, gy, gz], 1))
    snow_shade = np.clip(0.78 + 0.24 * np.sin(gx * 2.5 + gz), 0.75, 1.05)
    col_list.append(np.array([205.0, 222.0, 244.0]) * snow_shade[:, None])

    # 18 varied 3D evergreen pine trees across foreground & background depths
    tree_specs = [
        (-2.35, -1.25, 0.88, 0.24), (-1.85, -0.35, 0.68, 0.19), (-1.45, -1.05, 0.95, 0.26),
        (-1.05,  0.15, 0.56, 0.16), (-0.70, -0.80, 0.82, 0.23), (-0.30, -1.30, 0.92, 0.25),
        ( 0.05, -0.15, 0.62, 0.18), ( 0.40, -0.95, 0.86, 0.24), ( 0.78,  0.25, 0.54, 0.15),
        ( 1.12, -0.60, 0.76, 0.21), ( 1.48, -1.20, 0.94, 0.26), ( 1.82,  0.05, 0.60, 0.17),
        ( 2.15, -0.85, 0.84, 0.23), ( 2.45, -0.25, 0.66, 0.19), (-2.10,  0.28, 0.52, 0.15),
        (-0.55,  0.30, 0.50, 0.15), ( 0.95, -1.35, 0.90, 0.25), ( 1.65, -0.50, 0.72, 0.20),
    ]

    for tx, tz, height, radius in tree_specs:
        base_y = float(ground_height(tx, tz)) - 0.02

        # Trunk
        trunk_h = height * 0.24
        p_tr, _, _ = tube([(tx, base_y, tz), (tx, base_y + trunk_h, tz)], radius * 0.14, radius * 0.09, 60)
        pts_list.append(p_tr)
        col_list.append(np.tile([108.0, 68.0, 42.0], (len(p_tr), 1)))

        # 5 overlapping layered pine bough tiers
        n_tiers = 5
        for tier in range(n_tiers):
            frac0 = 0.16 + 0.16 * tier
            frac1 = frac0 + 0.26
            y_bot = base_y + height * frac0
            y_top = base_y + height * min(1.0, frac1)
            r_max = radius * (1.0 - 0.17 * tier)

            n_b = 115 - tier * 10
            s = rng.random(n_b) ** 0.75
            ang = rng.random(n_b) * 2.0 * math.pi
            lobe = 1.0 + 0.22 * np.cos(5.0 * ang + tier * 1.1)
            rr = s * r_max * lobe * rng.uniform(0.65, 1.05, n_b)
            yy = y_top - s * (y_top - y_bot) - 0.03 * (s ** 2) * height + rng.normal(0.0, 0.008, n_b)
            xx = tx + rr * np.cos(ang)
            zz = tz + rr * np.sin(ang)

            pts_list.append(np.stack([xx, yy, zz], 1))
            is_snow = (s < 0.42) & (rng.random(n_b) < 0.35)
            base_green = np.array([36.0, 112.0, 58.0]) * (0.72 + 0.42 * (1.0 - s[:, None]))
            snow_col = np.array([218.0, 234.0, 248.0])
            col_list.append(np.where(is_snow[:, None], snow_col, base_green))

    return np.concatenate(pts_list), np.concatenate(col_list)


# ----------------------------------------------------------- rendering ------
CW, CH = 5, 7
COLS, ROWS = W // CW, H // CH
GLYPH_ROWS = {
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "#": [".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "%": ["##..#", "##..#", "...#.", "..#..", ".#...", "#..##", "#..##"],
    "&": [".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"],
    "*": [".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "@": [".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."],
}
GL = np.array([[[c == "#" for c in row] for row in GLYPH_ROWS[ch]] for ch in "01#$%&*+=@"])
GL = np.concatenate([GL, np.zeros((1, CH, CW), bool)])

BURSTS = [
    (0.6, (-1.25, 1.30, -1.2), (255, 95, 110)),
    (2.0, (-0.30, 1.48, -1.0), (110, 220, 255)),
    (3.4, (-1.50, 1.00, -1.3), (255, 215, 90)),
    (4.8, (-0.70, 1.35, -1.1), (165, 255, 140)),
]


def project(pos, yaw):
    p = rot_y(pos, yaw)
    c, s = math.cos(TILT), math.sin(TILT)
    y = p[:, 1] * c - p[:, 2] * s
    z = p[:, 1] * s + p[:, 2] * c
    k = FOCAL / np.maximum(CAM_DIST - z, 0.5)
    return W / 2 + p[:, 0] * k, H / 2 - y * k, z


def render(sleigh, deer, backdrop, forest, sparkles, falling_gifts, code_rain, t, yaw):
    moon_pts, moon_col, stars = backdrop
    forest_pts, forest_col = forest

    # Scroll snowy pine forest smoothly from right to left under the sleigh
    f_pos = forest_pts.copy()
    f_pos[:, 0] = ((f_pos[:, 0] - t * 0.42 + FOREST_SPAN / 2) % FOREST_SPAN) - FOREST_SPAN / 2

    # Lift sleigh & reindeer slightly into upper-middle sky so dropped gifts have room to fall
    sky_y = 0.55
    bob_y = sky_y + 0.08 * math.sin(t * 2.6)

    # Filter points that have spawned so far (reindeer builds up first!)
    s_mask = sleigh.t0 <= t
    s_pos = sleigh.pos[s_mask].copy()
    s_pos[:, 1] += bob_y + sleigh.amp[s_mask] * np.sin(t * 4.5 - s_pos[:, 0] * 3.0)
    s_pos[:, 0] -= 0.55

    d_mask = deer.t0 <= t
    d_pos = deer.pos[d_mask].copy()
    d_pos[:, 1] += sky_y + 0.11 * math.sin(t * 2.6 - 0.7) + deer.amp[d_mask] * np.sin(t * 6.0 - d_pos[:, 0] * 4.0)
    d_pos[:, 0] += 0.62

    # Firework bursts
    fw_pos, fw_col = [], []
    for k, (t0, center, col) in enumerate(BURSTS):
        age = (t - t0) % 5.6
        if 0.0 <= age <= 1.4:
            dirs = np.random.default_rng(100 + k).normal(size=(150, 3))
            dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
            rad = (1.0 - math.exp(-age * 3.2)) * 0.42
            fade = max(0.0, 1.0 - age / 1.4)
            pts = np.asarray(center) + dirs * rad
            pts[:, 1] -= 0.18 * age * age
            fw_pos.append(pts)
            fw_col.append(np.tile(np.asarray(col) * fade, (len(pts), 1)))

    # Falling 3D gift boxes dropped from Santa's sleigh
    gift_pos, gift_col = [], []
    for g in falling_gifts:
        p = rot_y(g["pts"], g["spin"]) + g["center"]
        gift_pos.append(p)
        gift_col.append(g["col"])

    all_pos = [moon_pts, f_pos, s_pos, d_pos, sparkles[:, :3], code_rain[:, :3]] + fw_pos + gift_pos
    all_col = [moon_col, forest_col, sleigh.col[s_mask], deer.col[d_mask], sparkles[:, 3:6], code_rain[:, 3:6]] + fw_col + gift_col

    pos = np.concatenate(all_pos)
    col = np.concatenate(all_col)

    x, y, z = project(pos, yaw)
    order = np.argsort(z)
    x, y, z, col = x[order], y[order], z[order], col[order]

    cx, cy = (x // CW).astype(np.int32), (y // CH).astype(np.int32)
    ok = (cx >= 0) & (cx < COLS) & (cy >= 0) & (cy < ROWS)
    z, cell, col = z[ok], (cy * COLS + cx)[ok], col[ok]

    shade = np.clip(0.55 + 0.45 * (z + 2.0) / 3.5, 0.55, 1.0)
    gid = np.full(ROWS * COLS, -1, np.int8)
    grid_col = np.zeros((ROWS * COLS, 3), np.uint8)
    gid[cell] = (order[ok] % 10).astype(np.int8)
    grid_col[cell] = np.clip(col * shade[:, None], 0, 255).astype(np.uint8)

    mask = GL[gid.reshape(ROWS, COLS)].transpose(0, 2, 1, 3).reshape(H, W)
    px = np.repeat(np.repeat(grid_col.reshape(ROWS, COLS, 3), CH, 0), CW, 1)
    mul = np.where(mask, 256, 97).astype(np.uint16)
    img = ((px.astype(np.uint16) * mul[..., None]) >> 8).astype(np.uint8)

    # Background twinkling stars
    sx, sy, _ = project(stars, 0.0)
    sx, sy = sx.astype(np.int32), sy.astype(np.int32)
    twinkle = (140 + 115 * np.sin(t * 3.5 + np.arange(len(stars)))).astype(np.uint8)
    m = (sx >= 0) & (sx < W - 1) & (sy >= 0) & (sy < H - 1)
    img[sy[m], sx[m]] = twinkle[m, None]

    return img


def main():
    import tkinter as tk

    sleigh = build_sleigh_and_santa()
    deer = build_deer()
    backdrop = build_backdrop()
    forest = build_forest()

    # Pre-build 5 colorful gift box templates
    gift_templates = [
        build_gift_template(size=(0.24, 0.20, 0.22), box_col=bcol, rib_col=rcol)
        for bcol, rcol in GIFT_STYLES
    ]

    # Golden trail behind sleigh
    n_sparks = 280
    sparkles = np.zeros((n_sparks, 6), float)
    sparkles[:, 0] = rng.uniform(-2.8, -0.5, n_sparks)
    sparkles[:, 1] = rng.uniform(0.20, 0.65, n_sparks)
    sparkles[:, 2] = rng.uniform(-0.35, 0.35, n_sparks)
    sparkles[:, 3:6] = GOLD

    # Falling code/data sparkles dropping beneath the sleigh
    n_code = 220
    code_rain = np.zeros((n_code, 6), float)
    code_rain[:, 0] = rng.uniform(-1.4, 0.0, n_code)
    code_rain[:, 1] = rng.uniform(-2.2, 0.4, n_code)
    code_rain[:, 2] = rng.uniform(-0.4, 0.4, n_code)
    is_cyan = rng.random(n_code) < 0.45
    code_rain[:, 3:6] = np.where(is_cyan[:, None], CODE_CYAN, CODE_GREEN)

    falling_gifts = []

    root = tk.Tk()
    root.title("Santa's Sleigh - Dropping Gifts & Code")
    root.resizable(False, False)
    canvas = tk.Canvas(root, width=W, height=H, bg="black", highlightthickness=0)
    canvas.pack()
    photo = tk.PhotoImage(width=W, height=H)
    canvas.create_image(0, 0, image=photo, anchor="nw")

    state = {"t": 0.0, "paused": False, "last": time.time(), "next_drop": 2.4}

    def key(e):
        if e.keysym == "Escape":
            root.destroy()
        elif e.keysym == "space":
            state["paused"] = not state["paused"]
        elif e.keysym.lower() == "r":
            state["t"] = 0.0
            state["next_drop"] = 2.4
            falling_gifts.clear()

    root.bind("<Key>", key)

    def frame():
        start = time.time()
        dt, state["last"] = start - state["last"], start
        if state["paused"]:
            dt = 0.0
        state["t"] += dt
        t = state["t"]

        # Golden trail streaming behind sleigh
        sparkles[:, 0] -= 1.6 * dt
        sparkles[:, 1] += np.sin(t * 4.0 + sparkles[:, 0] * 5.0) * 0.12 * dt
        reset_s = sparkles[:, 0] < -3.0
        sparkles[reset_s, 0] = rng.uniform(-1.1, -0.4, reset_s.sum())
        sparkles[reset_s, 1] = rng.uniform(0.22, 0.60, reset_s.sum())

        # Falling code particles dropping downward from the toy sack
        if t > 2.2:
            code_rain[:, 1] -= 1.35 * dt
            code_rain[:, 0] -= 0.35 * dt
            reset_c = code_rain[:, 1] < -2.3
            code_rain[reset_c, 0] = rng.uniform(-1.15, -0.65, reset_c.sum())
            code_rain[reset_c, 1] = rng.uniform(0.35, 0.65, reset_c.sum())
            code_rain[reset_c, 2] = rng.uniform(-0.25, 0.25, reset_c.sum())

        # Spawn a new 3D gift box every ~0.55s once Santa & sack have formed
        if t >= state["next_drop"]:
            pts, col = gift_templates[len(falling_gifts) % len(gift_templates)]
            falling_gifts.append({
                "pts": pts,
                "col": col,
                "center": np.array([-0.88 + rng.uniform(-0.12, 0.12), 0.55, rng.uniform(-0.18, 0.18)]),
                "vx": rng.uniform(-0.45, -0.15),
                "vy": -0.25,
                "spin": rng.uniform(0, 6.28),
                "spin_vel": rng.uniform(-2.2, 2.2),
            })
            state["next_drop"] = t + 0.55

        # Update physics of all falling gifts & remove those off-screen at bottom
        alive = []
        for g in falling_gifts:
            g["vy"] -= 1.45 * dt
            g["center"][0] += g["vx"] * dt
            g["center"][1] += g["vy"] * dt
            g["spin"] += g["spin_vel"] * dt
            if g["center"][1] > -2.5:
                alive.append(g)
        falling_gifts[:] = alive

        yaw = -0.26 + 0.12 * math.sin(t * 0.6)
        img = render(sleigh, deer, backdrop, forest, sparkles, falling_gifts, code_rain, t, yaw)
        photo.configure(data=b"P6 %d %d 255\n" % (W, H) + img.tobytes())
        root.after(max(1, int(1000 / 30 - (time.time() - start) * 1000)), frame)

    frame()
    root.mainloop()


if __name__ == "__main__":
    main()