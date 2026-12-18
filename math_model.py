"""Exact numerical & algebraic verification model for 《求导妙解数学题》."""

import math


def comb(n, k):
    return math.comb(n, k)


# ---------------------------------------------------------------------------
# 1. Notebook #1: First-order arithmetic-geometric sum S_n^(1)(x) = sum_{k=1}^n k x^{k-1}
# ---------------------------------------------------------------------------
def geom_sum(n, x):
    if abs(x - 1.0) < 1e-12:
        return float(n + 1)
    return (1.0 - x ** (n + 1)) / (1.0 - x)


def sum_ag1_direct(n, x):
    return sum(k * (x ** (k - 1)) for k in range(1, n + 1))


def sum_ag1_closed(n, x):
    if abs(x - 1.0) < 1e-9:
        return n * (n + 1) / 2.0
    return (1.0 - (n + 1) * (x ** n) + n * (x ** (n + 1))) / ((1.0 - x) ** 2)


# ---------------------------------------------------------------------------
# 2. Notebook #2 & Extension 1: Binomial weighted sums
# ---------------------------------------------------------------------------
def binom_sum_k_direct(n, x=1.0):
    return sum(k * comb(n, k) * (x ** (k - 1)) for k in range(1, n + 1))


def binom_sum_k_closed(n, x=1.0):
    return n * ((1.0 + x) ** (n - 1))


def binom_sum_k_k1_direct(n, x=1.0):
    return sum(k * (k - 1) * comb(n, k) * (x ** (k - 2)) for k in range(2, n + 1))


def binom_sum_k_k1_closed(n, x=1.0):
    if n < 2:
        return 0.0
    return n * (n - 1) * ((1.0 + x) ** (n - 2))


def binom_sum_k2_direct(n, x=1.0):
    return sum((k * k) * comb(n, k) * (x ** (k - 1)) for k in range(1, n + 1))


def binom_sum_k2_closed(n, x=1.0):
    if n == 1:
        return 1.0
    return n * ((1.0 + x) ** (n - 1)) + n * (n - 1) * x * ((1.0 + x) ** (n - 2))


def binom_sum_k2_at1(n):
    return n * (n + 1) * (2.0 ** (n - 2))


# ---------------------------------------------------------------------------
# 3. Notebook #3: Taylor expansion of P(x) = x^2 + x^10 around x = -1
# ---------------------------------------------------------------------------
def poly_nb3(x):
    return x ** 2 + x ** 10


def nb3_coeff(k):
    """Exact coefficient a_k in x^2 + x^10 = sum_{k=0}^{10} a_k (x+1)^k."""
    if k < 0 or k > 10:
        return 0
    # x^2 = ((x+1)-1)^2 = 1 - 2(x+1) + (x+1)^2
    c_quad = {0: 1, 1: -2, 2: 1}.get(k, 0)
    # x^10 = ((x+1)-1)^10 = sum C(10,k) (-1)^{10-k} (x+1)^k
    c_ten = comb(10, k) * ((-1) ** (10 - k))
    return c_quad + c_ten


def nb3_deriv_at_neg1(k):
    """P^{(k)}(-1) via direct differentiation of x^2 + x^10."""
    term2 = 0
    if k <= 2:
        term2 = (math.factorial(2) // math.factorial(2 - k)) * ((-1) ** (2 - k))
    term10 = 0
    if k <= 10:
        term10 = (math.factorial(10) // math.factorial(10 - k)) * ((-1) ** (10 - k))
    return term2 + term10


def nb3_taylor_partial(x, order):
    u = x + 1.0
    return sum(nb3_coeff(k) * (u ** k) for k in range(order + 1))


# ---------------------------------------------------------------------------
# 4. Extension 2: Probability distributions via PGF
# ---------------------------------------------------------------------------
def binom_pmf(n, p, k):
    return comb(n, k) * (p ** k) * ((1.0 - p) ** (n - k))


def binom_pgf(n, p, x):
    return (p * x + (1.0 - p)) ** n


def binom_mean_var_direct(n, p):
    ex = sum(k * binom_pmf(n, p, k) for k in range(n + 1))
    ex2 = sum((k * k) * binom_pmf(n, p, k) for k in range(n + 1))
    return ex, ex2 - ex * ex


def geom_pmf(p, k):
    return ((1.0 - p) ** (k - 1)) * p


def geom_partial_mean(p, N):
    return sum(k * geom_pmf(p, k) for k in range(1, N + 1))


# ---------------------------------------------------------------------------
# 5. Extension 3: Polynomial double root divisibility P(x) = x^n + a x + b
# ---------------------------------------------------------------------------
def poly_div(x, n, a, b):
    return (x ** n) + a * x + b


def poly_div_deriv(x, n, a):
    return n * (x ** (n - 1)) + a


def poly_div_quotient_exact(x, n):
    """Exact Q(x) such that x^n - n x + (n - 1) = (x - 1)^2 Q(x)."""
    return sum((n - 1 - j) * (x ** j) for j in range(n - 1))


# ---------------------------------------------------------------------------
# 6. Extension 4: Second-order arithmetic-geometric sum sum_{k=1}^n k^2 x^{k-1}
# ---------------------------------------------------------------------------
def sum_ag2_direct(n, x):
    return sum((k * k) * (x ** (k - 1)) for k in range(1, n + 1))


def sum_ag2_closed(n, x):
    if abs(x - 1.0) < 1e-7:
        return n * (n + 1) * (2 * n + 1) / 6.0
    num = (
        1.0
        + x
        - ((n + 1) ** 2) * (x ** n)
        + (2 * n * n + 2 * n - 1) * (x ** (n + 1))
        - (n * n) * (x ** (n + 2))
    )
    return num / ((1.0 - x) ** 3)


def sum_ag2_inf(x):
    return (1.0 + x) / ((1.0 - x) ** 3)


# ---------------------------------------------------------------------------
# 7. Extension 5: Integral binomial reciprocal sums
# ---------------------------------------------------------------------------
def binom_int_01_direct(n):
    return sum(comb(n, k) / (k + 1.0) for k in range(n + 1))


def binom_int_01_closed(n):
    return (2.0 ** (n + 1) - 1.0) / (n + 1.0)


def binom_int_neg10_direct(n):
    return sum(((-1) ** k) * comb(n, k) / (k + 1.0) for k in range(n + 1))


def binom_int_neg10_closed(n):
    return 1.0 / (n + 1.0)


if __name__ == "__main__":
    # Quick self-check of all concrete numbers used in narration
    print("NB1 n=6, x=0.5:", sum_ag1_direct(6, 0.5), sum_ag1_closed(6, 0.5))
    print("NB1 n=6, x=2.0:", sum_ag1_direct(6, 2.0), sum_ag1_closed(6, 2.0))
    print("NB1 n=6, x=1.0:", sum_ag1_direct(6, 1.0), sum_ag1_closed(6, 1.0))
    print("NB2 n=8:", binom_sum_k_direct(8, 1.0), binom_sum_k_closed(8, 1.0))
    print("NB3 coeffs:", [nb3_coeff(k) for k in range(11)])
    print("NB3 a_9:", nb3_coeff(9), nb3_deriv_at_neg1(9) / math.factorial(9))
    print("EXT1 n=6 k^2:", binom_sum_k2_direct(6, 1.0), binom_sum_k2_at1(6))
    print("EXT1 n=6 k(k-1):", binom_sum_k_k1_direct(6, 1.0), binom_sum_k_k1_closed(6, 1.0))
    print("EXT2 B(10,0.35):", binom_mean_var_direct(10, 0.35), (10 * 0.35, 10 * 0.35 * 0.65))
    print("EXT2 Ge(0.4) N=80:", geom_partial_mean(0.4, 80), 1.0 / 0.4)
    print("EXT4 n=5, x=0.5:", sum_ag2_direct(5, 0.5), sum_ag2_closed(5, 0.5))
    print("EXT4 n=5, x=1.0:", sum_ag2_direct(5, 1.0), sum_ag2_closed(5, 1.0))
    print("EXT4 inf x=0.5:", sum_ag2_inf(0.5))
    print("EXT5 n=4 [0,1]:", binom_int_01_direct(4), binom_int_01_closed(4))
    print("EXT5 n=4 [-1,0]:", binom_int_neg10_direct(4), binom_int_neg10_closed(4))
