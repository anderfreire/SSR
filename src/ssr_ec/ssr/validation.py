"""Statistical validation metrics against Ground Truth surveys."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.stats import pearsonr, wasserstein_distance


@dataclass(frozen=True)
class ValidationReport:
    """Summary metrics comparing simulated vs. real Likert distributions."""

    wasserstein_dist: float
    mean_sim: float
    mean_real: float
    mae_mean: float


def validate_distribution(
    sim_probs: NDArray[np.float64],
    real_probs: NDArray[np.float64],
) -> ValidationReport:
    """Compare simulated vs. real 5-bin Likert distributions via Wasserstein-1."""
    if sim_probs.shape != (5,) or real_probs.shape != (5,):
        raise ValueError("Both sim_probs and real_probs must have shape (5,).")

    sim_sum = float(np.sum(sim_probs))
    real_sum = float(np.sum(real_probs))
    if sim_sum <= 0 or real_sum <= 0:
        raise ValueError("Probability distributions must have positive total weight.")

    scale = np.array([1.0, 2.0, 3.0, 4.0, 5.0], dtype=np.float64)
    p_sim = sim_probs / sim_sum
    p_real = real_probs / real_sum

    w_dist = float(wasserstein_distance(scale, scale, u_weights=p_sim, v_weights=p_real))
    mean_sim = float(np.dot(scale, p_sim))
    mean_real = float(np.dot(scale, p_real))

    return ValidationReport(
        wasserstein_dist=w_dist,
        mean_sim=mean_sim,
        mean_real=mean_real,
        mae_mean=abs(mean_sim - mean_real),
    )


def validate_across_segments(
    sim_means: list[float],
    real_means: list[float],
) -> tuple[float, float]:
    """Compute Pearson correlation (r, p_value) across demographic segments."""
    if len(sim_means) != len(real_means) or len(sim_means) < 2:
        raise ValueError("Need at least 2 paired segment means.")
    r, p_val = pearsonr(sim_means, real_means)
    return float(r), float(p_val)
