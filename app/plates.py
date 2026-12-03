"""Plate text normalisation, format checks, look-alike-aware matching and hashing (§7.3, §7.6)."""
from __future__ import annotations

import hashlib
import hmac
import re

from app.settings import site_secret

IN_RE = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{4}$")
BH_RE = re.compile(r"^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$")

_PAIRS = [("0", "O"), ("1", "I"), ("8", "B"), ("5", "S"), ("2", "Z"), ("6", "G"), ("4", "A"), ("7", "T")]
LOOKALIKE: set[frozenset[str]] = {frozenset(p) for p in _PAIRS}


def normalise(text: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())


def valid_format(plate: str) -> bool:
    p = normalise(plate)
    return bool(IN_RE.match(p) or BH_RE.match(p))


def sub_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    return 0.3 if frozenset((a, b)) in LOOKALIKE else 1.0


def weighted_distance(a: str, b: str) -> float:
    a, b = normalise(a), normalise(b)
    n, m = len(a), len(b)
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = float(i)
    for j in range(m + 1):
        d[0][j] = float(j)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1.0, d[i][j - 1] + 1.0, d[i - 1][j - 1] + sub_cost(a[i - 1], b[j - 1]))
    return round(d[n][m], 3)


def best_match(read: str, candidates: dict[str, str]) -> tuple[str | None, float, float]:
    """candidates: {booking_id: expected_plate}. Returns (booking_id|None, distance, margin).

    Match only if best distance <= 1.0 and unique (second best >= best + 1.0)."""
    if not candidates or not read:
        return None, 99.0, 0.0
    scored = sorted((weighted_distance(read, p), bid) for bid, p in candidates.items())
    best_d, best_id = scored[0]
    second = scored[1][0] if len(scored) > 1 else 99.0
    margin = round(second - best_d, 3)
    if best_d <= 1.0 and margin >= 1.0:
        return best_id, best_d, margin
    return None, best_d, margin


def plate_hash(plate: str) -> str:
    return hmac.new(site_secret(), normalise(plate).encode(), hashlib.sha256).hexdigest()


def pretty(plate: str) -> str:
    p = normalise(plate)
    m = re.match(r"^([A-Z]{2})([0-9]{1,2})([A-Z]{1,3})([0-9]{4})$", p)
    return " ".join(m.groups()) if m else p
