"""Deterministic unit tests for SSR probability mapping and Wasserstein validation."""

import numpy as np
import pytest

from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS
from ssr_ec.ssr.engine import similarities_to_probs
from ssr_ec.ssr.validation import validate_across_segments, validate_distribution


def test_anchors_have_five_levels() -> None:
    assert len(PURCHASE_INTENT_ANCHORS) >= 3
    for aset in PURCHASE_INTENT_ANCHORS:
        assert len(aset.phrases) == 5
        assert all(isinstance(p, str) and len(p) > 10 for p in aset.phrases)


def test_similarities_to_probs_minmax_sums_to_one() -> None:
    sims = np.array([0.1, 0.2, 0.3, 0.7, 0.5], dtype=np.float64)
    probs = similarities_to_probs(sims, normalization="minmax")
    assert probs.shape == (5,)
    assert np.isclose(np.sum(probs), 1.0, atol=1e-9)
    assert probs[0] == 0.0
    assert int(np.argmax(probs)) == 3


def test_similarities_to_probs_minmax_epsilon_and_temperature() -> None:
    sims = np.array([0.1, 0.2, 0.3, 0.7, 0.5], dtype=np.float64)
    p_base = similarities_to_probs(sims, normalization="minmax", temperature=1.0, epsilon=0.05)
    p_sharp = similarities_to_probs(sims, normalization="minmax", temperature=0.5, epsilon=0.05)
    p_flat = similarities_to_probs(sims, normalization="minmax", temperature=2.0, epsilon=0.05)
    p_zero = similarities_to_probs(sims, normalization="minmax", temperature=0.0, epsilon=0.05)
    assert p_base[0] > 0.0
    assert np.isclose(np.sum(p_sharp), 1.0, atol=1e-9)
    assert np.isclose(np.sum(p_flat), 1.0, atol=1e-9)
    assert p_sharp[3] > p_base[3] > p_flat[3]
    assert np.allclose(p_zero, np.array([0.0, 0.0, 0.0, 1.0, 0.0]))


def test_similarities_to_probs_equal_sims_returns_uniform() -> None:
    sims = np.full(5, 0.42, dtype=np.float64)
    probs = similarities_to_probs(sims, normalization="minmax")
    assert np.allclose(probs, np.full(5, 0.2))


def test_similarities_to_probs_softmax_sums_to_one() -> None:
    sims = np.array([0.1, 0.2, 0.4, 0.8, 0.3], dtype=np.float64)
    probs = similarities_to_probs(sims, normalization="softmax", temperature=0.1)
    assert np.isclose(np.sum(probs), 1.0, atol=1e-9)
    assert int(np.argmax(probs)) == 3


def test_validate_distribution_identical_is_zero() -> None:
    dist = np.array([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float64)
    report = validate_distribution(dist, dist)
    assert np.isclose(report.wasserstein_dist, 0.0, atol=1e-9)
    assert np.isclose(report.mae_mean, 0.0, atol=1e-9)


def test_validate_distribution_shifted_by_one() -> None:
    p_sim = np.array([0.0, 1.0, 0.0, 0.0, 0.0], dtype=np.float64)
    p_real = np.array([0.0, 0.0, 1.0, 0.0, 0.0], dtype=np.float64)
    report = validate_distribution(p_sim, p_real)
    assert np.isclose(report.wasserstein_dist, 1.0, atol=1e-9)
    assert np.isclose(report.mean_sim, 2.0)
    assert np.isclose(report.mean_real, 3.0)


def test_validate_across_segments_perfect_correlation() -> None:
    r, p_val = validate_across_segments([1.5, 2.5, 3.5, 4.5], [1.8, 2.8, 3.8, 4.8])
    assert r == pytest.approx(1.0, abs=1e-9)
    assert p_val < 0.01
