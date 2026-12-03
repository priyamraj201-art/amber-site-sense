from __future__ import annotations

import pytest

from app import plates
from app.envelope import Envelope, ModelInfo, env, gate


def test_envelope_ok_requires_sources():
    with pytest.raises(ValueError):
        Envelope(status="ok", answer="x", confidence=1.0, needs_human=False, sources=[], model_info=ModelInfo(models=["r"]))


def test_envelope_needs_human_requires_action():
    with pytest.raises(ValueError):
        env("needs_human", "x", confidence=0.7, sources=[{"type": "po", "id": "1"}])
    e = env("needs_human", "x", confidence=0.7, human_action="check", sources=[{"type": "po", "id": "1"}])
    assert e.needs_human and e.human_action == "check"


def test_gate_thresholds():
    assert gate(0.95) == "ok"
    assert gate(0.90) == "ok"
    assert gate(0.75) == "needs_human"
    assert gate(0.59) == "unmatched"


def test_plate_normalise_and_format():
    assert plates.normalise("ky 01-ab 1234") == "KY01AB1234"
    assert plates.valid_format("KY01AB1234")


def test_plate_lookalike_distance():
    # O vs 0 is a look-alike substitution: cheap
    assert plates.weighted_distance("KYO1AB1234", "KY01AB1234") == pytest.approx(0.3)
    assert plates.weighted_distance("KY01AB1234", "KY02CD5678") > 3


def test_plate_best_match_unique_and_tie():
    cands = {"A": "KY01AB1234", "B": "KY02CD5678"}
    bid, d, margin = plates.best_match("KYO1AB1234", cands)
    assert bid == "A" and d <= 1.0 and margin >= 1.0
    # two near-identical expected plates -> ambiguous -> no match
    tie = {"A": "KY01AB1234", "B": "KY01AB1239"}
    bid, _, margin = plates.best_match("KY01AB1238", tie)  # 1 sub from each
    assert bid is None and margin < 1.0


def test_plate_hash_is_not_plate():
    h = plates.plate_hash("KY99ZZ0000")
    assert "KY99" not in h and len(h) >= 16
