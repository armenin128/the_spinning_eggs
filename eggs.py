#!/usr/bin/env python3
"""
Крутящиеся большие куриные яйца на всю консоль.

Запуск:   python eggs.py
Выход:    Ctrl+C

Параметры:
  --cols N   сколько яиц по горизонтали (по умолчанию подбирается под окно)
  --rows N   сколько яиц по вертикали
  --fps N    ограничение кадров в секунду (по умолчанию 30)
  --clean    без крапинок на скорлупе

Нужен терминал с поддержкой truecolor (Windows Terminal, iTerm2, GNOME Terminal,
Kitty, VS Code и т.п.). Только стандартная библиотека Python 3.
"""
import argparse
import math
import os
import random
import shutil
import sys
import time

BG = (20, 17, 26)

# Цвета скорлупы: белое, кремовое, светло-коричневое, коричневое
PALETTE = [
    (250, 244, 230),
    (240, 219, 186),
    (226, 176, 126),
    (203, 146, 98),
    (255, 250, 240),
    (214, 163, 112),
]

# Яйцо = две половинки эллипсоида с общим экватором:
# тупой низ (b = 0.80) и более вытянутый острый верх (b = 1.12).
A_AX = 0.76
B_TOP = 1.12
B_BOT = 0.80
Y_SPLIT = -0.16          # высота экватора, чтобы центр яйца был в (0, 0, 0)
R_BOUND = 0.96           # радиус описанной окружности
HALVES = ((A_AX, B_TOP, Y_SPLIT, 1), (A_AX, B_BOT, Y_SPLIT, -1))

# Свет: сверху-слева-спереди. Камера смотрит вдоль +z, зритель в -z.
_L = (-0.45, 0.55, -0.70)
_n = math.sqrt(sum(c * c for c in _L))
LX, LY, LZ = (c / _n for c in _L)
_H = (LX, LY, LZ - 1.0)
_n = math.sqrt(sum(c * c for c in _H))
HX, HY, HZ = (c / _n for c in _H)


# ---------- матрицы ----------

def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


# ---------- рендер одного яйца ----------

def render_egg(buf, W, x0, y0, cw, ch, s, R, base, speckles):
    """Рисует одно яйцо в буфер пикселей buf (W пикселей в ширину).
    Трассировка лучей: каждый пиксель - луч вдоль +z, ищем пересечение
    с двумя половинками эллипсоида в локальной системе координат яйца."""
    r0, r1, r2 = R
    r0x, r0y, r0z = r0
    r1x, r1y, r1z = r1
    r2x, r2y, r2z = r2
    dx, dy, dz = r2x, r2y, r2z          # направление луча в локальных координатах

    halves = []
    for a, b, yc, sgn in HALVES:
        ia, ib = 1.0 / a, 1.0 / b
        dpx, dpy, dpz = dx * ia, dy * ib, dz * ia
        halves.append((ia, ib, yc, sgn, dpx, dpy, dpz,
                       dpx * dpx + dpy * dpy + dpz * dpz, ia * ia, ib * ib))

    cx = x0 + cw / 2.0
    cy = y0 + ch / 2.0
    inv_s = 1.0 / s
    sqrt = math.sqrt
    br, bg, bb = base
    rb2 = R_BOUND * R_BOUND

    ymin = max(y0, int(cy - R_BOUND * s) - 1)
    ymax = min(y0 + ch, int(cy + R_BOUND * s) + 2)

    for py in range(ymin, ymax):
        sy = (cy - (py + 0.5)) * inv_s
        t2 = rb2 - sy * sy
        if t2 <= 0.0:
            continue
        half = sqrt(t2) * s
        xa = max(x0, int(cx - half) - 1)
        xb = min(x0 + cw, int(cx + half) + 2)
        bx = sy * r1x - 3.0 * r2x
        by = sy * r1y - 3.0 * r2y
        bz = sy * r1z - 3.0 * r2z
        row = py * W
        for px in range(xa, xb):
            sx = (px + 0.5 - cx) * inv_s
            ox = bx + sx * r0x
            oy = by + sx * r0y
            oz = bz + sx * r0z

            best = 1e18
            bh = None
            for h in halves:
                ia, ib, yc, sgn, dpx, dpy, dpz, A, ia2, ib2 = h
                qx = ox * ia
                qy = (oy - yc) * ib
                qz = oz * ia
                B = qx * dpx + qy * dpy + qz * dpz
                disc = B * B - A * (qx * qx + qy * qy + qz * qz - 1.0)
                if disc < 0.0:
                    continue
                sq = sqrt(disc)
                t = (-B - sq) / A
                if (oy + t * dy - yc) * sgn < 0.0:
                    t = (-B + sq) / A
                    if (oy + t * dy - yc) * sgn < 0.0:
                        continue
                if t < best:
                    best = t
                    bh = h
            if bh is None:
                continue

            ia, ib, yc, sgn, dpx, dpy, dpz, A, ia2, ib2 = bh
            lx = ox + best * dx
            ly = oy + best * dy
            lz = oz + best * dz

            # нормаль: локальная -> мировая
            nx = lx * ia2
            ny = (ly - yc) * ib2
            nz = lz * ia2
            wx = r0x * nx + r0y * ny + r0z * nz
            wy = r1x * nx + r1y * ny + r1z * nz
            wz = r2x * nx + r2y * ny + r2z * nz
            inv_len = 1.0 / sqrt(wx * wx + wy * wy + wz * wz)

            diff = (wx * LX + wy * LY + wz * LZ) * inv_len
            if diff < 0.0:
                diff = 0.0
            sp = (wx * HX + wy * HY + wz * HZ) * inv_len
            sp = sp ** 40 * 0.40 if sp > 0.0 else 0.0
            k = 0.26 + 0.80 * diff

            r, g, b = br * k, bg * k, bb * k
            if speckles:
                hsh = (int((lx + 3.0) * 9.0) * 73856093
                       ^ int((ly + 3.0) * 9.0) * 19349663
                       ^ int((lz + 3.0) * 9.0) * 83492791) & 255
                if hsh < 9:
                    r, g, b = r * 0.66, g * 0.52, b * 0.42
            sp255 = sp * 255.0
            r += sp255
            g += sp255
            b += sp255
            r = 255 if r > 255.0 else int(r)
            g = 255 if g > 255.0 else int(g)
            b = 255 if b > 255.0 else int(b)
            buf[row + px] = (r << 16) | (g << 8) | b


# ---------- сцена ----------

def make_layout(W, H, cols=None, rows=None):
    target = 56   # желаемый размер ячейки в пикселях: яйца получаются большими
    nc = cols or max(1, round(W / target))
    nr = rows or max(1, round(H / target))
    cw, ch = W // nc, H // nr
    return nc, nr, cw, ch


def egg_params(i):
    rnd = random.Random(1000 + i * 77)
    return {
        "base": PALETTE[i % len(PALETTE)],
        "omega": rnd.uniform(0.9, 1.7) * rnd.choice((-1, 1)),   # оборот вокруг вертикали
        "spin": rnd.uniform(0.5, 1.4) * rnd.choice((-1, 1)),    # вращение вокруг своей оси
        "phase": rnd.uniform(0, math.tau),
        "tilt0": rnd.uniform(1.0, 1.35),                        # наклон длинной оси
        "wob": rnd.uniform(0.15, 0.35),
        "wob_w": rnd.uniform(0.5, 1.1),
    }


def render_frame(t, W, H, cols=None, rows=None, speckles=True):
    buf = [(BG[0] << 16) | (BG[1] << 8) | BG[2]] * (W * H)
    nc, nr, cw, ch = make_layout(W, H, cols, rows)
    ox = (W - cw * nc) // 2
    oy = (H - ch * nr) // 2
    s = 0.49 * min(cw, ch)
    for j in range(nr):
        for i in range(nc):
            idx = j * nc + i
            p = egg_params(idx)
            a = p["omega"] * t + p["phase"]
            tilt = p["tilt0"] + p["wob"] * math.sin(p["wob_w"] * t + p["phase"])
            sp = p["spin"] * t
            R = mat_mul(mat_mul(rot_y(a), rot_z(tilt)), rot_y(sp))
            render_egg(buf, W, ox + i * cw, oy + j * ch, cw, ch, s, R, p["base"], speckles)
    return buf


# ---------- вывод в терминал ----------

_code_cache = {}


def _code(top, bot):
    key = (top << 24) | bot
    c = _code_cache.get(key)
    if c is None:
        c = "\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm" % (
            top >> 16, (top >> 8) & 255, top & 255,
            bot >> 16, (bot >> 8) & 255, bot & 255)
        if len(_code_cache) > 200000:
            _code_cache.clear()
        _code_cache[key] = c
    return c


def frame_to_text(buf, W, H):
    """Каждый символ ▀ = два пикселя по вертикали (цвет текста сверху, фона снизу)."""
    lines = []
    for r in range(H // 2):
        top = buf[2 * r * W:(2 * r + 1) * W]
        bot = buf[(2 * r + 1) * W:(2 * r + 2) * W]
        parts = []
        prev = None
        for tp, bt in zip(top, bot):
            key = (tp << 24) | bt
            if key != prev:
                parts.append(_code(tp, bt))
                prev = key
            parts.append("\u2580")
        lines.append("".join(parts))
    return "\x1b[0m\r\n".join(lines) + "\x1b[0m"


def main():
    ap = argparse.ArgumentParser(description="Крутящиеся куриные яйца на всю консоль")
    ap.add_argument("--cols", type=int, default=None, help="яиц по горизонтали")
    ap.add_argument("--rows", type=int, default=None, help="яиц по вертикали")
    ap.add_argument("--fps", type=float, default=30.0, help="максимум кадров в секунду")
    ap.add_argument("--clean", action="store_true", help="без крапинок")
    args = ap.parse_args()

    os.system("")  # включает ANSI-последовательности в консоли Windows
    out = sys.stdout
    out.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")   # альт. экран, без курсора, без автопереноса
    out.flush()
    frame_time = 1.0 / max(1.0, args.fps)
    t0 = time.perf_counter()
    try:
        while True:
            start = time.perf_counter()
            size = shutil.get_terminal_size((80, 24))
            W, H = max(4, size.columns), max(2, size.lines * 2)
            buf = render_frame(start - t0, W, H, args.cols, args.rows, not args.clean)
            out.write("\x1b[H" + frame_to_text(buf, W, H))
            out.flush()
            left = frame_time - (time.perf_counter() - start)
            if left > 0:
                time.sleep(left)
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    main()
