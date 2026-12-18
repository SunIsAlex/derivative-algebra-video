"""Comprehensive numerical mathematics & MP4/SRT verification suite for 《求导妙解数学题》."""

import json
import math
import subprocess

import math_model as mm

tests = 0

# 1. Notebook #1: First-order arithmetic-geometric sum S_n^(1)(x) (600 points)
for n in range(1, 16):
    for j in range(40):
        x = -0.92 + 2.4 * j / 39.0
        if abs(x - 1.0) < 1e-4:
            x = 1.0
        direct = mm.sum_ag1_direct(n, x)
        closed = mm.sum_ag1_closed(n, x)
        tol = max(1e-8, abs(direct) * 1e-9)
        assert abs(direct - closed) < tol, (n, x, direct, closed)
        # Finite difference check against geom_sum(n, x)
        eps = 1e-6
        fd = (mm.geom_sum(n, x + eps) - mm.geom_sum(n, x - eps)) / (2 * eps)
        assert abs(fd - direct) < max(1e-4, abs(direct) * 1e-5), (n, x, fd, direct)
        tests += 1
# Limit check at x -> 1
for n in range(1, 25):
    lim_val = mm.sum_ag1_closed(n, 1.0 + 1e-6)
    exact_1 = n * (n + 1) / 2.0
    assert abs(lim_val - exact_1) / exact_1 < 1e-4
    tests += 1

# 2. Notebook #2 & Extension 1: Binomial weighted sums k, k(k-1), k^2, alternating (600 points)
for n in range(2, 22):
    for j in range(30):
        x = -1.5 + 3.0 * j / 29.0
        term_scale = max(1.0, max((k * k) * mm.comb(n, k) * (abs(x) ** (k - 1)) for k in range(1, n + 1)))
        d1, c1 = mm.binom_sum_k_direct(n, x), mm.binom_sum_k_closed(n, x)
        assert abs(d1 - c1) <= term_scale * 1e-12
        d2, c2 = mm.binom_sum_k_k1_direct(n, x), mm.binom_sum_k_k1_closed(n, x)
        assert abs(d2 - c2) <= term_scale * 1e-12
        dk2, ck2 = mm.binom_sum_k2_direct(n, x), mm.binom_sum_k2_closed(n, x)
        assert abs(dk2 - ck2) <= term_scale * 1e-12
        # Identity: sum k^2 C_n^k x^{k-1} = x * sum k(k-1) C_n^k x^{k-2} + sum k C_n^k x^{k-1}
        assert abs(dk2 - (x * d2 + d1)) <= term_scale * 1e-12
        tests += 1
for n in range(1, 25):
    assert abs(mm.binom_sum_k2_direct(n, 1.0) - mm.binom_sum_k2_at1(n)) < 1e-6
    if n >= 2:
        assert abs(mm.binom_sum_k_direct(n, -1.0)) < 1e-9
    if n >= 3:
        assert abs(mm.binom_sum_k2_direct(n, -1.0)) < 1e-9
    tests += 1

# 3. Notebook #3: Taylor expansion of x^2 + x^10 at x = -1 (500 points)
for k in range(11):
    assert mm.nb3_coeff(k) == mm.nb3_deriv_at_neg1(k) // math.factorial(k)
assert mm.nb3_coeff(0) == 2
assert mm.nb3_coeff(1) == -12
assert mm.nb3_coeff(2) == 46
assert mm.nb3_coeff(9) == -10
assert mm.nb3_coeff(10) == 1
for j in range(500):
    x = -2.2 + 3.4 * j / 499.0
    exact = mm.poly_nb3(x)
    taylor10 = mm.nb3_taylor_partial(x, 10)
    assert abs(exact - taylor10) <= max(1e-9, abs(exact) * 1e-11)
    tests += 1

# 4. Extension 2: Probability Generating Functions — Binomial & Geometric (500 points)
for n in range(1, 21):
    for j in range(1, 20):
        p = j / 20.0
        ex, var = mm.binom_mean_var_direct(n, p)
        assert abs(ex - n * p) < 1e-11
        assert abs(var - n * p * (1.0 - p)) < 1e-11
        # Check PGF at x=1 equals 1
        assert abs(mm.binom_pgf(n, p, 1.0) - 1.0) < 1e-12
        tests += 1
for j in range(1, 121):
    p = 0.08 + 0.90 * j / 120.0
    # Enough terms so truncation error < 1e-9
    N = max(50, int(math.ceil(35.0 / p)))
    approx_mean = mm.geom_partial_mean(p, N)
    assert abs(approx_mean - 1.0 / p) < 1e-7
    tests += 1

# 5. Extension 3: Polynomial double root divisibility x^n - n x + (n - 1) = (x - 1)^2 Q(x) (500 points)
for n in range(2, 17):
    a, b = -n, n - 1
    assert mm.poly_div(1.0, n, a, b) == 0.0
    assert mm.poly_div_deriv(1.0, n, a) == 0.0
    for j in range(35):
        x = -1.5 + 3.2 * j / 34.0
        lhs = mm.poly_div(x, n, a, b)
        rhs = ((x - 1.0) ** 2) * mm.poly_div_quotient_exact(x, n)
        assert abs(lhs - rhs) <= max(1e-9, abs(lhs) * 1e-11)
        tests += 1

# 6. Extension 4: Second-order arithmetic-geometric sum sum k^2 x^{k-1} (600 points)
for n in range(1, 16):
    for j in range(40):
        x = -0.88 + 2.2 * j / 39.0
        if abs(x - 1.0) < 1e-3:
            x = 1.0
        direct = mm.sum_ag2_direct(n, x)
        closed = mm.sum_ag2_closed(n, x)
        tol = max(1e-6, abs(direct) * 1e-8)
        assert abs(direct - closed) < tol, (n, x, direct, closed)
        tests += 1
# Limit check at x -> 1 & infinite series for |x| < 1
for n in range(1, 20):
    exact_sq = n * (n + 1) * (2 * n + 1) / 6.0
    assert abs(mm.sum_ag2_direct(n, 1.0) - exact_sq) < 1e-9
    tests += 1
for j in range(1, 40):
    x = -0.75 + 1.5 * j / 39.0
    assert abs(mm.sum_ag2_direct(120, x) - mm.sum_ag2_inf(x)) < 1e-8
    tests += 1

# 7. Extension 5: Definite integral reciprocal binomial sums (100 points)
for n in range(1, 51):
    assert abs(mm.binom_int_01_direct(n) - mm.binom_int_01_closed(n)) / mm.binom_int_01_closed(n) < 1e-11
    if n <= 28:  # avoid catastrophic cancellation in alternating sum for huge n
        assert abs(mm.binom_int_neg10_direct(n) - mm.binom_int_neg10_closed(n)) < 1e-7
    tests += 2

print(f"{tests} mathematical identity, derivative, limit, probability, and integral tests passed!")

# 8. MP4 / Audio / SRT verification
timeline = json.load(open("build/timeline.json", encoding="utf-8"))
probe = json.loads(subprocess.check_output("ffprobe -v error -show_streams -of json 求导妙解数学题.mp4".split()))
v, a = probe["streams"][:2]
assert (v["width"], v["height"], v["r_frame_rate"]) == (1920, 1080, "24/1")
assert abs(float(a["duration"]) - float(v["duration"])) < 0.15
assert abs(float(a["duration"]) - timeline[-1]["end"]) < 0.15

cues = [c for s in timeline for c in s["cues"]]
assert all(c["end"] < n["start"] for c, n in zip(cues, cues[1:]))
srt_content = open("求导妙解数学题.srt", encoding="utf-8").read()
assert srt_content.count("-->") == len(cues)
assert "$" not in srt_content and "\\" not in srt_content
print(f"Video verified: {len(cues)} cues, {v['nb_frames']} frames, v={v['duration']}s, a={a['duration']}s")

subprocess.run("ffmpeg -v error -xerror -i 求导妙解数学题.mp4 -f null -".split(), check=True)
print("Full FFmpeg decode test passed with zero errors!")
