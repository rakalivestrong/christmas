"""
Full-Windowed Animated Christmas Story (ASCII / Pixel-Art)
Combines santa.py (Act 1 & Act 2) with the Cozy Christmas Eve Room (Act 3).

Controls:  SPACE = pause   R = replay from start   F11 = fullscreen   ESC = quit
"""
import math
import time
from datetime import datetime, timedelta, timezone
import numpy as np
import santa

CW, CH = 5, 5
COLS, ROWS = 192, 101
W_SRC, H_SRC = COLS * CW, ROWS * CH  # 960 x 505 (scales 2x2 -> 1920 x 1010 full windowed)

rng = np.random.default_rng(7)
XX, YY = np.meshgrid(np.arange(COLS, dtype=np.float32), np.arange(ROWS, dtype=np.float32))


def cell_hash(x, y):
    n = np.sin(x * 127.1 + y * 311.7) * 43758.5453123
    return n - np.floor(n)


HASH = cell_hash(XX, YY)

# ------------------------------------------------------------- 5x5 glyphs --
GLYPH_ROWS = {
    " ": [".....", ".....", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", "..#..", "....."],
    ":": [".....", "..#..", ".....", "..#..", "....."],
    "-": [".....", ".....", "#####", ".....", "....."],
    "=": [".....", "#####", ".....", "#####", "....."],
    "|": ["..#..", "..#..", "..#..", "..#..", "..#.."],
    "~": [".....", ".#.#.", "#.#.#", ".....", "....."],
    "^": ["..#..", ".#.#.", "#...#", ".....", "....."],
    "+": [".....", "..#..", "#####", "..#..", "....."],
    "*": ["#.#.#", ".###.", "#####", ".###.", "#.#.#"],
    "%": ["##..#", "...#.", "..#..", ".#...", "#..##"],
    "#": [".#.#.", "#####", ".#.#.", "#####", ".#.#."],
    "@": [".###.", "#..##", "#.#.#", "#....", ".###."],
    "0": [".###.", "#..##", "#.#.#", "##..#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", ".###."],
    "$": [".####", "#.#..", ".###.", "..#.#", "####."],
}
GLYPH_ORDER = " .:-=|~^+*%#@01$"
G_IDX = {ch: i for i, ch in enumerate(GLYPH_ORDER)}
GL = np.array([[[c == "#" for c in r] for r in GLYPH_ROWS[ch]] for ch in GLYPH_ORDER], dtype=bool)


# ---------------------------------------------------------- shape helpers ---
def rect(x0, y0, x1, y1):
    return (XX >= x0) & (XX <= x1) & (YY >= y0) & (YY <= y1)


def oval(cx, cy, rx, ry):
    return ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 <= 1.0


def segment(p0, p1, thickness=0.75):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy + 1e-6
    t = np.clip(((XX - x0) * dx + (YY - y0) * dy) / l2, 0.0, 1.0)
    px, py = x0 + t * dx, y0 + t * dy
    return np.hypot(XX - px, YY - py) <= thickness


def blur2d(arr, passes=3):
    out = arr
    for _ in range(passes):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        out = p[1:-1, 1:-1] * 0.4 + (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) * 0.15
    return out


# ----------------------------------------------------------- sky / santa ----
ACT1_END = 13.0
ACT2_END = 17.5
SANTA_FOCAL = 1140.0

ASCII_FONT_5X5 = {
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "E": ["#####", "#....", "####.", "#....", "#####"],
    "R": ["####.", "#...#", "####.", "#..#.", "#...#"],
    "Y": ["#...#", ".#.#.", "..#..", "..#..", "..#.."],
    "C": [".####", "#....", "#....", "#....", ".####"],
    "H": ["#...#", "#...#", "#####", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "#####"],
    "S": [".####", "#....", ".###.", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#.."],
    "A": [".###.", "#...#", "#####", "#...#", "#...#"],
}


def _draw_ascii_greeting(grid_col, gid, emit, t, fade_out):
    """Draw 'MERRY' / 'CHRISTMAS' in 5x5 ASCII blocks with typing animation + cursor."""
    if t < 1.2 or fade_out <= 0.01:
        return
    lines = [("MERRY", 81, 4), ("CHRISTMAS", 69, 11)]
    chars_total = sum(len(w) for w, _, _ in lines)
    n_typed = min(chars_total, int(max(0.0, (t - 1.2) / 0.18)))

    shimmer = (0.88 + 0.12 * math.sin(t * 2.8)) * fade_out
    fg = np.array([1.0 * shimmer, 0.84 * shimmer, 0.28 * shimmer], np.float32)
    shadow_c = np.array([0.42 * fade_out, 0.08 * fade_out, 0.10 * fade_out], np.float32)

    idx_global = 0
    last_pos = None
    for word, ox, oy in lines:
        for li, ch in enumerate(word):
            if idx_global < n_typed:
                lx = ox + li * 6
                glyph = ASCII_FONT_5X5[ch]
                for ry, row_s in enumerate(glyph):
                    for rx, bit in enumerate(row_s):
                        if bit == "#":
                            gx, gy = lx + rx, oy + ry
                            if 0 <= gy + 1 < ROWS and 0 <= gx + 1 < COLS:
                                grid_col[gy + 1, gx + 1] = shadow_c
                                gid[gy + 1, gx + 1] = G_IDX["+"]
                            if 0 <= gy < ROWS and 0 <= gx < COLS:
                                grid_col[gy, gx] = fg
                                gid[gy, gx] = G_IDX["#"] if (rx + ry) % 2 == 0 else G_IDX["*"]
                                emit[gy, gx] = fg * 0.9
                last_pos = (lx + 6, oy)
            idx_global += 1

    typing_done_t = 1.2 + chars_total * 0.18
    if t < typing_done_t + 1.8 and int(t * 4.0) % 2 == 0:
        cx, cy = last_pos if last_pos is not None else (81, 4)
        for ry in range(5):
            if 0 <= cy + ry < ROWS and 0 <= cx < COLS:
                grid_col[cy + ry, cx] = (1.0 * fade_out, 0.95 * fade_out, 0.65 * fade_out)
                gid[cy + ry, cx] = G_IDX["|"]
                emit[cy + ry, cx] = (0.9 * fade_out, 0.8 * fade_out, 0.4 * fade_out)


def project_sky(pos, yaw, cam_y=0.0, cam_dist=santa.CAM_DIST):
    p = santa.rot_y(pos, yaw)
    p[:, 1] -= cam_y
    c, s = math.cos(santa.TILT), math.sin(santa.TILT)
    y = p[:, 1] * c - p[:, 2] * s
    z = p[:, 1] * s + p[:, 2] * c
    k = SANTA_FOCAL / np.maximum(cam_dist - z, 0.5)
    return W_SRC / 2 + p[:, 0] * k, H_SRC / 2 - y * k, z


class SkyAct:
    """Act 1 & Act 2: Santa's 3D sleigh dropping highlighted 3D gifts (widescreen)."""

    def __init__(self):
        self.sleigh = santa.build_sleigh_and_santa()
        self.deer = santa.build_deer()
        moon_pts, moon_col, _ = santa.build_backdrop()
        # Wide starry backdrop filling full 192-col sky
        n_stars = 460
        wide_stars = np.stack([
            rng.uniform(-5.4, 5.4, n_stars),
            rng.uniform(-2.0, 2.2, n_stars),
            rng.uniform(-2.5, -0.5, n_stars),
        ], 1)
        self.backdrop = (moon_pts, moon_col, wide_stars)

        # Widen forest to span full widescreen viewport seamlessly
        f_pts, f_col = santa.build_forest()
        f_pts_wide = np.vstack([f_pts, f_pts + np.array([santa.FOREST_SPAN, 0.0, 0.0])])
        f_pts_wide[:, 0] = ((f_pts_wide[:, 0] + santa.FOREST_SPAN) % (santa.FOREST_SPAN * 2)) - santa.FOREST_SPAN
        self.forest_span = santa.FOREST_SPAN * 2
        self.forest = (f_pts_wide, np.vstack([f_col, f_col]))

        self.gift_templates = [
            santa.build_gift_template(size=(0.24, 0.20, 0.22), box_col=bcol, rib_col=rcol)
            for bcol, rcol in santa.GIFT_STYLES
        ]
        self.reset()

    def reset(self):
        n_sparks = 280
        self.sparkles = np.zeros((n_sparks, 6), float)
        self.sparkles[:, 0] = rng.uniform(-3.6, -0.5, n_sparks)
        self.sparkles[:, 1] = rng.uniform(0.0, 0.45, n_sparks)
        self.sparkles[:, 2] = rng.uniform(-0.35, 0.35, n_sparks)
        self.sparkles[:, 3:6] = santa.GOLD

        n_code = 190
        self.code_rain = np.zeros((n_code, 6), float)
        self.code_rain[:, 0] = rng.uniform(-1.3, 0.0, n_code)
        self.code_rain[:, 1] = rng.uniform(-2.2, 0.3, n_code)
        self.code_rain[:, 2] = rng.uniform(-0.4, 0.4, n_code)
        is_cyan = rng.random(n_code) < 0.45
        self.code_rain[:, 3:6] = np.where(is_cyan[:, None], santa.CODE_CYAN, santa.CODE_GREEN)

        self.stream_gifts = []
        self.next_stream_drop = 2.8
        self.hero_gifts = []
        self.dropped_count = 0

    def step(self, dt, t):
        self.sparkles[:, 0] -= 1.8 * dt
        self.sparkles[:, 1] += np.sin(t * 4.0 + self.sparkles[:, 0] * 5.0) * 0.12 * dt
        rs = self.sparkles[:, 0] < -4.2
        self.sparkles[rs, 0] = rng.uniform(-1.1, -0.4, rs.sum())
        self.sparkles[rs, 1] = rng.uniform(0.0, 0.40, rs.sum())

        if t > 2.2:
            self.code_rain[:, 1] -= 1.35 * dt
            self.code_rain[:, 0] -= 0.35 * dt
            rc = self.code_rain[:, 1] < -2.3
            self.code_rain[rc, 0] = rng.uniform(-1.15, -0.65, rc.sum())
            self.code_rain[rc, 1] = rng.uniform(0.15, 0.45, rc.sum())
            self.code_rain[rc, 2] = rng.uniform(-0.25, 0.25, rc.sum())

        if 2.8 <= t < 9.0 and t >= self.next_stream_drop:
            idx = len(self.stream_gifts) % len(self.gift_templates)
            pts, col = self.gift_templates[idx]
            self.stream_gifts.append({
                "pts": pts,
                "col": col,
                "center": np.array([-0.88 + rng.uniform(-0.10, 0.10), 0.22, rng.uniform(-0.16, 0.16)]),
                "vx": rng.uniform(-0.45, -0.14),
                "vy": -0.25,
                "spin": rng.uniform(0, 6.28),
                "spin_vel": rng.uniform(-2.2, 2.2),
            })
            self.next_stream_drop = t + 0.65

        alive_stream = []
        for g in self.stream_gifts:
            g["vy"] -= 1.35 * dt
            g["center"][0] += g["vx"] * dt
            g["center"][1] += g["vy"] * dt
            g["spin"] += g["spin_vel"] * dt
            if g["center"][1] > -2.5:
                alive_stream.append(g)
        self.stream_gifts[:] = alive_stream

        drop_times = [9.2, 9.9, 10.6, 11.3, 12.0]
        target_x = [-1.05, -0.52, 0.0, 0.52, 1.05]
        while self.dropped_count < len(drop_times) and t >= drop_times[self.dropped_count]:
            idx = self.dropped_count
            pts, col = self.gift_templates[idx]
            self.hero_gifts.append({
                "pts": pts,
                "col": col,
                "center": np.array([-0.85, 0.22, rng.uniform(-0.15, 0.15)]),
                "target_x": target_x[idx],
                "vy": -0.22,
                "spin": rng.uniform(0, 6.28),
                "spin_vel": 2.2 if idx % 2 == 0 else -2.2,
            })
            self.dropped_count += 1

        in_highlight = t >= ACT1_END
        for i, g in enumerate(self.hero_gifts):
            if not in_highlight:
                g["vy"] = max(-0.95, g["vy"] - 0.72 * dt)
                g["center"][1] += g["vy"] * dt
                g["center"][0] += (g["target_x"] * 0.45 - g["center"][0]) * 0.9 * dt
            else:
                p = np.clip((t - ACT1_END) / (ACT2_END - ACT1_END), 0.0, 1.0)
                hover_y = 0.22 * math.sin(p * math.pi) - 0.45 * (p ** 2.2) + 0.16 * math.sin(t * 2.5 + i * 1.1)
                g["center"][0] += (g["target_x"] - g["center"][0]) * 2.5 * dt
                g["center"][1] += (hover_y - g["center"][1]) * 3.0 * dt
            g["spin"] += g["spin_vel"] * dt

    def render(self, t):
        moon_pts, moon_col, stars = self.backdrop
        forest_pts, forest_col = self.forest

        hl_p = np.clip((t - ACT1_END) / (ACT2_END - ACT1_END), 0.0, 1.0)
        hl_ease = hl_p * hl_p * (3.0 - 2.0 * hl_p)
        cam_y = -0.35 * hl_ease
        cam_dist = santa.CAM_DIST - 1.55 * math.sin(hl_ease * math.pi * 0.85)
        yaw = (-0.26 + 0.12 * math.sin(t * 0.6)) * (1.0 - hl_ease)

        sky_shift = 2.8 * hl_ease
        f_pos = forest_pts.copy()
        f_pos[:, 0] = ((f_pos[:, 0] - t * 0.42 + self.forest_span / 2) % self.forest_span) - self.forest_span / 2
        f_pos[:, 1] += sky_shift

        sky_y = 0.22 + sky_shift
        bob_y = sky_y + 0.08 * math.sin(t * 2.6)
        s_mask = self.sleigh.t0 <= t
        s_pos = self.sleigh.pos[s_mask].copy()
        s_pos[:, 1] += bob_y + self.sleigh.amp[s_mask] * np.sin(t * 4.5 - s_pos[:, 0] * 3.0)
        s_pos[:, 0] -= 0.55

        d_mask = self.deer.t0 <= t
        d_pos = self.deer.pos[d_mask].copy()
        d_pos[:, 1] += sky_y + 0.11 * math.sin(t * 2.6 - 0.7) + self.deer.amp[d_mask] * np.sin(t * 6.0 - d_pos[:, 0] * 4.0)
        d_pos[:, 0] += 0.62

        # Moon in top-right widescreen sky
        m_pos = moon_pts.copy()
        m_pos[:, 0] += 1.65
        m_pos[:, 1] += sky_shift * 0.6 - 0.10

        fw_pos, fw_col = [], []
        if hl_ease < 0.8:
            for k, (t0, center, col_fw) in enumerate(santa.BURSTS):
                age = (t - t0) % 5.6
                if 0.0 <= age <= 1.4:
                    dirs = np.random.default_rng(100 + k).normal(size=(130, 3))
                    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
                    rad = (1.0 - math.exp(-age * 3.2)) * 0.42
                    fade = max(0.0, 1.0 - age / 1.4) * (1.0 - hl_ease)
                    pts_fw = np.asarray(center) + dirs * rad
                    pts_fw[:, 0] *= 1.5
                    pts_fw[:, 1] += sky_shift - 0.15 - 0.18 * age * age
                    fw_pos.append(pts_fw)
                    fw_col.append(np.tile(np.asarray(col_fw) * fade, (len(pts_fw), 1)))

        stream_pos, stream_col = [], []
        for g in self.stream_gifts:
            p = santa.rot_y(g["pts"], g["spin"]) + g["center"]
            p[:, 1] += sky_shift
            stream_pos.append(p)
            stream_col.append(g["col"])

        gift_scale = 1.0 + 0.68 * hl_ease
        gift_pos, gift_col, gift_flag = [], [], []
        trail_pos, trail_col = [], []
        for g in self.hero_gifts:
            p = santa.rot_y(g["pts"] * gift_scale, g["spin"]) + g["center"]
            bright = 1.0 + 0.45 * hl_ease
            gift_pos.append(p)
            gift_col.append(np.clip(g["col"] * bright, 0, 255))
            gift_flag.append(np.ones(len(p), dtype=bool))

            if hl_p > 0.02 or g["center"][1] < 0.35:
                n_tr = 36
                tr = np.zeros((n_tr, 3), float)
                tr[:, 0] = g["center"][0] + rng.normal(0.0, 0.08 * gift_scale, n_tr)
                tr[:, 1] = g["center"][1] + rng.uniform(0.08, 0.85, n_tr)
                tr[:, 2] = g["center"][2] + rng.normal(0.0, 0.08, n_tr)
                trail_pos.append(tr)
                trail_col.append(np.tile(santa.GOLD, (n_tr, 1)))
                gift_flag.append(np.ones(n_tr, dtype=bool))

        base_pos = [m_pos, f_pos, s_pos, d_pos, self.sparkles[:, :3], self.code_rain[:, :3]] + fw_pos + stream_pos
        base_col = [moon_col, forest_col, self.sleigh.col[s_mask], self.deer.col[d_mask], self.sparkles[:, 3:6], self.code_rain[:, 3:6]] + fw_col + stream_col
        base_flag = [np.zeros(len(arr), dtype=bool) for arr in base_pos]

        all_pos = base_pos + gift_pos + trail_pos
        all_col = base_col + gift_col + trail_col
        all_hl = base_flag + gift_flag

        pos = np.concatenate(all_pos)
        col = np.concatenate(all_col)
        is_hl = np.concatenate(all_hl)

        if hl_ease > 0.01:
            col[~is_hl] *= (1.0 - 0.52 * hl_ease)

        x, y, z = project_sky(pos, yaw, cam_y=cam_y, cam_dist=cam_dist)
        order = np.argsort(z)
        x, y, z, col, is_hl = x[order], y[order], z[order], col[order], is_hl[order]

        cx, cy = (x // CW).astype(np.int32), (y // CH).astype(np.int32)
        ok = (cx >= 0) & (cx < COLS) & (cy >= 0) & (cy < ROWS)
        z, cell, col, is_hl = z[ok], (cy * COLS + cx)[ok], col[ok], is_hl[ok]

        shade = np.clip(0.55 + 0.45 * (z + 2.0) / 3.5, 0.55, 1.0)
        gid = np.full((ROWS, COLS), G_IDX[" "], np.int32)
        grid_col = np.zeros((ROWS, COLS, 3), np.float32)
        emit = np.zeros((ROWS, COLS, 3), np.float32)

        flat_col = grid_col.reshape(-1, 3)
        flat_gid = gid.reshape(-1)
        flat_emit = emit.reshape(-1, 3)

        glyph_choices = np.array([G_IDX[c] for c in "01#$*+=@"], dtype=np.int32)
        flat_gid[cell] = glyph_choices[order[ok] % len(glyph_choices)]
        c_norm = np.clip(col * shade[:, None] / 255.0, 0.0, 1.0)
        flat_col[cell] = c_norm

        hl_amt = (0.35 + 1.15 * hl_ease) * is_hl[:, None].astype(np.float32)
        flat_emit[cell] = c_norm * hl_amt

        sx, sy, _ = project_sky(stars, 0.0, cam_y=0.0)
        sy = (sy + hl_ease * 300.0) % H_SRC
        sxi, syi = (sx // CW).astype(np.int32), (sy // CH).astype(np.int32)
        sm = (sxi >= 0) & (sxi < COLS) & (syi >= 0) & (syi < ROWS) & (gid[np.clip(syi, 0, ROWS - 1), np.clip(sxi, 0, COLS - 1)] == G_IDX[" "])
        tw = (0.45 + 0.45 * np.sin(t * 3.5 + np.arange(len(stars))))[sm]
        grid_col[syi[sm], sxi[sm]] = tw[:, None] * np.array([0.85, 0.90, 1.0], np.float32)
        gid[syi[sm], sxi[sm]] = G_IDX["|"] if hl_ease > 0.35 else G_IDX["."]

        greeting_fade = max(0.0, 1.0 - hl_ease * 1.8)
        _draw_ascii_greeting(grid_col, gid, emit, t, greeting_fade)

        bloom = blur2d(emit, passes=4)
        lit = np.clip(grid_col + bloom * (0.65 + 0.75 * hl_ease), 0.0, 1.0)
        return lit, gid


# ------------------------------------------------------- cozy room (Act 3) --
CX_TREE = 34.0
TIERS = [
    (15, 31, 8.5),
    (27, 46, 13.8),
    (41, 63, 18.8),
    (56, 81, 23.5),
]
LIGHT_PALETTE = [
    (1.00, 0.22, 0.22),
    (1.00, 0.85, 0.25),
    (0.25, 0.90, 0.40),
    (0.30, 0.68, 1.00),
    (1.00, 0.48, 0.80),
]
WIB = timezone(timedelta(hours=7))
DIGIT_3X5 = {
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###", "..#", "###", "#..", "###"],
    "3": ["###", "..#", "###", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "###", "..#", "###"],
    "6": ["###", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", "..#", "..#", "..#"],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "###"],
}
CLOCK_ORIGIN = (89, 70)
CLOCK_DIGIT_OFFSETS = (0, 4, 10, 14)
CLOCK_COLON_CELLS = np.array([(71, 97), (73, 97)], dtype=np.int32)
DIGIT_CELLS = {
    d: np.array([(ry, rx) for ry, row in enumerate(rows) for rx, ch in enumerate(row) if ch == "#"], dtype=np.int32)
    for d, rows in DIGIT_3X5.items()
}
GIFT_TARGETS = [
    (8, 77, 17, 85, (0.78, 0.14, 0.16), (0.95, 0.80, 0.25), 0.25),
    (19, 80, 31, 88, (0.14, 0.24, 0.58), (0.92, 0.92, 0.96), 0.55),
    (32, 82, 41, 89, (0.16, 0.56, 0.24), (0.88, 0.18, 0.18), 0.85),
    (42, 80, 53, 88, (0.86, 0.64, 0.16), (0.82, 0.14, 0.16), 1.15),
    (54, 77, 63, 85, (0.54, 0.22, 0.64), (0.95, 0.80, 0.25), 1.45),
]


class RoomScene:
    def __init__(self):
        self.col = np.zeros((ROWS, COLS, 3), np.float32)
        self.gid = np.full((ROWS, COLS), G_IDX[" "], np.int32)
        self.emit = np.zeros((ROWS, COLS, 3), np.float32)

        self._build_room()
        self._build_window_static()
        self._build_tv_and_clock_static()
        self._build_fireplace_static()
        self._build_tree()
        self._build_rug_and_cat_base()
        self._build_string_lights()

        self.win_snow = self._init_win_snow(105)
        self.embers = []
        self.land_sparks = []
        self.landed_flags = [False] * len(GIFT_TARGETS)

    def reset_gifts(self):
        self.land_sparks.clear()
        self.landed_flags = [False] * len(GIFT_TARGETS)

    def put(self, mask, color, ch=None, emit=None):
        if not np.any(mask):
            return
        c = np.asarray(color, np.float32)
        self.col[mask] = c if c.ndim == 1 else c[mask]
        if ch is not None:
            self.gid[mask] = G_IDX[ch] if isinstance(ch, str) else ch[mask]
        if emit is not None:
            e = np.asarray(emit, np.float32)
            self.emit[mask] = e if e.ndim == 1 else e[mask]

    def _build_room(self):
        wall = YY < 81
        plank = ((XX.astype(np.int32) % 8) == 0).astype(np.float32)
        shade = 0.85 + 0.15 * HASH - 0.25 * plank
        wall_col = np.stack([0.19 * shade, 0.12 * shade, 0.08 * shade], axis=-1)
        gids = np.where(plank > 0.5, G_IDX["|"], np.where(HASH > 0.65, G_IDX[":"], G_IDX["."]))
        self.put(wall, wall_col, gids)

        self.put(rect(0, 79, COLS - 1, 80), (0.23, 0.14, 0.09), "-")

        floor = YY >= 81
        plank_h = ((YY.astype(np.int32) % 4) == 0).astype(np.float32)
        joint = (((XX.astype(np.int32) + (YY.astype(np.int32) // 4) * 13) % 28) == 0).astype(np.float32)
        fshade = 0.85 + 0.2 * HASH - 0.28 * np.maximum(plank_h, joint)
        fl_col = np.stack([0.22 * fshade, 0.13 * fshade, 0.07 * fshade], axis=-1)
        fgid = np.where(plank_h > 0.5, G_IDX["-"], np.where(HASH > 0.5, G_IDX["="], G_IDX["."]))
        self.put(floor, fl_col, fgid)

    def _build_window_static(self):
        self.win_box = rect(77, 10, 117, 48)
        grad = np.clip((YY - 10.0) / 38.0, 0.0, 1.0)
        sky_col = np.stack([0.04 + 0.06 * grad, 0.07 + 0.10 * grad, 0.18 + 0.18 * grad], axis=-1)
        self.put(self.win_box, sky_col, ".")

        star_m = self.win_box & (YY < 34) & (HASH > 0.962)
        self.win_stars = np.argwhere(star_m)
        self.put(star_m, (0.85, 0.90, 1.0), "*", emit=(0.35, 0.40, 0.60))

        moon = oval(108.5, 17.5, 3.6, 2.8) & self.win_box
        self.put(moon, (1.0, 0.98, 0.85), "@", emit=(0.85, 0.85, 0.70))

        hill_y = 40.5 + 2.0 * np.sin((XX - 77) * 0.20)
        hills = self.win_box & (YY >= hill_y)
        self.put(hills, (0.72, 0.80, 0.96), "#", emit=(0.12, 0.16, 0.25))

        for px, py, pw in [(97, 42, 2.8), (103, 41, 3.4), (112, 40, 3.2)]:
            pine = self.win_box & (YY >= py - 6) & (YY <= py) & (np.abs(XX - px) <= (YY - (py - 6)) * pw / 6.0)
            self.put(pine, (0.08, 0.14, 0.22), "^")

        cott = rect(81, 37, 89, 42) & self.win_box
        roof = self.win_box & (YY >= 33) & (YY <= 37) & (np.abs(XX - 85.0) <= (YY - 32.5) * 1.2)
        self.put(cott, (0.28, 0.20, 0.18), "#")
        self.put(roof, (0.88, 0.92, 1.0), "^", emit=(0.1, 0.12, 0.2))
        self.put(rect(84, 39, 86, 40), (1.0, 0.82, 0.35), "#", emit=(0.95, 0.72, 0.20))

        self.win_frame = (
            (rect(76, 9, 118, 49) & ~self.win_box)
            | rect(97, 10, 97, 48)
            | rect(77, 29, 117, 29)
        )
        self.put(self.win_frame, (0.34, 0.21, 0.12), "#")
        self.put(rect(73, 49, 121, 50), (0.38, 0.24, 0.14), "=")

        for cx0, cx1 in [(70, 78), (116, 124)]:
            curt = rect(cx0, 8, cx1, 50)
            fold = 0.65 + 0.35 * np.sin((XX - cx0) * 1.5)
            c_col = np.stack([0.62 * fold, 0.08 * fold, 0.10 * fold], axis=-1)
            self.put(curt, c_col, np.where(fold > 0.72, G_IDX["#"], G_IDX["|"]))
        self.put(rect(69, 7, 125, 7), (0.55, 0.40, 0.22), "-")

    def _build_tv_and_clock_static(self):
        ant = segment((96, 54), (86, 42), 0.55) | segment((98, 54), (108, 42), 0.55)
        self.put(ant, (0.45, 0.47, 0.52), "|")
        self.put(rect(86, 42, 86, 42) | rect(108, 42, 108, 42), (0.85, 0.88, 0.92), "*")
        self.put(rect(93, 53, 101, 54), (0.28, 0.25, 0.25), "=")

        # Retro CRT TV cabinet (x: 81..114, y: 54..68)
        self.put(rect(81, 54, 114, 68), (0.42, 0.30, 0.20), "#")
        self.put(rect(82, 55, 113, 67), (0.56, 0.44, 0.32), "#")
        grille = rect(108, 56, 112, 62) & ((YY.astype(np.int32) % 2) == 0)
        self.put(grille, (0.20, 0.16, 0.14), "=")
        self.put(rect(108, 64, 109, 64) | rect(111, 64, 112, 64), (0.75, 0.72, 0.65), "0")
        self.tv_screen = rect(83, 56, 106, 66)

        # TV console & digital clock (realtime WIB HH:MM) under TV (y: 69..81)
        self.put(rect(78, 69, 117, 81), (0.22, 0.14, 0.09), "#")
        self.put(rect(87, 69, 108, 75), (0.07, 0.06, 0.06), " ")

        self.put(rect(80, 76, 115, 79), (0.09, 0.06, 0.05), ".")
        tape_cols = [
            (0.75, 0.22, 0.22), (0.25, 0.55, 0.78), (0.85, 0.68, 0.22),
            (0.28, 0.68, 0.35), (0.65, 0.32, 0.72), (0.85, 0.42, 0.20),
            (0.30, 0.72, 0.68), (0.78, 0.26, 0.48), (0.82, 0.80, 0.35),
        ]
        for i, tc in enumerate(tape_cols):
            tx = 81 + i * 3 + (i // 3)
            self.put(rect(tx, 76, tx + 1, 79), tc, "|")
        self.put(rect(79, 81, 82, 83) | rect(113, 81, 116, 83), (0.18, 0.11, 0.07), "#")

    def _build_fireplace_static(self):
        wreath_ring = oval(158, 30, 11.5, 8.5) & ~oval(158, 30, 6.2, 4.4)
        wshade = 0.65 + 0.35 * HASH
        wcol = np.stack([0.08 * wshade, 0.42 * wshade, 0.14 * wshade], axis=-1)
        self.put(wreath_ring, wcol, np.where(HASH > 0.5, G_IDX["*"], G_IDX["#"]))
        berries = wreath_ring & (HASH > 0.91)
        self.put(berries, (0.90, 0.15, 0.15), "0", emit=(0.25, 0.04, 0.04))
        bow = oval(158, 38, 3.6, 1.8) | segment((158, 38), (154, 42), 0.75) | segment((158, 38), (162, 42), 0.75)
        self.put(bow, (0.85, 0.12, 0.14), "#")

        for cx in (139, 177):
            self.put(rect(cx - 1, 45, cx + 1, 49), (0.92, 0.88, 0.76), "#")
            self.put(rect(cx - 1, 49, cx + 1, 50), (0.65, 0.50, 0.22), "=")

        fp = rect(133, 54, 183, 83)
        row_i = (YY - 54).astype(np.int32) // 3
        mortar = (((YY - 54).astype(np.int32) % 3) == 0) | (((XX.astype(np.int32) + row_i * 4) % 8) == 0)
        bshade = 0.75 + 0.25 * HASH
        bcol = np.where(
            mortar[..., None],
            np.array([0.22, 0.16, 0.14], np.float32),
            np.stack([0.48 * bshade, 0.20 * bshade, 0.14 * bshade], axis=-1),
        )
        self.put(fp, bcol, np.where(mortar, G_IDX["."], G_IDX["#"]))

        self.firebox = (rect(144, 64, 172, 82) | oval(158, 64, 14.0, 5.5)) & (YY <= 82)
        self.put(self.firebox, (0.04, 0.02, 0.02), " ")
        self.put(rect(147, 79, 169, 81), (0.24, 0.10, 0.05), "=", emit=(0.35, 0.10, 0.02))

        self.put(rect(130, 51, 186, 53), (0.36, 0.21, 0.12), "#")
        self.put(rect(130, 83, 186, 85), (0.34, 0.23, 0.18), "=")
        self.put(rect(178, 80, 180, 82), (0.85, 0.18, 0.18), "#")

        garland_y = 54.0 + 1.4 * np.abs(np.sin((XX - 133) * 0.26))
        garland = (XX >= 134) & (XX <= 182) & (YY >= 53.5) & (YY <= garland_y + 1.1)
        self.put(garland, (0.10, 0.44, 0.16), "*")
        stockings = [(144, (0.85, 0.15, 0.16)), (158, (0.15, 0.56, 0.22)), (172, (0.85, 0.15, 0.16))]
        for sx, scol in stockings:
            self.put(rect(sx - 2, 55, sx + 2, 56), (0.94, 0.94, 0.92), "#")
            self.put(rect(sx - 2, 57, sx + 1, 61) | rect(sx - 2, 60, sx + 3, 62), scol, "#")

    def _build_tree(self):
        self.put(rect(31, 79, 37, 84), (0.30, 0.18, 0.10), "#")
        self.put(oval(CX_TREE, 85, 22.5, 3.6), (0.86, 0.84, 0.80), "*")
        self.put(oval(CX_TREE, 84.5, 20.0, 2.7), (0.62, 0.10, 0.12), ".")

        tree_mask = np.zeros((ROWS, COLS), dtype=bool)
        for top, bot, hw in TIERS:
            f = (YY - top) / max(1, (bot - top))
            step = ((YY - top) % 4) / 3.0
            half = hw * (0.32 + 0.68 * f) * (0.82 + 0.18 * step) + 1.2 * (HASH - 0.5)
            m = (YY >= top) & (YY <= bot) & (np.abs(XX - CX_TREE) <= half)
            tree_mask |= m
            shade = 0.55 + 0.45 * HASH + 0.15 * (1.0 - np.abs(XX - CX_TREE) / (hw + 1.0))
            tcol = np.stack([0.05 * shade, 0.34 * shade, 0.11 * shade], axis=-1)
            tgid = np.where(HASH > 0.65, G_IDX["*"], np.where(HASH > 0.3, G_IDX["#"], G_IDX["^"]))
            self.put(m, tcol, tgid)

        garland_m = np.zeros((ROWS, COLS), dtype=bool)
        for top, bot, hw in TIERS:
            gy = top + (bot - top) * 0.58 + 2.3 * np.sin((XX - CX_TREE) * 0.22 + top)
            garland_m |= tree_mask & (np.abs(YY - gy) <= 0.65)
        self.put(garland_m, (0.95, 0.82, 0.38), "0", emit=(0.35, 0.26, 0.08))

        cand = np.argwhere(tree_mask & ~garland_m & (YY > 17))
        pick = rng.choice(len(cand), size=min(108, len(cand)), replace=False)
        self.tree_lights = cand[pick]

        star_c = oval(CX_TREE, 11.5, 2.6, 2.1)
        star_rays = segment((CX_TREE, 7.5), (CX_TREE, 15.5), 0.75) | segment((CX_TREE - 5.0, 11.5), (CX_TREE + 5.0, 11.5), 0.75)
        self.star_mask = star_c | star_rays
        self.put(self.star_mask, (1.0, 0.92, 0.30), "*", emit=(1.2, 1.0, 0.25))

    def _build_rug_and_cat_base(self):
        rx, ry = 114.0, 92.5
        d = ((XX - rx) / 39.0) ** 2 + ((YY - ry) / 7.2) ** 2
        outer = (d <= 1.0) & (d > 0.58)
        mid = (d <= 0.58) & (d > 0.34)
        inner = d <= 0.34
        self.put(outer, (0.54, 0.11, 0.12), "#")
        dots = outer & (((XX.astype(np.int32) + YY.astype(np.int32) * 2) % 8) == 0)
        self.put(dots, (0.88, 0.78, 0.56), "0")
        self.put(mid, (0.76, 0.68, 0.54), "~")
        self.put(inner, (0.10, 0.16, 0.30), "#")

        cat_body = oval(137.5, 86.0, 10.5, 2.8) | oval(128.0, 83.8, 3.8, 2.2)
        ears = rect(125, 81, 126, 82) | rect(129, 81, 130, 82)
        cat_all = cat_body | ears
        stripes = cat_all & ((XX.astype(np.int32) % 3) == 0) & (XX > 130)
        self.put(oval(137.5, 88.8, 11.0, 0.8), (0.12, 0.05, 0.03), "-")
        self.put(cat_all, (0.86, 0.44, 0.14), "#")
        self.put(stripes, (0.48, 0.20, 0.05), "=")

    def _build_string_lights(self):
        wire_y = 2.0 + 2.0 * np.abs(np.sin(XX * 0.13))
        wire = (YY >= wire_y - 0.4) & (YY <= wire_y + 0.4)
        self.put(wire, (0.10, 0.30, 0.12), "-")
        self.string_bulbs = [(int(round(2.0 + 2.0 * abs(math.sin(x * 0.13)))) + 1, x) for x in range(3, COLS - 2, 6)]

    def _init_win_snow(self, n):
        return np.stack([
            rng.uniform(77, 117, n),
            rng.uniform(10, 48, n),
            rng.uniform(4.2, 9.8, n),
            rng.uniform(0, 6.28, n),
        ], axis=1)

    def step(self, dt, t, room_t):
        self.win_snow[:, 1] += self.win_snow[:, 2] * dt
        self.win_snow[:, 0] += np.sin(t * 1.4 + self.win_snow[:, 3]) * 2.2 * dt
        wrap = self.win_snow[:, 1] > 48.0
        self.win_snow[wrap, 1] = 10.0
        self.win_snow[wrap, 0] = rng.uniform(77, 117, wrap.sum())

        if rng.random() < 0.38:
            self.embers.append([rng.uniform(148, 168), 78.0, rng.uniform(-2.0, 2.0), rng.uniform(-10, -5), rng.uniform(0.6, 1.4)])

        new_embers = []
        for e in self.embers:
            e[0] += e[2] * dt + math.sin(t * 7 + e[1]) * 1.2 * dt
            e[1] += e[3] * dt
            e[4] -= dt
            if e[4] > 0 and e[1] >= 61:
                new_embers.append(e)
        self.embers = new_embers

        new_sp = []
        for s in self.land_sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[3] += 14.0 * dt
            s[4] -= dt
            if s[4] > 0:
                new_sp.append(s)
        self.land_sparks = new_sp

        if room_t >= 0.0:
            for idx, (x0, y0, x1, y1, _, _, delay) in enumerate(GIFT_TARGETS):
                land_t = delay + 1.35
                if not self.landed_flags[idx] and room_t >= land_t:
                    self.landed_flags[idx] = True
                    cx, cy = (x0 + x1) * 0.5, y0
                    for _ in range(18):
                        self.land_sparks.append([
                            cx + rng.uniform(-3.5, 3.5), cy,
                            rng.uniform(-10, 10), rng.uniform(-14, -4),
                            rng.uniform(0.5, 1.1),
                        ])

    def render(self, t, room_t):
        col = self.col.copy()
        gid = self.gid.copy()
        emit = self.emit.copy()

        # 1) Window snow
        sx = np.rint(self.win_snow[:, 0]).astype(np.int32)
        sy = np.rint(self.win_snow[:, 1]).astype(np.int32)
        ok = (sx >= 77) & (sx <= 117) & (sy >= 10) & (sy <= 48) & ~self.win_frame[np.clip(sy, 0, ROWS - 1), np.clip(sx, 0, COLS - 1)]
        sx, sy = sx[ok], sy[ok]
        col[sy, sx] = (0.92, 0.96, 1.0)
        gid[sy, sx] = G_IDX["*"]
        emit[sy, sx] = (0.28, 0.34, 0.45)

        for idx, (sy0, sx0) in enumerate(self.win_stars):
            tw = 0.55 + 0.45 * math.sin(t * 2.5 + idx * 1.7)
            col[sy0, sx0] = (0.85 * tw, 0.90 * tw, 1.0 * tw)

        # 2) Colorful twinkling tree & string lights
        for i, (ly, lx) in enumerate(self.tree_lights):
            br = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 3.6 + i * 1.37))
            c = LIGHT_PALETTE[i % len(LIGHT_PALETTE)]
            col[ly, lx] = (c[0] * br, c[1] * br, c[2] * br)
            gid[ly, lx] = G_IDX["*"] if br > 0.7 else G_IDX["0"]
            emit[ly, lx] = (c[0] * br * 0.95, c[1] * br * 0.95, c[2] * br * 0.95)

        for i, (by, bx) in enumerate(self.string_bulbs):
            if 0 <= by < ROWS and 0 <= bx < COLS:
                br = 0.5 + 0.5 * math.sin(t * 3.0 + i * 1.1)
                c = LIGHT_PALETTE[i % len(LIGHT_PALETTE)]
                col[by, bx] = (c[0] * br, c[1] * br, c[2] * br)
                gid[by, bx] = G_IDX["0"]
                emit[by, bx] = (c[0] * br * 0.85, c[1] * br * 0.85, c[2] * br * 0.85)

        spulse = 0.9 + 0.2 * math.sin(t * 3.0)
        emit[self.star_mask] = (1.15 * spulse, 0.95 * spulse, 0.25 * spulse)

        # 3) Candles
        for i, cx in enumerate((139, 177)):
            fl = 0.8 + 0.25 * math.sin(t * 11.0 + i * 2.4)
            col[43:45, cx] = (1.0, 0.88 * fl, 0.35 * fl)
            gid[43, cx], gid[44, cx] = G_IDX["^"], G_IDX["*"]
            emit[43:45, cx] = (1.3 * fl, 0.85 * fl, 0.20 * fl)

        # 4) Fireplace flames & embers
        flame_lvl = 0.82 + 0.14 * math.sin(t * 6.3) + 0.08 * math.cos(t * 11.1)
        fb_y, fb_x = np.nonzero(self.firebox)
        dx_f = (fb_x - 158.0) / 12.5
        dy_f = (81.0 - fb_y) / 17.0
        n1 = np.sin(fb_x * 0.60 + t * 7.5) * 0.25 + np.cos(fb_y * 0.55 + t * 10.2) * 0.25
        heat = 1.12 - (dx_f * dx_f * 1.15 + np.clip(dy_f, 0, 1.5) * (0.95 / flame_lvl)) + n1 * 0.45
        hot = heat > 0.18
        fy, fx, hval = fb_y[hot], fb_x[hot], np.clip(heat[hot], 0.0, 1.3)
        r_f = np.clip(hval * 1.4, 0.0, 1.0)
        g_f = np.clip((hval - 0.25) * 1.15, 0.0, 1.0)
        b_f = np.clip((hval - 0.72) * 1.2, 0.0, 1.0)
        col[fy, fx] = np.stack([r_f, g_f, b_f], axis=-1)
        gid[fy, fx] = np.where(hval > 0.75, G_IDX["@"], np.where(hval > 0.45, G_IDX["#"], G_IDX["^"]))
        emit[fy, fx] = np.stack([r_f * 1.35, g_f * 1.1, b_f * 0.6], axis=-1)

        for ex, ey, _, _, life in self.embers:
            ix, iy = int(round(ex)), int(round(ey))
            if 61 <= iy <= 81 and 144 <= ix <= 172:
                br = min(1.0, life * 1.2)
                col[iy, ix] = (1.0 * br, 0.75 * br, 0.25 * br)
                gid[iy, ix] = G_IDX["*"]
                emit[iy, ix] = (1.2 * br, 0.6 * br, 0.1 * br)

        # 5) TV Screen
        sy_tv, sx_tv = np.nonzero(self.tv_screen)
        scan = ((sy_tv - 56) % 3) == 0
        cx_d = np.abs(sx_tv - 94.5) / 11.5
        cy_d = np.abs(sy_tv - 61.0) / 5.0
        core = (cx_d < 0.22) & (cy_d < 0.30)
        flick = 0.94 + 0.06 * math.sin(t * 14.0)
        tv_c = np.where(
            core[:, None],
            np.array([1.0, 0.96, 0.78], np.float32),
            np.where(scan[:, None], np.array([0.96, 0.48, 0.12], np.float32), np.array([0.85, 0.16, 0.12], np.float32)),
        ) * flick
        col[sy_tv, sx_tv] = tv_c
        gid[sy_tv, sx_tv] = np.where(core, G_IDX["@"], np.where(scan, G_IDX["="], G_IDX["-"]))
        emit[sy_tv, sx_tv] = tv_c * 0.95
        col[66, 110], gid[66, 110], emit[66, 110] = (0.2, 0.95, 0.3), G_IDX["0"], (0.2, 0.9, 0.2)

        # 6) Digital clock under TV — realtime Indonesian time (WIB / UTC+7)
        now = datetime.now(WIB)
        ox, oy = CLOCK_ORIGIN
        for dx, ch in zip(CLOCK_DIGIT_OFFSETS, f"{now.hour:02d}{now.minute:02d}"):
            pts = DIGIT_CELLS[ch]
            cy_c, cx_c = oy + pts[:, 0], ox + dx + pts[:, 1]
            col[cy_c, cx_c] = (1.0, 0.28, 0.18)
            gid[cy_c, cx_c] = G_IDX["#"]
            emit[cy_c, cx_c] = (0.95, 0.22, 0.12)
        colon_br = 1.0 if now.microsecond < 500_000 else 0.14
        col[CLOCK_COLON_CELLS[:, 0], CLOCK_COLON_CELLS[:, 1]] = (1.0 * colon_br, 0.28 * colon_br, 0.18 * colon_br)
        gid[CLOCK_COLON_CELLS[:, 0], CLOCK_COLON_CELLS[:, 1]] = G_IDX["#"]
        emit[CLOCK_COLON_CELLS[:, 0], CLOCK_COLON_CELLS[:, 1]] = (0.95 * colon_br, 0.22 * colon_br, 0.12 * colon_br)

        # 7) Cat blinking & gently wagging tail
        blink = (t % 4.5) > 4.25
        eye_ch = G_IDX["-"] if blink else G_IDX["0"]
        eye_c = (0.15, 0.06, 0.02) if blink else (0.95, 0.85, 0.25)
        col[84, 126], col[84, 129] = eye_c, eye_c
        gid[84, 126], gid[84, 129] = eye_ch, eye_ch

        sway_x = 1.9 * math.sin(t * 2.2)
        sway_y = 1.6 * math.cos(t * 2.2)
        mid_pt = (149.2 + 0.4 * sway_x, 86.5 + 0.4 * sway_y)
        tip_pt = (151.0 + sway_x, 84.0 + sway_y)
        tail_m = segment((147.0, 86.5), mid_pt, 0.72) | segment(mid_pt, tip_pt, 0.68)
        col[tail_m] = (0.86, 0.44, 0.14)
        gid[tail_m] = G_IDX["#"]
        tip_m = oval(tip_pt[0], tip_pt[1], 0.85, 0.85)
        col[tip_m] = (0.52, 0.22, 0.06)
        gid[tip_m] = G_IDX["*"]

        # 8) Falling & landed gifts under Christmas tree (highlighted during descent!)
        for x0, y0, x1, y1, bcol, rcol, delay in GIFT_TARGETS:
            fall_t = room_t - delay
            if fall_t < 0.0:
                continue
            dur = 1.35
            p = min(1.0, fall_t / dur)
            if p < 1.0:
                dy = -(1.0 - p * p) * 86.0
                hl_glow = 1.25
            else:
                after = fall_t - dur
                bounce = math.exp(-after * 5.0) * abs(math.sin(after * 12.0)) * 2.2 if after < 0.8 else 0.0
                dy = -bounce
                hl_glow = 0.20 + 0.85 * max(0.0, 1.0 - after / 1.4)

            iy0, iy1 = y0 + dy, y1 + dy
            box = rect(x0, iy0, x1, iy1)
            if np.any(box):
                mx, my = (x0 + x1) // 2, (iy0 + iy1) * 0.5
                rib = box & ((XX == mx) | (np.abs(YY - my) <= 0.5))
                col[box] = bcol
                gid[box] = G_IDX["#"]
                emit[box] = (bcol[0] * hl_glow * 0.75, bcol[1] * hl_glow * 0.75, bcol[2] * hl_glow * 0.75)
                col[rib] = rcol
                gid[rib] = G_IDX["+"]
                emit[rib] = (rcol[0] * hl_glow, rcol[1] * hl_glow, rcol[2] * hl_glow)

            by = int(round(iy0 - 1))
            if 0 <= by < ROWS:
                mx = (x0 + x1) // 2
                bow = rect(mx - 1, by, mx + 1, by)
                col[bow] = rcol
                gid[bow] = G_IDX["*"]
                emit[bow] = (rcol[0] * hl_glow, rcol[1] * hl_glow, rcol[2] * hl_glow)

            if p < 1.0:
                mx = (x0 + x1) // 2
                for k in range(1, 9):
                    ty = int(round(iy0 - k * 2.2))
                    tx = int(round(mx + math.sin(t * 9 + k) * 1.5))
                    if 0 <= ty < ROWS and 0 <= tx < COLS:
                        br = 1.0 - k / 9.0
                        col[ty, tx] = (1.0 * br, 0.86 * br, 0.30 * br)
                        gid[ty, tx] = G_IDX["*"]
                        emit[ty, tx] = (1.2 * br, 0.95 * br, 0.25 * br)

        for sx0, sy0, _, _, life in self.land_sparks:
            ix, iy = int(round(sx0)), int(round(sy0))
            if 0 <= iy < ROWS and 0 <= ix < COLS:
                br = min(1.0, life * 1.2)
                col[iy, ix] = (1.0 * br, 0.90 * br, 0.35 * br)
                gid[iy, ix] = G_IDX["*"]
                emit[iy, ix] = (1.3 * br, 1.0 * br, 0.3 * br)

        bloom_tight = blur2d(emit, passes=2)
        bloom_wide = blur2d(emit, passes=8)
        lit = col * (0.85 + 0.55 * bloom_wide) + bloom_tight * 0.42 + bloom_wide * 0.22

        vx = (XX - COLS * 0.5) / (COLS * 0.55)
        vy = (YY - ROWS * 0.5) / (ROWS * 0.58)
        vig = np.clip(1.08 - 0.26 * (vx * vx + vy * vy), 0.55, 1.0)
        lit = np.clip(lit * vig[..., None], 0.0, 1.0)
        return lit, gid, flame_lvl


def to_pixels(lit, gid):
    rgb_cell = (np.clip(lit, 0.0, 1.0) * 255.0).astype(np.uint8)
    mask = GL[gid].transpose(0, 2, 1, 3).reshape(H_SRC, W_SRC)
    px = np.repeat(np.repeat(rgb_cell, CH, 0), CW, 1)
    mul = np.where(mask, 256, 128).astype(np.uint16)
    return ((px.astype(np.uint16) * mul[..., None]) >> 8).astype(np.uint8)


def main():
    import tkinter as tk

    sky = SkyAct()
    room = RoomScene()

    root = tk.Tk()
    root.title("Santa -> Christmas Tree")
    root.configure(bg="black")
    root.state("zoomed")

    canvas = tk.Canvas(root, bg="black", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    src_photo = tk.PhotoImage(width=W_SRC, height=H_SRC)
    dst_photo = tk.PhotoImage(width=W_SRC * 2, height=H_SRC * 2)
    img_item = canvas.create_image(0, 0, image=src_photo, anchor="center")

    hud_top = canvas.create_text(10, 10, anchor="ne", fill="#d8cfc0", font=("Consolas", 11), text="t 00.00s")
    hud_bot = canvas.create_text(14, 10, anchor="sw", fill="#d8cfc0", font=("Consolas", 11), text="")

    state = {"t": 0.0, "paused": False, "last": time.time(), "fs": False, "zoom2": True, "cw": W_SRC, "ch": H_SRC}

    def on_resize(e):
        if e.widget is not canvas:
            return
        cw, ch = max(1, e.width), max(1, e.height)
        state["cw"], state["ch"] = cw, ch
        use_2x = cw >= int(W_SRC * 1.45) and ch >= int(H_SRC * 1.45)
        state["zoom2"] = use_2x
        canvas.coords(img_item, cw // 2, ch // 2)
        canvas.itemconfigure(img_item, image=dst_photo if use_2x else src_photo)
        canvas.coords(hud_top, cw - 14, 12)
        canvas.coords(hud_bot, 14, ch - 12)

    def on_key(e):
        k = e.keysym.lower()
        if e.keysym == "Escape":
            if state["fs"]:
                state["fs"] = False
                root.attributes("-fullscreen", False)
            else:
                root.destroy()
        elif e.keysym == "F11":
            state["fs"] = not state["fs"]
            root.attributes("-fullscreen", state["fs"])
        elif e.keysym == "space":
            state["paused"] = not state["paused"]
        elif k == "r":
            state["t"] = 0.0
            sky.reset()
            room.reset_gifts()

    canvas.bind("<Configure>", on_resize)
    root.bind("<Key>", on_key)

    def frame():
        start = time.time()
        dt, state["last"] = min(0.1, start - state["last"]), start
        if not state["paused"]:
            state["t"] += dt

        t = state["t"]
        fade_start = ACT2_END - 1.1
        room_t = t - fade_start

        if t <= ACT2_END:
            if not state["paused"]:
                sky.step(dt, t)
            lit_sky, gid_sky = sky.render(t)

        if t >= fade_start:
            if not state["paused"]:
                room.step(dt, t, room_t)
            lit_room, gid_room, flame_lvl = room.render(t, room_t)
        else:
            flame_lvl = 0.0

        if t < fade_start:
            lit, gid = lit_sky, gid_sky
        elif t <= ACT2_END:
            a = (t - fade_start) / (ACT2_END - fade_start)
            a = a * a * (3.0 - 2.0 * a)
            lit = lit_sky * (1.0 - a) + lit_room * a
            gid = gid_room if a > 0.5 else gid_sky
        else:
            lit, gid = lit_room, gid_room

        if t < 0.5:
            lit = lit * (t / 0.5)

        img = to_pixels(lit, gid)
        src_photo.configure(data=b"P6 %d %d 255\n" % (W_SRC, H_SRC) + img.tobytes())
        if state["zoom2"]:
            dst_photo.tk.call(dst_photo.name, "copy", src_photo.name, "-zoom", 2, 2)

        canvas.itemconfigure(hud_top, text=f"t {t:05.2f}s")
        if t < fade_start:
            gifts_n = len(sky.stream_gifts) + len(sky.hero_gifts)
            canvas.itemconfigure(hud_bot, text=f"santa flight   gifts {gifts_n}   [SPACE] pause  [R] replay  [F11] fullscreen")
        else:
            canvas.itemconfigure(hud_bot, text=f"lights {len(room.tree_lights)}   flame {flame_lvl:.2f}   flakes {len(room.win_snow)}   [R] replay  [F11] fullscreen")

        root.after(max(1, int(1000 / 30 - (time.time() - start) * 1000)), frame)

    frame()
    root.mainloop()


if __name__ == "__main__":
    main()
