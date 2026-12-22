"""Glicko-2 (Glickman, "Example of the Glicko-2 system", 2013). One puzzle attempt is one rating period with one game."""
import math

SCALE = 173.7178
TAU = 0.5
START = (1200.0, 350.0, 0.06)        # SPEC §8: every category starts at 1200
MIN_RD = 45.0                        # keep the rating able to move, as Lichess does for puzzles


def _g(phi: float) -> float:
    return 1 / math.sqrt(1 + 3 * phi * phi / math.pi ** 2)


def _e(mu: float, mu_j: float, phi_j: float) -> float:
    return 1 / (1 + math.exp(-_g(phi_j) * (mu - mu_j)))


def rate(r: float, rd: float, vol: float, games: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """New (rating, rd, volatility) after one period; games are (opponent rating, opponent rd, score 0..1)."""
    mu, phi = (r - 1500) / SCALE, rd / SCALE
    if not games:
        return r, min(math.sqrt(phi * phi + vol * vol) * SCALE, 350.0), vol
    v_inv = 0.0
    delta_sum = 0.0
    for rj, rdj, s in games:
        mu_j, phi_j = (rj - 1500) / SCALE, rdj / SCALE
        e = _e(mu, mu_j, phi_j)
        v_inv += _g(phi_j) ** 2 * e * (1 - e)
        delta_sum += _g(phi_j) * (s - e)
    v = 1 / v_inv
    delta = v * delta_sum

    # volatility: Illinois algorithm (step 5 of the paper)
    a = math.log(vol * vol)

    def f(x: float) -> float:
        ex = math.exp(x)
        return ex * (delta * delta - phi * phi - v - ex) / (2 * (phi * phi + v + ex) ** 2) - (x - a) / TAU ** 2

    A = a
    if delta * delta > phi * phi + v:
        B = math.log(delta * delta - phi * phi - v)
    else:
        k = 1
        while f(a - k * TAU) < 0:
            k += 1
        B = a - k * TAU
    fA, fB = f(A), f(B)
    while abs(B - A) > 1e-6:
        C = A + (A - B) * fA / (fB - fA)
        fC = f(C)
        if fC * fB <= 0:
            A, fA = B, fB
        else:
            fA /= 2
        B, fB = C, fC
    vol2 = math.exp(A / 2)

    phi_star = math.sqrt(phi * phi + vol2 * vol2)
    phi2 = 1 / math.sqrt(1 / (phi_star * phi_star) + 1 / v)
    mu2 = mu + phi2 * phi2 * delta_sum
    return mu2 * SCALE + 1500, phi2 * SCALE, vol2


def expected(r: float, rd: float, rj: float, rdj: float) -> float:
    return _e((r - 1500) / SCALE, (rj - 1500) / SCALE, rdj / SCALE)
