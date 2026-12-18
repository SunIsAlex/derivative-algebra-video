"""Obsidian 3Blue1Brown-style 1080p mathematical animation renderer for 《求导妙解数学题》."""

import functools
import json
import math
import os
import re
import subprocess
import sys
import wave
from PIL import Image, ImageColor, ImageDraw, ImageFont

import math_model as mm
import tex_engine as tex

_LOCAL_NODE_MODS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex_tools", "node_modules")
_FALLBACK_NODE_MODS = os.path.expanduser("~/video/equivalent_source/tex_tools/node_modules")
if os.path.isdir(_LOCAL_NODE_MODS):
    os.environ["NODE_PATH"] = _LOCAL_NODE_MODS + (
        os.pathsep + os.environ["NODE_PATH"] if os.environ.get("NODE_PATH") else ""
    )
elif os.path.isdir(_FALLBACK_NODE_MODS):
    os.environ.setdefault("NODE_PATH", _FALLBACK_NODE_MODS)

# Obsidian 3Blue1Brown dark palette
BG = "#030508"
GRID = "#182332"
SEP = "#20303E"
CARD = "#0A1019"
CARD2 = "#0D1622"
B = "#58C4DD"   # cyan: primary generating function / index / main curve
Y = "#FFDC59"   # gold: highlight / 1st derivative / slope / insight
R = "#FF6B73"   # coral red: 2nd-order / warning / singularity / negative
G = "#82D897"   # mint green: exact match / convergence / integral / double root
P = "#C490FF"   # violet: Taylor / probability / PGF
O = "#FF9F5A"   # warm orange: geometric / comparison track
W = "#F1F5FA"   # crisp white
M = "#96A6BA"   # muted slate

# Right-panel step-by-step LaTeX derivations per chapter (1..10)
FORMS = [
    # 01: Three notebook problems & core uplift principle
    [
        (r"(1)\; S_n = 1 + 2x + 3x^2 + \cdots + n x^{n-1}", B),
        (r"(2)\; S_n = C_n^1 + 2C_n^2 + 3C_n^3 + \cdots + n C_n^n", G),
        (r"(3)\; x^2 + x^{10} = \sum_{k=0}^{10} a_k (x+1)^k", P),
        (r"\frac{d}{dx}\bigl(x^k\bigr) = k\,x^{k-1}\quad(\text{指数}\to\text{系数})", Y),
        (r"\text{数列 / 恒等式} \;\xrightarrow{\text{升维}}\; f(x) \;\xrightarrow{\text{微积分}}\; \text{封闭解}", W),
    ],
    # 02: Notebook #1 — Geometric sum derivative
    [
        (r"G_n(x) = \sum_{k=0}^{n} x^k = \frac{1 - x^{n+1}}{1 - x}\quad(x\neq 1)", B),
        (r"G_n'(x) = \sum_{k=1}^{n} k\,x^{k-1} = S_n(x)", W),
        (r"S_n(x) = \frac{1 - (n+1)x^n + n x^{n+1}}{(1-x)^2}", Y),
        (r"n=6:\;\; S_6(0.5) = 3.75,\quad S_6(2) = 321", G),
        (r"\lim_{x\to 1} S_n(x) = \frac{n(n+1)}{2}\quad(n=6\Rightarrow 21)", R),
    ],
    # 03: Notebook #2 — Binomial derivative & center of mass
    [
        (r"f(x) = (1+x)^n = \sum_{k=0}^{n} C_n^k x^k", B),
        (r"f'(x) = n(1+x)^{n-1} = \sum_{k=1}^{n} k\,C_n^k x^{k-1}", W),
        (r"\text{令 }x=1:\;\; \sum_{k=1}^{n} k\,C_n^k = n\,2^{n-1}", Y),
        (r"n=8:\;\; \sum k C_8^k = 1024,\quad \bar{k} = \frac{1024}{256} = 4", G),
        (r"\text{令 }x=-1:\;\; \sum_{k=1}^{n} (-1)^{k-1} k\,C_n^k = 0\;\;(n\ge 2)", P),
    ],
    # 04: Notebook #3 — Taylor coefficient peeling
    [
        (r"P(x) = x^2 + x^{10} = \sum_{k=0}^{10} a_k (x+1)^k", W),
        (r"x=-1:\;\; a_0 = P(-1) = 1 + 1 = 2", B),
        (r"P'(x) = 2x + 10x^9 \;\Rightarrow\; a_1 = P'(-1) = -12", Y),
        (r"P^{(k)}(-1) = k!\,a_k \;\iff\; a_k = \frac{P^{(k)}(-1)}{k!}", G),
        (r"a_9 = \frac{10!\cdot(-1)}{9!} = -10,\quad a_{10} = 1", P),
    ],
    # 05: Extension 1 — Euler operator x d/dx and k^2 C_n^k
    [
        (r"f''(x) = \sum_{k=2}^{n} k(k-1)\,C_n^k x^{k-2}\quad(\text{非 }k^2!)", O),
        (r"f'(x) = n(1+x)^{n-1} = \sum_{k=1}^{n} k\,C_n^k x^{k-1}", B),
        (r"x f'(x) = n x(1+x)^{n-1} = \sum_{k=1}^{n} k\,C_n^k x^k\;\;(\text{补幂})", Y),
        (r"(x f'(x))' = n(1+x)^{n-1} + n(n-1)x(1+x)^{n-2}", W),
        (r"x=1:\;\; \sum_{k=1}^{n} k^2 C_n^k = n(n+1)2^{n-2}", G),
        (r"n=6:\;\; 480 + 192 = 672;\quad x=-1\Rightarrow 0\;(n\ge 3)", P),
    ],
    # 06: Extension 2 — Probability Generating Functions
    [
        (r"G(x) = (px+q)^n = \sum_{k=0}^{n} P(X=k)\,x^k\;\;(q=1-p)", P),
        (r"E(X) = G'(1) = np(p+q)^{n-1} = np", B),
        (r"E(X^2) = (xG'(x))'\big|_{x=1} = np + n(n-1)p^2", Y),
        (r"D(X) = E(X^2) - [E(X)]^2 = npq", G),
        (r"\text{几何分布}:\;\; E(X) = p\sum_{k=1}^{\infty} k(1-p)^{k-1}", O),
        (r"|x|<1:\;\; \sum_{k=1}^{\infty} k x^{k-1} = \frac{1}{(1-x)^2} \;\Rightarrow\; E(X)=\frac{1}{p}", G),
    ],
    # 07: Extension 3 — Multiple roots & (x-1)^2 divisibility
    [
        (r"P(x) = x^n + ax + b = (x-1)^2 Q(x)", W),
        (r"x=1:\;\; P(1) = 1 + a + b = 0", B),
        (r"P'(x) = 2(x-1)Q(x) + (x-1)^2 Q'(x)", Y),
        (r"x=1:\;\; P'(1) = n + a = 0\quad(\text{与 }x\text{ 轴相切})", Y),
        (r"\Longrightarrow\;\; a = -n,\quad b = n - 1", G),
        (r"k\text{ 重根} \iff P(x_0)=P'(x_0)=\cdots=P^{(k-1)}(x_0)=0", P),
    ],
    # 08: Extension 4 — Higher-order multiply-subtract
    [
        (r"G_n(x) = \sum_{k=0}^{n} x^k = \frac{1-x^{n+1}}{1-x}\quad(x\neq 1)", B),
        (r"T_1(x) = x G_n'(x) = \frac{x-(n+1)x^{n+1}+nx^{n+2}}{(1-x)^2}", Y),
        (r"S_n(x) = T_1'(x) = \sum_{k=1}^{n} k^2 x^{k-1}", W),
        (r"S_n(x) = \frac{1+x-(n+1)^2 x^n+(2n^2+2n-1)x^{n+1}-n^2 x^{n+2}}{(1-x)^3}", R),
        (r"\lim_{x\to 1} S_n(x) = \frac{n(n+1)(2n+1)}{6}\;\;(n=5\Rightarrow 55)", G),
        (r"|x|<1,\; n\to\infty:\;\; \sum_{k=1}^{\infty} k^2 x^{k-1} = \frac{1+x}{(1-x)^3}", P),
    ],
    # 09: Extension 5 — Definite integration sends exponent to denominator
    [
        (r"\frac{d}{dx}(x^k)=kx^{k-1}\;(\text{分子})\;\;\text{vs}\;\;\int_0^1 x^k dx=\frac{1}{k+1}\;(\text{分母})", Y),
        (r"(1+x)^n = \sum_{k=0}^{n} C_n^k x^k", B),
        (r"\int_0^1 (1+x)^n\,dx = \sum_{k=0}^{n} \frac{1}{k+1}\,C_n^k", W),
        (r"\left[\frac{(1+x)^{n+1}}{n+1}\right]_0^1 = \frac{2^{n+1}-1}{n+1}", G),
        (r"n=4:\;\; 1 + 2 + 2 + 1 + 0.2 = \frac{31}{5} = 6.2", G),
        (r"\int_{-1}^{0}(1+x)^n dx:\;\; \sum_{k=0}^{n} \frac{(-1)^k}{k+1} C_n^k = \frac{1}{n+1}", P),
    ],
    # 10: Grand unification — 4-step generating function loop (narrow right panel)
    [
        (r"\text{①\; 升维构造母函数}", B),
        (r"f(x) = \sum a_k x^k", W),
        (r"\text{②\; 选微积分算子}", Y),
        (r"\frac{d}{dx}\;\;|\;\; x\frac{d}{dx}\;\;|\;\; \int_a^b dx", Y),
        (r"\text{③\; 特值代入 + 验边界}", G),
        (r"x=1,\,-1,\,1-p\;\;(|x|<1)", P),
    ],
]

# Cue index at which each right-panel formula appears
STARTS = [
    [1, 2, 3, 5, 6],
    [2, 4, 5, 6, 7],
    [2, 3, 4, 5, 6],
    [0, 1, 2, 4, 5],
    [1, 2, 2, 4, 5, 6],
    [1, 2, 3, 4, 6, 7],
    [0, 1, 3, 4, 5, 6],
    [2, 3, 4, 4, 6, 7],
    [1, 3, 3, 4, 5, 6],
    [2, 2, 3, 3, 4, 4],
]

im = None
d = None


def precompile_forms():
    for ci, flist in enumerate(FORMS):
        sz = 34 if ci == 7 else 36 if ci in (4, 5, 8) else 38 if ci == 9 else 40
        for formula, col in flist:
            tex.register_tex(formula, sz, ImageColor.getrgb(col), display=True, scale=1)
    tex.flush_tex()


@functools.lru_cache(None)
def _resolve_cjk_font():
    candidates = [
        "/system/fonts/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}\n", "Noto Sans CJK SC"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", "ignore").strip()
        if out and os.path.exists(out) and out not in candidates:
            candidates.append(out)
    except Exception:
        pass
    for path in candidates:
        if not os.path.exists(path):
            continue
        if path.lower().endswith(".ttc"):
            # Probe TTC face names so we always pick Simplified Chinese (SC)
            for idx in range(10):
                try:
                    f = ImageFont.truetype(path, 32, index=idx)
                    name = " ".join(f.getname())
                    if "SC" in name:
                        return path, idx
                except Exception:
                    break
            return path, 2
        return path, 0
    raise FileNotFoundError("Could not locate NotoSansCJK-Regular.ttc (install fonts-noto-cjk)")


@functools.lru_cache(None)
def font(size):
    path, idx = _resolve_cjk_font()
    return ImageFont.truetype(path, size, index=idx)


@functools.lru_cache(None)
def _notdef_sig(size):
    m = font(size).getmask("\u0378")
    return m.size, bytes(m)


@functools.lru_cache(4096)
def _verify_char(ch, size):
    if ch.isspace():
        return
    m = font(size).getmask(ch)
    nd_sz, nd_b = _notdef_sig(size)
    if m.size == (0, 0) or (m.size == nd_sz and bytes(m) == nd_b):
        raise ValueError(
            f"Missing glyph in NotoSansCJK for {ch!r} (U+{ord(ch):04X}) — wrap it in $...$ LaTeX!"
        )


@functools.lru_cache(4096)
def label(s, n, c):
    for ch in s:
        _verify_char(ch, n)
    f = font(n)
    w = math.ceil(f.getlength(s)) + 16
    a = Image.new("RGBA", (max(2, w), n * 2), (0, 0, 0, 0))
    ImageDraw.Draw(a).text((8, n), s, font=f, fill=c, anchor="lm")
    return a


def txt(x, y, s, n=32, c=W, anchor="mm", max_w=1780):
    s = str(s)
    if "$" in s:
        draw_rich(x, y, s, n, c, max_w=max_w, anchor=anchor)
        return
    a = label(s, n, c)
    if a.width > max_w:
        scale = max_w / a.width
        a = a.resize((max_w, max(2, round(a.height * scale))), Image.Resampling.LANCZOS)
    if anchor == "lm":
        ox = 8
    elif anchor == "rm":
        ox = a.width - 8
    else:
        ox = a.width / 2
    im.paste(a, (int(round(x - ox)), int(round(y - a.height / 2))), a)


_MATH_SPLIT = re.compile(r"(\$[^$]+\$)")


def split_math(s):
    parts = []
    for tok in _MATH_SPLIT.split(str(s)):
        if not tok:
            continue
        if tok.startswith("$") and tok.endswith("$") and len(tok) > 2:
            parts.append(("math", tok[1:-1]))
        else:
            parts.append(("text", tok))
    return parts


def precompile_rich_texts(texts, sizes=(42, 48), colors=(W,)):
    for c in colors:
        rgb = ImageColor.getrgb(c)
        for sz in sizes:
            for s in texts:
                for kind, val in split_math(s):
                    if kind == "math":
                        tex.register_tex(val, size=sz * 1.02, color=rgb, display=False, scale=1)
    tex.flush_tex()


@functools.lru_cache(2048)
def rich_text_img(s, n=42, c=W, max_w=1780):
    parts = split_math(s)
    rgb = ImageColor.getrgb(c)
    f = font(n)
    ascent, descent = f.getmetrics()
    pad_math = max(3, round(n * 0.10))
    items = []
    total_w = 0.0
    max_above = float(ascent)
    max_below = float(descent)
    for kind, val in parts:
        if kind == "text":
            for ch in val:
                _verify_char(ch, n)
            w = f.getlength(val)
            items.append(("text", val, w, 0.0))
            total_w += w
        else:
            pic, base = tex.tex_img_with_baseline(val, size=n * 1.02, color=rgb, display=False, scale=1)
            items.append(("math", pic, pic.width + 2 * pad_math, base))
            total_w += pic.width + 2 * pad_math
            max_above = max(max_above, base)
            max_below = max(max_below, pic.height - base)
    w_px = max(2, math.ceil(total_w) + 16)
    h_px = max(2, math.ceil(max_above + max_below) + 10)
    baseline_y = math.ceil(max_above) + 5
    canvas = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)
    cur_x = 8.0
    for kind, val, seg_w, base in items:
        if kind == "text":
            dr.text((cur_x, baseline_y), val, font=f, fill=c, anchor="ls")
        else:
            y_top = int(round(baseline_y - base))
            canvas.alpha_composite(val, (int(round(cur_x + pad_math)), y_top))
        cur_x += seg_w
    if canvas.width > max_w:
        scale = max_w / canvas.width
        canvas = canvas.resize((max_w, max(2, round(canvas.height * scale))), Image.Resampling.LANCZOS)
    return canvas


def draw_rich(x, y, s, n=42, c=W, max_w=1780, anchor="mm"):
    img = rich_text_img(str(s), n, c, max_w)
    ox = 8 if anchor == "lm" else (img.width - 8) if anchor == "rm" else img.width / 2
    im.paste(img, (int(round(x - ox)), int(round(y - img.height / 2))), img)


def draw_tex(x, y, formula, sz=32, c=W, anchor="mm", max_w=760, display=True, alpha=1.0):
    if alpha <= 0.01:
        return
    pic = tex.tex_img(formula, sz, ImageColor.getrgb(c), display=display, scale=1)
    if pic.width > max_w:
        pic = pic.resize((max_w, max(2, round(pic.height * max_w / pic.width))), Image.Resampling.LANCZOS)
    if alpha < 0.99:
        pic = pic.copy()
        pic.putalpha(pic.getchannel("A").point(lambda v: int(v * alpha)))
    ox = 0 if anchor == "lm" else pic.width if anchor == "rm" else pic.width / 2
    im.paste(pic, (int(round(x - ox)), int(round(y - pic.height / 2))), pic)


def _extract_brace_arg(s, pos):
    assert s[pos] == "{", (s, pos)
    depth = 0
    for i in range(pos, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[pos + 1 : i], i + 1
    raise ValueError(f"Unclosed brace in {s}")


def _replace_cmd_1(s, cmd, fn):
    out = []
    i = 0
    while i < len(s):
        if s.startswith(cmd + "{", i):
            arg, nxt = _extract_brace_arg(s, i + len(cmd))
            out.append(fn(_replace_cmd_1(arg, cmd, fn)))
            i = nxt
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _replace_frac(s):
    out = []
    i = 0
    while i < len(s):
        if s.startswith(r"\frac{", i):
            num, p1 = _extract_brace_arg(s, i + 5)
            den, p2 = _extract_brace_arg(s, p1)
            num = _replace_frac(num)
            den = _replace_frac(den)
            n_s = f"({num})" if any(ch in num for ch in "+- ") else num
            d_s = f"({den})" if any(ch in den for ch in "+- ") else den
            out.append(f"{n_s}/{d_s}")
            i = p2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def srt_text(s):
    def conv_math(m):
        t = m.group(1)
        t = _replace_frac(t)
        t = _replace_cmd_1(t, r"\sqrt", lambda a: f"√({a})" if len(a) > 1 else f"√{a}")
        t = _replace_cmd_1(t, r"\mathrm", lambda a: a)
        t = _replace_cmd_1(t, r"\text", lambda a: a)
        t = t.replace(r"\left[", "[").replace(r"\right]", "]")
        t = t.replace(r"\left(", "(").replace(r"\right)", ")")
        t = t.replace(r"\cdots", "…").replace(r"\dots", "…")
        t = t.replace(r"\sum", "Σ").replace(r"\int", "∫").replace(r"\infty", "∞")
        t = t.replace(r"\implies", "⇒").replace(r"\Rightarrow", "⇒")
        t = t.replace(r"\iff", "⇔").replace(r"\to", "→")
        t = t.replace(r"\approx", "≈").replace(r"\neq", "≠")
        t = t.replace(r"\le", "≤").replace(r"\ge", "≥")
        t = t.replace(r"\times", "×").replace(r"\sim", "~")
        t = t.replace(r"\,", " ").replace(r"\;", " ").replace(r"\ ", " ")
        t = re.sub(
            r"\^\{([^}]+)\}",
            lambda mm: "^(" + mm.group(1) + ")" if len(mm.group(1)) > 1 else "^" + mm.group(1),
            t,
        )
        t = re.sub(r"_\{([^}]+)\}", r"_\1", t)
        t = t.replace("^2", "²").replace("^3", "³")
        t = t.replace("{", "").replace("}", "")
        t = re.sub(r"\s+", " ", t).strip()
        return t

    out = re.sub(r"\$([^$]+)\$", conv_math, str(s))
    assert "$" not in out and "\\" not in out, f"Unconverted LaTeX in SRT: {out}"
    return out


# Drawing primitives
def line(pts, c=W, w=4):
    if len(pts) >= 2:
        d.line(pts, fill=c, width=w, joint="curve")


def dashed_line(pts, c=W, w=3, dash=14, gap=10):
    if len(pts) < 2:
        return
    acc = 0.0
    drawing = True
    seg = dash
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            continue
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            step = min(seg - acc, dist - pos)
            if drawing:
                d.line(
                    [(x0 + ux * pos, y0 + uy * pos), (x0 + ux * (pos + step), y0 + uy * (pos + step))],
                    fill=c,
                    width=w,
                )
            pos += step
            acc += step
            if acc >= seg - 1e-6:
                acc = 0.0
                drawing = not drawing
                seg = dash if drawing else gap


def dot(x, y, c, r=8):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def ring(x, y, c, r=12, w=3):
    d.ellipse((x - r, y - r, x + r, y + r), outline=c, width=w)


def arrow(x0, y0, x1, y1, c=Y, w=4, head=14):
    line([(x0, y0), (x1, y1)], c, w)
    ang = math.atan2(y1 - y0, x1 - x0)
    a1, a2 = ang + 2.65, ang - 2.65
    d.polygon(
        [
            (x1, y1),
            (x1 + head * math.cos(a1), y1 + head * math.sin(a1)),
            (x1 + head * math.cos(a2), y1 + head * math.sin(a2)),
        ],
        fill=c,
    )


def clamp01(x):
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


def ease(x):
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


def blend_hex(c1, c2, t):
    t = clamp01(t)
    r1, g1, b1 = ImageColor.getrgb(c1)
    r2, g2, b2 = ImageColor.getrgb(c2)
    return "#%02X%02X%02X" % (
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )


def fill_poly_alpha(pts, col_hex, alpha):
    if len(pts) < 3 or alpha <= 0.01:
        return
    r, g, b = ImageColor.getrgb(col_hex)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).polygon(pts, fill=(r, g, b, int(round(255 * clamp01(alpha)))))
    im.paste(ov, (0, 0), ov)


def draw_card(x0, y0, x1, y1, fill=CARD2, outline=SEP, radius=14, width=2):
    d.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill, outline=outline, width=width)


def draw_axes(x0, y0, x1, y1, xticks, yticks, xlabel="", ylabel="", zero_y=None, zero_x=None):
    # Subtle grid
    for tx, _ in xticks:
        line([(tx, y0), (tx, y1)], GRID, 2)
    for ty, _ in yticks:
        line([(x0, ty), (x1, ty)], GRID, 2)
    # Optional zero axis
    if zero_y is not None and y0 <= zero_y <= y1:
        line([(x0, zero_y), (x1, zero_y)], "#34465A", 3)
    if zero_x is not None and x0 <= zero_x <= x1:
        line([(zero_x, y0), (zero_x, y1)], "#34465A", 3)
    # Outer L-axes
    line([(x0, y1), (x1, y1)], M, 3)
    line([(x0, y0), (x0, y1)], M, 3)
    for tx, lbl in xticks:
        line([(tx, y1), (tx, y1 + 8)], M, 2)
        txt(tx, y1 + 26, lbl, 24, M)
    for ty, lbl in yticks:
        line([(x0 - 8, ty), (x0, ty)], M, 2)
        txt(x0 - 18, ty, lbl, 24, M, anchor="rm")
    if xlabel:
        txt((x0 + x1) / 2, y1 + 64, xlabel, 26, M)
    if ylabel:
        txt(x0 + 10, y0 - 26, ylabel, 26, M, anchor="lm")


# =============================================================================
# Scene 01: Hook — 3 Notebook Problems -> Function Uplift & Slope Intuition
# =============================================================================
def draw_ch01(q, now, cue):
    if now < cue(5) - 0.15:
        txt(540, 174, "笔记本里的三道高频题：共同的隐藏灵魂", 30, W)
        cards = [
            (cue(1), "(1) 差比数列求和", r"S_n = 1 + 2x + 3x^2 + \cdots + n x^{n-1}", "幂级数求导", B),
            (cue(2), "(2) 二项式加权和", r"S_n = C_n^1 + 2C_n^2 + \cdots + n C_n^n", "二项式求导", G),
            (cue(3), "(3) 多项式展开系数", r"x^2 + x^{10} = \sum_{k=0}^{10} a_k (x+1)^k", "泰勒逐次求导", P),
        ]
        for idx, (t0, title, tex_f, tag, col) in enumerate(cards):
            a = ease((now - t0 + 0.25) / 0.55)
            if a <= 0.01:
                continue
            cy0 = 225 + idx * 165 + int(round(18 * (1 - a)))
            cy1 = cy0 + 136
            draw_card(92, cy0, 995, cy1, fill=CARD2, outline=blend_hex(SEP, col, 0.55 * a), width=2)
            d.rounded_rectangle((92, cy0, 106, cy1), radius=6, fill=col)
            txt(130, cy0 + 36, title, 28, col, anchor="lm")
            if now >= cue(4) - 0.1:
                draw_card(770, cy0 + 16, 972, cy0 + 56, fill="#122130", outline=col, radius=10, width=2)
                txt(871, cy0 + 36, tag, 23, col)
            draw_tex(520, cy0 + (86 if idx == 2 else 92), tex_f, sz=29 if idx == 2 else 33, c=W, max_w=780, alpha=a)

        a4 = ease((now - cue(4) + 0.15) / 0.55)
        if a4 > 0.01:
            draw_card(165, 735, 920, 825, fill="#111C28", outline=Y, radius=14, width=3)
            txt(315, 780, "统一核心：", 28, Y)
            draw_tex(620, 780, r"(x^k)' = k\,x^{k-1}", sz=36, c=Y, max_w=460, alpha=a4)
        txt(540, 858, "把离散数列看作函数，指数一求导就落成系数", 26, M)
    else:
        txt(540, 174, "升维直觉：$f(x)=(1+x)^3$ 与导数 $f'(x)=3(1+x)^2$", 29, W)
        x0, y0, x1, y1 = 155, 240, 965, 745
        X = lambda v: x0 + ((v + 1.0) / 2.3) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 16.0) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(v), f"{v:g}") for v in (-1.0, -0.5, 0.0, 0.5, 1.0)],
            [(Y_(v), str(v)) for v in (0, 4, 8, 12, 16)],
            xlabel="$x$", ylabel="$y$", zero_x=X(0.0),
        )
        p_draw = ease((now - cue(5)) / 1.2)
        xs = [-1.0 + 2.25 * i / 180 for i in range(181)]
        n_pts = max(2, int(len(xs) * p_draw))
        pts_f = [(X(v), Y_((1 + v) ** 3)) for v in xs[:n_pts] if (1 + v) ** 3 <= 16.0]
        pts_df = [(X(v), Y_(3 * (1 + v) ** 2)) for v in xs[:n_pts] if 3 * (1 + v) ** 2 <= 16.0]
        line(pts_f, B, 5)
        line(pts_df, Y, 5)

        # Animated tangent sliding to x = 1
        t_pos = ease((now - cue(6) + 0.3) / 1.6)
        x_cur = -0.2 + 1.2 * t_pos
        y_cur = (1 + x_cur) ** 3
        slp = 3 * (1 + x_cur) ** 2
        dx_t = 0.24
        p1 = (X(x_cur - dx_t), Y_(y_cur - slp * dx_t))
        p2 = (X(x_cur + dx_t), Y_(y_cur + slp * dx_t))
        dashed_line([p1, p2], G, 3, 10, 7)
        dot(X(x_cur), Y_(y_cur), B, 9)
        dot(X(x_cur), Y_(slp), Y, 9)
        dashed_line([(X(x_cur), Y_(0)), (X(x_cur), Y_(max(y_cur, slp)))], "#4A5F75", 2, 8, 6)

        txt(X(0.40), Y_(10.4), "$f'(x) = 3(1+x)^2$", 26, Y)
        txt(X(0.76), Y_(3.1), "$f(x) = (1+x)^3$", 26, B)
        if t_pos > 0.7:
            draw_card(178, 258, 520, 338, fill=CARD2, outline=G, radius=12, width=2)
            txt(349, 298, r"$x=1$: 斜率 $f'(1) = 12$", 26, G)
        txt(540, 856, "连续曲线的切线斜率，直接给出离散加权和", 26, M)


# =============================================================================
# Scene 02: Notebook #1 — Geometric Sum & Derivative Curve (n = 6)
# =============================================================================
def draw_ch02(q, now, cue):
    n_val = 6
    x0, y0, x1, y1 = 155, 240, 965, 745
    if now < cue(4) - 0.15:
        txt(540, 174, "母函数 $G_6(x) = \\frac{1-x^7}{1-x}$ 及其切线斜率", 29, W)
        X = lambda v: x0 + ((v + 0.8) / 2.0) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 12.0) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(v), f"{v:g}") for v in (-0.5, 0.0, 0.5, 1.0)],
            [(Y_(v), str(v)) for v in (0, 3, 6, 9, 12)],
            xlabel="$x$", ylabel="$G_6(x)$", zero_x=X(0.0),
        )
        p_draw = ease((now - cue(1) + 0.2) / 1.4)
        xs = [-0.75 + 1.90 * i / 180 for i in range(181)]
        pts = [(X(v), Y_(mm.geom_sum(n_val, v))) for v in xs[: max(2, int(len(xs) * p_draw))] if mm.geom_sum(n_val, v) <= 12.0]
        line(pts, B, 5)
        # Tangent at x = 0.5
        if now >= cue(2):
            a_tan = ease((now - cue(2)) / 1.0)
            xc = -0.3 + 0.8 * a_tan
            yc = mm.geom_sum(n_val, xc)
            sc = mm.sum_ag1_closed(n_val, xc)
            dx = 0.28
            dashed_line([(X(xc - dx), Y_(yc - sc * dx)), (X(xc + dx), Y_(yc + sc * dx))], Y, 4, 11, 7)
            dot(X(xc), Y_(yc), Y, 9)
            draw_card(180, 262, 585, 344, fill=CARD2, outline=Y, radius=12, width=2)
            txt(198, 303, "$x =$", 25, Y, anchor="lm")
            txt(254, 303, f"{xc:.2f}", 25, Y, anchor="lm")
            txt(332, 303, r"斜率 $G_6'(x) =$", 25, Y, anchor="lm")
            txt(502, 303, f"{sc:.2f}", 25, Y, anchor="lm")
        txt(540, 856, "母函数曲线上每一点的斜率，正是差比数列 $S_6(x)$", 26, M)
    else:
        txt(540, 174, "导数曲线 $S_6(x) = G_6'(x)$ 与 $x=1$ 可去奇点检验", 29, W)
        X = lambda v: x0 + ((v + 0.8) / 2.0) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 32.0) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(v), f"{v:g}") for v in (-0.5, 0.0, 0.5, 1.0)],
            [(Y_(v), str(v)) for v in (0, 8, 16, 24, 32)],
            xlabel="$x$", ylabel="$y$", zero_x=X(0.0),
        )
        xs = [-0.75 + 1.88 * i / 200 for i in range(201)]
        pts_g = [(X(v), Y_(mm.geom_sum(n_val, v))) for v in xs if mm.geom_sum(n_val, v) <= 32.0]
        dashed_line(pts_g, B, 3, 10, 8)
        p_s = ease((now - cue(4) + 0.1) / 1.1)
        pts_s = [
            (X(v), Y_(mm.sum_ag1_closed(n_val, v)))
            for v in xs[: max(2, int(len(xs) * p_s))]
            if mm.sum_ag1_closed(n_val, v) <= 32.0
        ]
        line(pts_s, Y, 5)
        txt(X(-0.35), Y_(5.8), "$G_6(x)$", 26, B)
        txt(X(0.45), Y_(14.5), "$S_6(x)=G_6'(x)$", 27, Y)

        # Highlight x = 0.5 -> 3.75
        if now >= cue(6) - 0.15:
            px, py = X(0.5), Y_(3.75)
            dashed_line([(px, y1), (px, py)], G, 2, 7, 6)
            dot(px, py, G, 9)
            draw_card(176, 258, 636, 338, fill=CARD2, outline=G, radius=12, width=2)
            txt(406, 298, r"验算: $S_6(0.5)=3.75,\; S_6(2)=321$", 24, G)

        # Highlight removable singularity x = 1 -> 21
        if now >= cue(7) - 0.15:
            px1, py1 = X(1.0), Y_(21.0)
            dashed_line([(px1, y1), (px1, py1)], R, 2, 7, 6)
            dashed_line([(x0, py1), (px1, py1)], R, 2, 7, 6)
            ring(px1, py1, R, 13, 4)
            dot(px1, py1, G, 6)
            draw_card(176, 356, 565, 438, fill=CARD2, outline=R, radius=12, width=2)
            txt(370, 397, r"$x\to 1$: 极限 $\frac{6\times 7}{2} = 21$", 25, R)
        txt(540, 856, "求导替代错位相减；分母零点 $x=1$ 需单独取极限", 26, M)


# =============================================================================
# Scene 03: Notebook #2 — Binomial Weights & Center of Mass (n = 8)
# =============================================================================
def draw_ch03(q, now, cue):
    n_val = 8
    x0, y0, x1, y1 = 155, 240, 965, 745
    if now < cue(6) - 0.15:
        txt(540, 174, "二项式权重对比 ($n=8$)：$C_8^k$ vs $k\\,C_8^k$", 29, W)
        X = lambda k: x0 + ((k + 0.6) / 9.2) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 360.0) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(k), str(k)) for k in range(n_val + 1)],
            [(Y_(v), str(v)) for v in (0, 90, 180, 270, 360)],
            xlabel="项序 $k$", ylabel="权重值",
        )
        p_c = ease((now - cue(1) + 0.3) / 0.9)
        p_k = ease((now - cue(3) + 0.15) / 1.0)
        bw = 26
        for k in range(n_val + 1):
            cx = X(k)
            c_val = mm.comb(n_val, k) * p_c
            kc_val = k * mm.comb(n_val, k) * p_k
            # Blue bar: C_8^k
            if c_val > 0.2:
                d.rectangle((cx - bw - 2, Y_(c_val), cx - 2, y1), fill=B)
            # Gold bar: k C_8^k
            if kc_val > 0.2:
                d.rectangle((cx + 2, Y_(kc_val), cx + bw + 2, y1), fill=Y)

        # Legend in clear upper sky
        draw_card(174, 248, 558, 344, fill=CARD2, outline=SEP, radius=12, width=2)
        d.rectangle((192, 268, 214, 288), fill=B)
        txt(226, 278, r"$C_8^k$ (总和 $2^8 = 256$)", 23, B, anchor="lm")
        d.rectangle((192, 308, 214, 328), fill=Y)
        txt(226, 318, r"$k\,C_8^k$ (总和 $8\cdot 2^7 = 1024$)", 23, Y, anchor="lm")

        # Center of mass line at k = 4
        if now >= cue(5) - 0.15:
            cx4 = X(4)
            dashed_line([(cx4, 348), (cx4, y1)], G, 4, 12, 8)
            dot(cx4, y1, G, 8)
            draw_card(576, 248, 956, 336, fill=CARD2, outline=G, radius=12, width=2)
            txt(766, 292, r"分布重心 $\bar{k} = \frac{1024}{256} = 4$", 25, G)
        txt(540, 856, "乘以 $k$ 等价于对 $(1+x)^8$ 求导，在 $x=1$ 读出斜率 $1024$", 26, M)
    else:
        txt(540, 174, "令 $x=-1$：交替加权和 $(-1)^{k-1} k\\,C_8^k$ 精准归零", 29, W)
        X = lambda k: x0 + ((k + 0.6) / 9.2) * (x1 - x0)
        Y_ = lambda v: y1 - ((v + 300.0) / 600.0) * (y1 - y0)
        z_y = Y_(0.0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(k), str(k)) for k in range(n_val + 1)],
            [(Y_(v), str(v)) for v in (-300, -150, 0, 150, 300)],
            xlabel="项序 $k$", ylabel="带符号权重", zero_y=z_y,
        )
        p_alt = ease((now - cue(6) + 0.15) / 0.9)
        for k in range(1, n_val + 1):
            cx = X(k)
            val = ((-1) ** (k - 1)) * k * mm.comb(n_val, k) * p_alt
            col = B if val >= 0 else R
            top_y, bot_y = (Y_(val), z_y) if val >= 0 else (z_y, Y_(val))
            d.rectangle((cx - 22, top_y, cx + 22, bot_y), fill=col)
        draw_card(182, 256, 670, 338, fill=CARD2, outline=P, radius=12, width=2)
        txt(426, 297, r"正项和 $+512$  +  负项和 $-512$  $= 0$", 26, P)
        txt(540, 856, r"当 $n\ge 2$ 时，$f'(-1)=n(1-1)^{n-1}=0$，正负严格抵消", 26, M)


# =============================================================================
# Scene 04: Notebook #3 — Taylor Approximations of P(x) = x^2 + x^10 at x = -1
# =============================================================================
def draw_ch04(q, now, cue):
    txt(540, 174, "围绕 $x=-1$ 的逐阶泰勒逼近：$P(x) = x^2 + x^{10}$", 29, W)
    x0, y0, x1, y1 = 155, 240, 965, 745
    xmin, xmax = -1.32, -0.58
    ymin, ymax = -2.0, 9.0
    X = lambda v: x0 + ((v - xmin) / (xmax - xmin)) * (x1 - x0)
    Y_ = lambda v: y1 - ((v - ymin) / (ymax - ymin)) * (y1 - y0)
    draw_axes(
        x0, y0, x1, y1,
        [(X(v), f"{v:.1f}") for v in (-1.3, -1.1, -1.0, -0.8, -0.6)],
        [(Y_(v), str(v)) for v in (-2, 0, 2, 4, 6, 8)],
        xlabel="$x$", ylabel="$y$", zero_y=Y_(0.0),
    )
    # Vertical guide at x = -1
    dashed_line([(X(-1.0), y0), (X(-1.0), y1)], "#3A4E63", 2, 8, 6)

    xs = [xmin + (xmax - xmin) * i / 200 for i in range(201)]

    def plot_clipped(fn, col, w=4, dashed=False, frac=1.0):
        seg = []
        n_end = max(2, int(len(xs) * clamp01(frac)))
        for v in xs[:n_end]:
            yv = fn(v)
            if ymin - 0.1 <= yv <= ymax + 0.1:
                seg.append((X(v), Y_(yv)))
            else:
                if len(seg) >= 2:
                    (dashed_line if dashed else line)(seg, col, w)
                seg = []
        if len(seg) >= 2:
            (dashed_line if dashed else line)(seg, col, w)

    # Exact curve P(x)
    plot_clipped(mm.poly_nb3, W, 5, dashed=False, frac=ease((now - cue(0) + 0.2) / 1.0))

    # T_0 = 2
    if now >= cue(1) - 0.1:
        plot_clipped(lambda v: mm.nb3_taylor_partial(v, 0), B, 3, dashed=True, frac=ease((now - cue(1) + 0.1) / 0.8))
        dot(X(-1.0), Y_(2.0), B, 9)

    # T_1 = 2 - 12(x+1)
    if now >= cue(2) - 0.1:
        plot_clipped(lambda v: mm.nb3_taylor_partial(v, 1), Y, 3, dashed=True, frac=ease((now - cue(2) + 0.1) / 0.8))

    # T_2
    if now >= cue(3) - 0.1:
        plot_clipped(lambda v: mm.nb3_taylor_partial(v, 2), G, 3, dashed=True, frac=ease((now - cue(3) + 0.1) / 0.8))

    # T_3
    if now >= cue(4) - 0.1:
        plot_clipped(lambda v: mm.nb3_taylor_partial(v, 3), P, 4, dashed=True, frac=ease((now - cue(4) + 0.1) / 0.8))

    # Legend card in top-right empty area of plot
    draw_card(610, 254, 952, 434, fill=CARD2, outline=SEP, radius=12, width=2)
    leg = [
        (W, r"$P(x) = x^2 + x^{10}$ (精确)"),
        (B, r"$T_0:\; a_0 = 2$"),
        (Y, r"$T_1:\; a_1 = -12$"),
        (G, r"$T_2:\; a_2 = 46$"),
        (P, r"$T_3:\; a_3 = -120$"),
    ]
    for idx, (col, lbl) in enumerate(leg):
        ly = 278 + idx * 33
        line([(628, ly), (664, ly)], col, 4)
        txt(676, ly, lbl, 22, col, anchor="lm")

    # Coefficient strip for a_9 = -10
    if now >= cue(5) - 0.15:
        draw_card(540, 456, 952, 540, fill="#131C2B", outline=P, radius=12, width=2)
        txt(746, 498, r"剥离高阶: $a_9 = -10,\; a_{10} = 1$", 25, P)

    txt(540, 856, "逐次求导把低次项清零、把高次项置零，精准剥出 $a_k$", 26, M)


# =============================================================================
# Scene 05: Extension 1 — Euler Operator Pipeline & n=6 Comparison Bars
# =============================================================================
def draw_ch05(q, now, cue):
    if now < cue(6) - 0.15:
        txt(540, 174, "算子流水线：为什么必须先“乘 $x$”再求二阶导？", 29, W)
        # Top track: naive f''(x)
        draw_card(90, 230, 995, 455, fill=CARD, outline=O, radius=14, width=2)
        txt(116, 266, "直接求二阶导（幂次连降两次）", 26, O, anchor="lm")
        nodes_top = [
            (215, 365, r"x^k", B),
            (540, 365, r"k\,x^{k-1}", Y),
            (865, 365, r"k(k-1)\,x^{k-2}", O),
        ]
        for nx, ny, f_tex, col in nodes_top:
            draw_card(nx - 108, ny - 52, nx + 108, ny + 52, fill=CARD2, outline=col, radius=12, width=2)
            draw_tex(nx, ny, f_tex, sz=30, c=col, max_w=200)
        arrow(328, 365, 424, 365, Y, 4, 12)
        txt(376, 336, r"$\frac{d}{dx}$", 24, Y)
        arrow(654, 365, 750, 365, O, 4, 12)
        txt(702, 336, r"$\frac{d}{dx}$", 24, O)

        # Bottom track: Euler operator x d/dx
        a_bot = ease((now - cue(2) + 0.15) / 0.6)
        if a_bot > 0.01:
            draw_card(90, 495, 995, 810, fill=CARD, outline=G, radius=14, width=3)
            txt(116, 532, r"欧拉算子路线：求导 $\to$ 乘 $x$ 补幂 $\to$ 再求导", 26, G, anchor="lm")
            nodes_bot = [
                (190, 650, r"x^k", B, 0.0),
                (415, 650, r"k\,x^{k-1}", Y, 0.2),
                (645, 650, r"k\,x^k", Y, 0.45),
                (875, 650, r"k^2 x^{k-1}", G, 0.7),
            ]
            prog = ease((now - cue(2) + 0.1) / 3.2)
            for idx, (nx, ny, f_tex, col, thr) in enumerate(nodes_bot):
                active = prog >= thr
                b_col = col if active else SEP
                draw_card(nx - 88, ny - 50, nx + 88, ny + 50, fill=CARD2, outline=b_col, radius=12, width=3 if active else 2)
                draw_tex(nx, ny, f_tex, sz=29, c=col if active else M, max_w=162)
            arrow(282, 650, 322, 650, Y, 4, 11)
            txt(302, 616, r"$\frac{d}{dx}$", 22, Y)
            arrow(507, 650, 552, 650, G, 4, 11)
            txt(530, 616, r"$\times x$", 24, G)
            arrow(737, 650, 782, 650, G, 4, 11)
            txt(760, 616, r"$\frac{d}{dx}$", 22, G)
            txt(542, 762, r"补回 $x^k$ 后再求导，掉下来的依旧是 $k$，乘出精确 $k^2$！", 26, G)
        txt(540, 856, "算子 $x\\frac{d}{dx}$ 重复 $m$ 次，即可生成任意 $k^m C_n^k$", 26, M)
    else:
        txt(540, 174, "交叉验算 ($n=6$)：$k(k-1)C_6^k + k C_6^k = k^2 C_6^k$", 28, W)
        n_val = 6
        x0, y0, x1, y1 = 155, 240, 965, 745
        X = lambda k: x0 + ((k + 0.6) / 7.2) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 320.0) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(k), str(k)) for k in range(n_val + 1)],
            [(Y_(v), str(v)) for v in (0, 80, 160, 240, 320)],
            xlabel="项序 $k$", ylabel="各项贡献",
        )
        p_bar = ease((now - cue(6) + 0.15) / 0.8)
        bw = 26
        for k in range(1, n_val + 1):
            cx = X(k)
            v1 = k * mm.comb(n_val, k) * p_bar
            v2 = k * (k - 1) * mm.comb(n_val, k) * p_bar
            vt = (k * k) * mm.comb(n_val, k) * p_bar
            # Left stacked bar: k(k-1)C_6^k (O) + k C_6^k (B)
            d.rectangle((cx - bw - 2, Y_(v2), cx - 2, y1), fill=O)
            d.rectangle((cx - bw - 2, Y_(v2 + v1), cx - 2, Y_(v2)), fill=B)
            # Right bar: k^2 C_6^k (G)
            d.rectangle((cx + 2, Y_(vt), cx + bw + 2, y1), fill=G)

        draw_card(174, 248, 565, 368, fill=CARD2, outline=SEP, radius=12, width=2)
        d.rectangle((192, 266, 214, 284), fill=O)
        txt(226, 275, r"$k(k-1)C_6^k$ (和 $= 480$)", 22, O, anchor="lm")
        d.rectangle((192, 300, 214, 318), fill=B)
        txt(226, 309, r"$k\,C_6^k$ (和 $= 192$)", 22, B, anchor="lm")
        d.rectangle((192, 334, 214, 352), fill=G)
        txt(226, 343, r"$k^2 C_6^k$ (和 $= 672$)", 22, G, anchor="lm")
        txt(540, 856, "堆叠柱与右柱逐项等高：$480 + 192 = 672$ 完美自洽", 26, M)


# =============================================================================
# Scene 06: Extension 2 — Probability Generating Functions (Binomial & Geometric)
# =============================================================================
def draw_ch06(q, now, cue):
    x0, y0, x1, y1 = 155, 240, 965, 745
    if now < cue(6) - 0.15:
        n_val, p_val = 10, 0.35
        mu = n_val * p_val
        var = n_val * p_val * (1.0 - p_val)
        sd = math.sqrt(var)
        txt(540, 174, "二项分布 $X\\sim B(10, 0.35)$：母函数秒出均值与方差", 28, W)
        X = lambda k: x0 + ((k + 0.6) / 11.2) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 0.30) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(k), str(k)) for k in range(n_val + 1)],
            [(Y_(v), f"{v:.2f}") for v in (0.0, 0.06, 0.12, 0.18, 0.24, 0.30)],
            xlabel="成功次数 $k$", ylabel="$P(X=k)$",
        )
        # Shaded mu +/- sigma region when variance cue appears
        if now >= cue(4) - 0.15:
            a_sd = ease((now - cue(4) + 0.15) / 0.7)
            xl, xr = X(mu - sd), X(mu + sd)
            fill_poly_alpha([(xl, y0 + 28), (xr, y0 + 28), (xr, y1), (xl, y1)], G, 0.16 * a_sd)
            dashed_line([(xl, y0 + 28), (xl, y1)], G, 2, 8, 6)
            dashed_line([(xr, y0 + 28), (xr, y1)], G, 2, 8, 6)

        p_bars = ease((now - cue(1) + 0.2) / 0.9)
        for k in range(n_val + 1):
            cx = X(k)
            prob = mm.binom_pmf(n_val, p_val, k) * p_bars
            col = P if abs(k - mu) <= sd else B
            d.rectangle((cx - 21, Y_(prob), cx + 21, y1), fill=col)

        if now >= cue(2) - 0.15:
            dashed_line([(X(mu), y0 + 22), (X(mu), y1)], Y, 4, 12, 8)
            draw_card(585, 250, 955, 314, fill=CARD2, outline=Y, radius=12, width=2)
            txt(770, 282, r"$E(X)=G'(1)=3.5$", 24, Y)

        if now >= cue(4) - 0.15:
            draw_card(585, 330, 955, 434, fill=CARD2, outline=G, radius=12, width=2)
            txt(770, 362, r"$D(X) = npq = 2.275$", 24, G)
            txt(770, 402, r"$\sigma \approx 1.51$", 23, G)
        txt(540, 856, "把概率装进 $G(x)=(px+q)^n$，一次求导得均值，二次算子得方差", 25, M)
    else:
        p_val = 0.4
        txt(540, 174, "几何分布 $X\\sim \\mathrm{Ge}(0.4)$：部分和收敛至 $E(X)=2.5$", 28, W)
        X = lambda k: x0 + ((k - 0.3) / 14.8) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 2.8) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(k), str(k)) for k in (1, 3, 5, 7, 9, 11, 13)],
            [(Y_(v), f"{v:.1f}") for v in (0.0, 0.7, 1.4, 2.1, 2.8)],
            xlabel="截断项数 $N$ / 次数 $k$", ylabel="部分期望和 $S_N$",
        )
        # Asymptote 1/p = 2.5
        dashed_line([(x0, Y_(2.5)), (x1, Y_(2.5))], G, 3, 12, 8)
        txt(X(11.0), Y_(2.66), r"$E(X)=\frac{1}{p}=2.5$", 25, G)

        p_g = ease((now - cue(6) + 0.15) / 1.4)
        # PMF bars scaled x3 for clear visibility at bottom
        for k in range(1, 15):
            prob = mm.geom_pmf(p_val, k)
            h_val = prob * 2.2 * p_g
            d.rectangle((X(k) - 14, Y_(h_val), X(k) + 14, y1), fill="#264054", outline=O, width=2)

        # Partial expectation sum curve
        ks = list(range(1, 15))
        n_show = max(2, int(len(ks) * p_g))
        pts = [(X(k), Y_(mm.geom_partial_mean(p_val, k))) for k in ks[:n_show]]
        line(pts, O, 5)
        for px, py in pts[::2]:
            dot(px, py, O, 6)

        draw_card(480, 470, 945, 595, fill=CARD2, outline=G, radius=12, width=2)
        txt(712, 508, r"公比 $x = 1-p = 0.6$", 25, W)
        txt(712, 554, r"$|x|<1 \Rightarrow$ 幂级数严格收敛！", 25, G)
        txt(540, 856, "几何分布期望即第 1 题在 $n\\to\\infty$、$|x|<1$ 时的精确极限", 25, M)


# =============================================================================
# Scene 07: Extension 3 — Polynomial Double Root Tangency Animation (n = 5)
# =============================================================================
def draw_ch07(q, now, cue):
    n_val = 5
    txt(540, 174, "几何直觉：$P(x) = x^5 + ax + b$ 在 $x=1$ 处与横轴相切", 28, W)
    x0, y0, x1, y1 = 155, 240, 965, 745
    xmin, xmax = 0.25, 1.52
    ymin, ymax = -1.6, 2.4
    X = lambda v: x0 + ((v - xmin) / (xmax - xmin)) * (x1 - x0)
    Y_ = lambda v: y1 - ((v - ymin) / (ymax - ymin)) * (y1 - y0)
    draw_axes(
        x0, y0, x1, y1,
        [(X(v), f"{v:.1f}") for v in (0.4, 0.7, 1.0, 1.3, 1.5)],
        [(Y_(v), f"{v:g}") for v in (-1.0, 0.0, 1.0, 2.0)],
        xlabel="$x$", ylabel="$P(x)$", zero_y=Y_(0.0),
    )

    # Sweep parameter a while keeping P(1) = 1 + a + b = 0 -> b = -1 - a
    if now < cue(4):
        phase = clamp01((now - cue(1)) / max(0.5, cue(4) - cue(1)))
        # Swing across -2.0 -> -7.0 -> -3.2 to show crossing with nonzero slope
        a_val = -2.0 - 3.8 * math.sin(phase * math.pi * 0.85)
    else:
        t_lock = ease((now - cue(4)) / 1.1)
        a_start = -2.0 - 3.8 * math.sin(0.85 * math.pi)
        a_val = a_start + (-5.0 - a_start) * t_lock
    b_val = -1.0 - a_val
    slope = mm.poly_div_deriv(1.0, n_val, a_val)
    locked = abs(a_val + 5.0) < 0.08

    # Always show faint reference target curve a=-5, b=4 once cue(3) starts
    xs = [xmin + (xmax - xmin) * i / 200 for i in range(201)]
    if now >= cue(3):
        pts_ref = [(X(v), Y_(mm.poly_div(v, n_val, -5.0, 4.0))) for v in xs if ymin <= mm.poly_div(v, n_val, -5.0, 4.0) <= ymax]
        dashed_line(pts_ref, "#2C4939", 3, 10, 8)

    # Active curve P(x)
    c_col = G if locked else R
    pts = [(X(v), Y_(mm.poly_div(v, n_val, a_val, b_val))) for v in xs if ymin - 0.05 <= mm.poly_div(v, n_val, a_val, b_val) <= ymax + 0.05]
    line(pts, c_col, 5)

    # Tangent line at (1, 0)
    dx_t = 0.34
    t_pts = []
    for sgn in (-1, 1):
        xv = 1.0 + sgn * dx_t
        yv = slope * (xv - 1.0)
        yv = max(ymin, min(ymax, yv))
        t_pts.append((X(xv), Y_(yv)))
    dashed_line(t_pts, Y, 4, 12, 8)
    dot(X(1.0), Y_(0.0), Y, 10)
    ring(X(1.0), Y_(0.0), c_col, 16, 3)

    # Live status telemetry box (static MathJax labels + fast plain numeric readouts)
    draw_card(182, 256, 635, 412, fill=CARD2, outline=c_col, radius=12, width=2)
    txt(206, 290, "$a =$", 25, W, anchor="lm")
    txt(262, 290, f"{a_val:.2f},", 25, W, anchor="lm")
    txt(372, 290, "$b =$", 25, W, anchor="lm")
    txt(428, 290, f"{b_val:.2f}", 25, W, anchor="lm")
    txt(206, 334, r"$P(1) = 1 + a + b = 0$  (过点 $(1,0)$)", 24, B, anchor="lm")
    if locked:
        txt(206, 378, r"$P'(1) = 0$  (锁定相切二重根！)", 24, G, anchor="lm")
    else:
        txt(206, 378, r"$P'(1) =$", 24, R, anchor="lm")
        txt(308, 378, f"{slope:+.2f}", 24, R, anchor="lm")
        txt(394, 378, r"$\neq 0$ (仅单根穿过)", 24, R, anchor="lm")
    txt(540, 856, "单根穿过横轴，二重根必须与横轴相切：$P(1)=P'(1)=0$", 26, M)


# =============================================================================
# Scene 08: Extension 4 — 3-Stage Operator Cascade for n = 5
# =============================================================================
def draw_ch08(q, now, cue):
    n_val = 5
    txt(540, 174, "三阶算子跃升 ($n=5$)：$G_5 \\to S_5^{(1)} \\to S_5^{(2)}$", 29, W)
    x0, y0, x1, y1 = 155, 240, 965, 745
    xmin, xmax = -0.65, 1.12
    ymin, ymax = 0.0, 72.0
    X = lambda v: x0 + ((v - xmin) / (xmax - xmin)) * (x1 - x0)
    Y_ = lambda v: y1 - ((v - ymin) / (ymax - ymin)) * (y1 - y0)
    draw_axes(
        x0, y0, x1, y1,
        [(X(v), f"{v:g}") for v in (-0.5, 0.0, 0.5, 1.0)],
        [(Y_(v), str(v)) for v in (0, 15, 30, 45, 60)],
        xlabel="$x$", ylabel="求和值", zero_x=X(0.0),
    )
    xs = [xmin + (xmax - xmin) * i / 200 for i in range(201)]

    # Stage 0: G_5(x)
    pts0 = [(X(v), Y_(mm.geom_sum(n_val, v))) for v in xs if 0 <= mm.geom_sum(n_val, v) <= ymax]
    dashed_line(pts0, B, 3, 10, 8)

    # Stage 1: S_5^(1)(x)
    if now >= cue(3) - 0.15:
        p1 = ease((now - cue(3) + 0.15) / 0.9)
        pts1 = [(X(v), Y_(mm.sum_ag1_closed(n_val, v))) for v in xs[: max(2, int(len(xs) * p1))] if 0 <= mm.sum_ag1_closed(n_val, v) <= ymax]
        line(pts1, Y, 4)

    # Stage 2: S_5^(2)(x)
    if now >= cue(4) - 0.15:
        p2 = ease((now - cue(4) + 0.15) / 1.0)
        pts2 = [(X(v), Y_(mm.sum_ag2_closed(n_val, v))) for v in xs[: max(2, int(len(xs) * p2))] if 0 <= mm.sum_ag2_closed(n_val, v) <= ymax]
        line(pts2, R, 5)

    # Infinite series limit (1+x)/(1-x)^3 for |x| < 1
    if now >= cue(7) - 0.15:
        pts_inf = [(X(v), Y_(mm.sum_ag2_inf(v))) for v in xs if v <= 0.72 and 0 <= mm.sum_ag2_inf(v) <= ymax]
        dashed_line(pts_inf, P, 3, 10, 7)

    # Legend card top-left
    draw_card(178, 254, 620, 405, fill=CARD2, outline=SEP, radius=12, width=2)
    leg = [
        (B, r"$G_5(x)=\sum x^k$ ($x=1\Rightarrow 6$)"),
        (Y, r"$S_5^{(1)}(x)=\sum k x^{k-1}$ ($x=1\Rightarrow 15$)"),
        (R, r"$S_5^{(2)}(x)=\sum k^2 x^{k-1}$ ($x=1\Rightarrow 55$)"),
        (P, r"无穷级数 $\frac{1+x}{(1-x)^3}$ ($|x|<1$)"),
    ]
    for idx, (col, lbl) in enumerate(leg):
        ly = 278 + idx * 35
        line([(194, ly), (226, ly)], col, 4)
        txt(238, ly, lbl, 21, col, anchor="lm")

    # Key check dots
    if now >= cue(5) - 0.15:
        dot(X(0.5), Y_(8.8125), Y, 8)
        txt(X(0.5) - 14, Y_(8.8125) - 24, r"$(0.5,\, 8.8125)$", 22, Y, anchor="rm")
    if now >= cue(6) - 0.15:
        px1, py1 = X(1.0), Y_(55.0)
        dashed_line([(px1, y1), (px1, py1)], G, 2, 7, 6)
        ring(px1, py1, G, 13, 4)
        dot(px1, py1, R, 6)
        draw_card(725, py1 - 52, 958, py1 - 8, fill=CARD2, outline=G, radius=10, width=2)
        txt(841, py1 - 30, r"$x\to 1:\; 55$", 23, G)
    txt(540, 856, "无需连做两次错位相减；算子流水线直接写出封闭式", 26, M)


# =============================================================================
# Scene 09: Extension 5 — Stacked Polynomial Area Under (1+x)^4
# =============================================================================
def draw_ch09(q, now, cue):
    n_val = 4
    x0, y0, x1, y1 = 155, 240, 965, 745
    if now < cue(6) - 0.15:
        txt(540, 174, "定积分几何解剖：$\\int_0^1 (1+x)^4\\,dx = \\sum_{k=0}^4 \\frac{C_4^k}{k+1}$", 28, W)
        X = lambda v: x0 + (v / 1.05) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 17.5) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(v), f"{v:.1f}") for v in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)],
            [(Y_(v), str(v)) for v in (0, 4, 8, 12, 16)],
            xlabel="$x$", ylabel="$y$",
        )
        xs = [i / 140.0 for i in range(141)]
        cols = [B, G, Y, O, P]
        # Cumulative stacked polynomial terms: sum_{j=0}^k C(4,j) x^j
        p_fill = ease((now - cue(3) + 0.15) / 1.6)
        n_layers = max(0, min(5, int(math.ceil(p_fill * 5.0))))
        for k in range(n_layers):
            layer_a = clamp01(p_fill * 5.0 - k)
            lo = [sum(mm.comb(n_val, j) * (v ** j) for j in range(k)) for v in xs]
            hi = [lo[i] + mm.comb(n_val, k) * (xs[i] ** k) for i in range(len(xs))]
            poly = [(X(xs[i]), Y_(lo[i])) for i in range(len(xs))] + [
                (X(xs[i]), Y_(hi[i])) for i in range(len(xs) - 1, -1, -1)
            ]
            fill_poly_alpha(poly, cols[k], 0.42 * layer_a)
            line([(X(xs[i]), Y_(hi[i])) for i in range(len(xs))], cols[k], 2)

        # Outer envelope (1+x)^4
        pts_env = [(X(v), Y_((1 + v) ** 4)) for v in xs]
        line(pts_env, W, 5)
        dashed_line([(X(1.0), y1), (X(1.0), Y_(16.0))], W, 2, 8, 6)

        # Stacked areas legend card in upper-left empty area
        draw_card(178, 254, 575, 466, fill=CARD2, outline=SEP, radius=12, width=2)
        items = [
            (B, r"$k=0:\; \int_0^1 1\,dx = 1.0$"),
            (G, r"$k=1:\; \int_0^1 4x\,dx = 2.0$"),
            (Y, r"$k=2:\; \int_0^1 6x^2 dx = 2.0$"),
            (O, r"$k=3:\; \int_0^1 4x^3 dx = 1.0$"),
            (P, r"$k=4:\; \int_0^1 x^4 dx = 0.2$"),
        ]
        for idx, (col, lbl) in enumerate(items):
            ly = 278 + idx * 36
            d.rectangle((196, ly - 9, 218, ly + 9), fill=col)
            txt(230, ly, lbl, 22, col, anchor="lm")

        if now >= cue(5) - 0.15:
            draw_card(178, 480, 575, 550, fill="#11221A", outline=G, radius=12, width=2)
            txt(376, 515, r"总面积 $= \frac{2^5-1}{5} = \frac{31}{5} = 6.2$", 25, G)
        txt(540, 856, "曲线下的总面积被无缝切分成 5 块，每块正是 $\\frac{1}{k+1}C_4^k$", 25, M)
    else:
        txt(540, 174, "换区间 $[-1, 0]$：交替倒数和 $\\int_{-1}^0 (1+x)^4 dx = \\frac{1}{5}$", 28, W)
        X = lambda v: x0 + ((v + 1.05) / 2.15) * (x1 - x0)
        Y_ = lambda v: y1 - (v / 17.5) * (y1 - y0)
        draw_axes(
            x0, y0, x1, y1,
            [(X(v), f"{v:g}") for v in (-1.0, -0.5, 0.0, 0.5, 1.0)],
            [(Y_(v), str(v)) for v in (0, 4, 8, 12, 16)],
            xlabel="$x$", ylabel="$y$", zero_x=X(0.0),
        )
        xs_pos = [i / 100.0 for i in range(101)]
        xs_neg = [-1.0 + i / 100.0 for i in range(101)]
        # Faint [0,1] area
        poly_pos = [(X(0.0), y1)] + [(X(v), Y_((1 + v) ** 4)) for v in xs_pos] + [(X(1.0), y1)]
        fill_poly_alpha(poly_pos, B, 0.18)
        # Highlighted [-1,0] area
        p_neg = ease((now - cue(6) + 0.15) / 0.8)
        poly_neg = [(X(-1.0), y1)] + [(X(v), Y_((1 + v) ** 4)) for v in xs_neg] + [(X(0.0), y1)]
        fill_poly_alpha(poly_neg, P, 0.65 * p_neg)
        line([(X(v), Y_((1 + v) ** 4)) for v in xs_neg + xs_pos], W, 5)
        draw_card(182, 260, 625, 395, fill=CARD2, outline=P, radius=12, width=2)
        txt(404, 302, r"区间 $[-1,0]$ 面积 $= \frac{1}{4+1} = 0.2$", 26, P)
        txt(404, 352, r"$1 - \frac{4}{2} + \frac{6}{3} - \frac{4}{4} + \frac{1}{5} = 0.2$", 25, G)
        arrow(404, 405, X(-0.22), Y_(0.35), P, 4, 12)
        txt(540, 856, "只需改积分上下限，同一母函数立即秒杀交替倒数和", 26, M)


# =============================================================================
# Scene 10: Grand Unification — Wide Master Table (x = 64..1240)
# =============================================================================
def draw_ch10(q, now, cue):
    txt(652, 174, "生成函数与微积分算子全景对照表", 31, W)
    tx0, ty0, tx1, ty1 = 64, 212, 1240, 842
    draw_card(tx0, ty0, tx1, ty1, fill=CARD, outline=SEP, radius=14, width=2)

    # Columns: x_left, width, title
    cols = [
        (64, 180, "题型"),
        (244, 215, "母函数 $f(x)$"),
        (459, 200, "微积分算子"),
        (659, 175, "取值 / 区间"),
        (834, 406, "封闭结论"),
    ]
    # Header bar
    hdr_h = 64
    d.rounded_rectangle((tx0, ty0, tx1, ty0 + hdr_h), radius=14, fill="#122031")
    d.rectangle((tx0, ty0 + hdr_h - 14, tx1, ty0 + hdr_h), fill="#122031")
    line([(tx0, ty0 + hdr_h), (tx1, ty0 + hdr_h)], B, 2)
    for cx0, cw, title in cols:
        txt(cx0 + cw / 2, ty0 + hdr_h / 2, title, 25, B)
        if cx0 > tx0:
            line([(cx0, ty0), (cx0, ty1)], SEP, 2)

    rows_data = [
        ("差比求和", r"$\frac{1-x^{n+1}}{1-x}$", r"$\frac{d}{dx}$", r"$x\neq 1$", r"$\frac{1-(n+1)x^n+nx^{n+1}}{(1-x)^2}$", B),
        ("一次组合", r"$(1+x)^n$", r"$\frac{d}{dx}$", r"$x=1$", r"$n\,2^{n-1}$", G),
        ("二次组合", r"$(1+x)^n$", r"$(x\frac{d}{dx})^2$", r"$x=1$", r"$n(n+1)2^{n-2}$", Y),
        ("泰勒 / 重根", r"$P(x)$", r"$\frac{d^k}{dx^k}$", r"$x=x_0$", r"$a_k = \frac{P^{(k)}(x_0)}{k!}$", P),
        ("二项分布", r"$(px+q)^n$", r"$G',\; xG'$", r"$x=1$", r"$E=np,\; D=npq$", B),
        ("几何分布", r"$\frac{1}{1-x}$", r"$\frac{d}{dx}$", r"$x=1-p$", r"$E=\frac{1}{p}\;(|x|<1)$", O),
        ("分母组合", r"$(1+x)^n$", r"$\int_0^1 dx$", r"$[0, 1]$", r"$\frac{2^{n+1}-1}{n+1}$", G),
    ]

    row_h = (ty1 - (ty0 + hdr_h)) / len(rows_data)
    # Animated highlight sweep across rows during narration
    hi_idx = -1
    if now >= cue(2):
        frac = clamp01((now - cue(2)) / max(1.0, cue(6) - cue(2)))
        hi_idx = min(len(rows_data) - 1, int(frac * len(rows_data)))

    for r_i, (c0, c1, c2, c3, c4, accent) in enumerate(rows_data):
        ry0 = ty0 + hdr_h + r_i * row_h
        ry1 = ry0 + row_h
        rmid = (ry0 + ry1) / 2
        if r_i == hi_idx:
            d.rectangle((tx0 + 2, ry0 + 1, tx1 - 2, ry1 - 1), fill="#132234")
            d.rectangle((tx0 + 2, ry0 + 1, tx0 + 10, ry1 - 1), fill=accent)
        elif r_i % 2 == 1:
            d.rectangle((tx0 + 2, ry0 + 1, tx1 - 2, ry1 - 1), fill="#080F18")
        if r_i > 0:
            line([(tx0, ry0), (tx1, ry0)], GRID, 2)
        vals = [c0, c1, c2, c3, c4]
        for ci, ((cx0, cw, _), val) in enumerate(zip(cols, vals)):
            col_c = accent if ci in (0, 4) else W
            fsz = 24 if ci == 0 else 23 if ci == 4 else 24
            txt(cx0 + cw / 2, rmid, val, fsz, col_c, max_w=cw - 16)

    txt(652, 868, r"一法通百题：升维打包成函数 $\to$ 选微积分算子 $\to$ 特值收割答案", 25, M)


SCENE_DRAWERS = {
    1: draw_ch01,
    2: draw_ch02,
    3: draw_ch03,
    4: draw_ch04,
    5: draw_ch05,
    6: draw_ch06,
    7: draw_ch07,
    8: draw_ch08,
    9: draw_ch09,
    10: draw_ch10,
}


def frame(s, now):
    global im, d
    im = Image.new("RGB", (1920, 1080), BG)
    d = ImageDraw.Draw(im)

    k = int(s["kind"])
    q = clamp01((now - s["start"]) / max(1e-6, s["end"] - s["start"]))

    def cue(j):
        return s["cues"][min(j, len(s["cues"]) - 1)]["start"]

    # Header
    txt(100, 72, "%02d" % k, 39, B)
    draw_rich(960, 72, s["title"], 48, W, max_w=1600)
    line([(65, 124), (1855, 124)], SEP, 2)

    # Left panel
    SCENE_DRAWERS[k](q, now, cue)

    # Right derivation panel
    flist = FORMS[k - 1]
    starts = STARTS[k - 1]
    panel_cx = 1565 if k == 10 else 1465
    max_fw = 560 if k == 10 else 760
    tex_sz = 34 if k == 8 else 36 if k in (5, 6, 9) else 38 if k == 10 else 40
    n_f = len(flist)
    y_top, y_bot = 215, 825
    step_y = (y_bot - y_top) / max(1, n_f - 1)

    for j, (formula, col) in enumerate(flist):
        t_start = cue(starts[j])
        alpha = clamp01((now - t_start + 0.15) / 0.55)
        if alpha <= 0.01:
            continue
        pic = tex.tex_img(formula, tex_sz, ImageColor.getrgb(col), display=True, scale=1)
        if pic.width > max_fw:
            pic = pic.resize((max_fw, max(2, round(pic.height * max_fw / pic.width))), Image.Resampling.LANCZOS)
        if alpha < 0.99:
            pic = pic.copy()
            pic.putalpha(pic.getchannel("A").point(lambda v: int(v * alpha)))
        fy = y_top + j * step_y + 18 * (1.0 - alpha)
        im.paste(pic, (int(round(panel_cx - pic.width / 2)), int(round(fy - pic.height / 2))), pic)

    # Bottom subtitle
    for c_item in s["cues"]:
        if c_item["start"] <= now < c_item["end"]:
            draw_rich(960, 970, c_item["text"], 42, W, max_w=1800)
            break

    # Progress bar
    line([(70, 1045), (1850, 1045)], "#23313E", 4)
    line([(70, 1045), (70 + 1780 * q, 1045)], B, 4)
    return im


def render_cover():
    global im, d
    im = Image.new("RGB", (1920, 1080), BG)
    d = ImageDraw.Draw(im)

    txt(960, 100, "求导妙解数学题：从笔记本三题到生成函数", 58, W)
    txt(960, 174, "差比求和 · 二项式加权 · 泰勒展开 · 期望方差 · 多项式重根 · 逆向定积分", 31, B)
    line([(90, 222), (1830, 222)], SEP, 3)

    # Left visual: 3-stage operator cascade plot (n=5)
    n_val = 5
    x0, y0, x1, y1 = 155, 295, 985, 868
    xmin, xmax = -0.6, 1.10
    ymin, ymax = 0.0, 68.0
    X = lambda v: x0 + ((v - xmin) / (xmax - xmin)) * (x1 - x0)
    Y_ = lambda v: y1 - ((v - ymin) / (ymax - ymin)) * (y1 - y0)
    draw_axes(
        x0, y0, x1, y1,
        [(X(v), f"{v:g}") for v in (-0.5, 0.0, 0.5, 1.0)],
        [(Y_(v), str(v)) for v in (0, 15, 30, 45, 60)],
        xlabel="$x$", ylabel="算子跃升曲线 ($n=5$)", zero_x=X(0.0),
    )
    xs = [xmin + (xmax - xmin) * i / 220 for i in range(221)]
    dashed_line([(X(v), Y_(mm.geom_sum(n_val, v))) for v in xs if mm.geom_sum(n_val, v) <= ymax], B, 4, 12, 8)
    line([(X(v), Y_(mm.sum_ag1_closed(n_val, v))) for v in xs if mm.sum_ag1_closed(n_val, v) <= ymax], Y, 6)
    line([(X(v), Y_(mm.sum_ag2_closed(n_val, v))) for v in xs if mm.sum_ag2_closed(n_val, v) <= ymax], R, 6)
    dashed_line([(X(v), Y_(mm.sum_ag2_inf(v))) for v in xs if v <= 0.72 and mm.sum_ag2_inf(v) <= ymax], P, 4, 10, 8)
    ring(X(1.0), Y_(55.0), G, 15, 4)
    dot(X(1.0), Y_(55.0), R, 7)
    txt(570, 995, "青虚线 $G_n(x)$   ·   金实线 $G_n'(x)$   ·   红实线 $(xG_n'(x))'$", 28, M)

    cover_forms = [
        (r"\frac{d}{dx}(x^k) = k\,x^{k-1}\;\;\Longrightarrow\;\; \sum k C_n^k = n\,2^{n-1}", B, 42),
        (r"(x f'(x))'\big|_{x=1} \;\;\Longrightarrow\;\; \sum k^2 C_n^k = n(n+1)2^{n-2}", Y, 42),
        (r"G(x) = (px+q)^n \;\;\Longrightarrow\;\; E=np,\;\; D=npq", P, 42),
        (r"\int_0^1 (1+x)^n\,dx = \sum_{k=0}^n \frac{C_n^k}{k+1} = \frac{2^{n+1}-1}{n+1}", G, 42),
    ]
    for idx, (f_tex, col, fsz) in enumerate(cover_forms):
        pic = tex.tex_img(f_tex, fsz, ImageColor.getrgb(col), display=True, scale=1)
        if pic.width > 790:
            pic = pic.resize((790, round(pic.height * 790 / pic.width)), Image.Resampling.LANCZOS)
        fy = 355 + idx * 175
        im.paste(pic, (int(1465 - pic.width / 2), int(fy - pic.height / 2)), pic)

    im.save("封面.png")
    im.save("cover.jpg", quality=95)
    print("Saved 封面.png & cover.jpg")


def stamp(t):
    m = round(t * 1000)
    return "%02d:%02d:%02d,%03d" % (m // 3600000, m // 60000 % 60, m // 1000 % 60, m % 1000)


def audio(scenes):
    with wave.open("build/voice.wav", "wb") as w, open("求导妙解数学题.srt", "w", encoding="utf-8") as sub:
        w.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        n = 0
        for s in scenes:
            for a in s["cues"]:
                n += 1
                print(n, stamp(a["start"]) + " --> " + stamp(a["end"]), srt_text(a["text"]), "", sep="\n", file=sub)
                w.writeframes(b"\0\0" * max(0, round(24000 * a["start"]) - w.tell()))
                w.writeframes(
                    subprocess.check_output(
                        ["ffmpeg", "-loglevel", "error", "-i", a["file"], "-ar", "24000", "-ac", "1", "-f", "s16le", "-"]
                    )
                )
        w.writeframes(b"\0\0" * max(0, round(24000 * scenes[-1]["end"]) - w.tell()))


def precompile_all(scenes):
    precompile_forms()
    all_subs = [c["text"] for s in scenes for c in s["cues"]]
    all_titles = [s["title"] for s in scenes]
    precompile_rich_texts(all_subs, sizes=(42,), colors=(W,))
    precompile_rich_texts(all_titles, sizes=(48,), colors=(W,))


if __name__ == "__main__":
    scenes = json.load(open("build/timeline.json", encoding="utf-8"))
    precompile_all(scenes)
    if "subcheck" in sys.argv:
        cues = [c["text"] for s in scenes for c in s["cues"]]
        for c in cues:
            srt_text(c)
        cols = 2
        rows = (len(cues) + cols - 1) // cols
        cell_w, cell_h = 960, 76
        sheet = Image.new("RGB", (cell_w * cols, cell_h * rows), BG)
        dr = ImageDraw.Draw(sheet)
        for idx, text in enumerate(cues):
            img = rich_text_img(text, 42, W, max_w=1800)
            sc = img.resize((round(img.width * 0.48), round(img.height * 0.48)), Image.Resampling.LANCZOS)
            cx = (idx % cols) * cell_w + cell_w // 2
            cy = (idx // cols) * cell_h + cell_h // 2
            sheet.paste(sc, (cx - sc.width // 2, cy - sc.height // 2), sc)
            dr.line(
                [((idx % cols) * cell_w, (idx // cols + 1) * cell_h - 1), ((idx % cols + 1) * cell_w, (idx // cols + 1) * cell_h - 1)],
                fill=GRID,
                width=1,
            )
        sheet.save("build/subcheck.png")
        print(f"Saved build/subcheck.png ({len(cues)} cues, all SRT verified)")
    elif "preview" in sys.argv:
        grid = Image.new("RGB", (1280, 360 * 5), BG)
        for idx, s in enumerate(scenes):
            z = frame(s, s["start"] + 0.84 * (s["end"] - s["start"]))
            grid.paste(z.resize((640, 360), Image.Resampling.LANCZOS), (idx % 2 * 640, idx // 2 * 360))
        grid.save("build/check.jpg", quality=93)
        render_cover()
        # Multi-act snapshots for visual inspection
        frame(scenes[0], scenes[0]["cues"][4]["start"] + 1.2).save("build/ch01_act1.png")
        frame(scenes[0], scenes[0]["cues"][6]["start"] + 1.5).save("build/ch01_act2.png")
        frame(scenes[2], scenes[2]["cues"][5]["start"] + 1.2).save("build/ch03_act1.png")
        frame(scenes[2], scenes[2]["cues"][6]["start"] + 1.2).save("build/ch03_act2.png")
        frame(scenes[4], scenes[4]["cues"][4]["start"] + 1.2).save("build/ch05_act1.png")
        frame(scenes[4], scenes[4]["cues"][6]["start"] + 1.2).save("build/ch05_act2.png")
        frame(scenes[5], scenes[5]["cues"][4]["start"] + 1.2).save("build/ch06_act1.png")
        frame(scenes[5], scenes[5]["cues"][7]["start"] + 1.2).save("build/ch06_act2.png")
        frame(scenes[8], scenes[8]["cues"][5]["start"] + 1.2).save("build/ch09_act1.png")
        frame(scenes[8], scenes[8]["cues"][6]["start"] + 1.2).save("build/ch09_act2.png")
        frame(scenes[9], scenes[9]["cues"][4]["start"] + 1.2).save("build/ch10_table.png")
        print("Saved build/check.jpg, multi-act snapshots, and cover.jpg")
