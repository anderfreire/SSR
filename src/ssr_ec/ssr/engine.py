"""Embedding-based Semantic Similarity Rating (SSR) probability engine.

Implements the exact PyMC Labs / Colgate-Palmolive SSR formulation
(github.com/pymc-labs/semantic-similarity-rating, arXiv:2510.08338):
- Rescaled cosine similarity: gamma(r, l) = (1 + cos(r, l)) / 2 in [0, 1]
- Minimum-subtraction with Kronecker delta epsilon at argmin
- Vectorized power temperature scaling p^(1/T) (including T=0 one-hot)
"""

from typing import Literal

import numpy as np
from numpy.typing import NDArray
from sentence_transformers import SentenceTransformer

from ssr_ec.ssr.anchors import AnchorSet

LikertProbs = NDArray[np.float64]


def scale_pmfs(pmfs: NDArray[np.float64], temperature: float = 1.0) -> NDArray[np.float64]:
    """Vectorized temperature scaling over an (N, K) PMF matrix."""
    if temperature < 0:
        raise ValueError("temperature must be non-negative.")

    arr = np.asarray(pmfs, dtype=np.float64)
    if arr.ndim == 1:
        return np.asarray(scale_pmfs(arr[None, :], temperature)[0], dtype=np.float64)
    if arr.shape[0] == 0:
        return arr

    if temperature == 0.0:
        out = np.zeros_like(arr)
        out[np.arange(arr.shape[0]), np.argmax(arr, axis=1)] = 1.0
        uniform_rows = np.all(np.isclose(arr, arr[:, :1]), axis=1)
        out[uniform_rows] = arr[uniform_rows]
        return out

    if np.isclose(temperature, 1.0):
        return arr

    scaled = np.power(arr, 1.0 / temperature)
    return np.asarray(scaled / np.sum(scaled, axis=1, keepdims=True), dtype=np.float64)


def similarities_to_probs(
    sims: NDArray[np.float64],
    normalization: Literal["minmax", "softmax"] = "minmax",
    temperature: float = 1.0,
    epsilon: float = 0.0,
) -> LikertProbs:
    """Convert a 5-element similarity vector into a Likert PMF."""
    if sims.shape != (5,):
        raise ValueError(f"Expected 5 similarities, got shape {sims.shape}.")
    return np.asarray(
        similarities_matrix_to_probs(
            sims[None, :],
            normalization=normalization,
            temperature=temperature,
            epsilon=epsilon,
        )[0],
        dtype=np.float64,
    )


def similarities_matrix_to_probs(
    sims: NDArray[np.float64],
    normalization: Literal["minmax", "softmax"] = "minmax",
    temperature: float = 1.0,
    epsilon: float = 0.0,
) -> NDArray[np.float64]:
    """Vectorized conversion of an (N, 5) similarity matrix into Likert PMFs."""
    if sims.ndim != 2 or sims.shape[1] != 5:
        raise ValueError(f"Expected shape (N, 5), got {sims.shape}.")
    if temperature < 0:
        raise ValueError("temperature must be non-negative.")
    if epsilon < 0:
        raise ValueError("epsilon must be non-negative.")
    if sims.shape[0] == 0:
        return np.empty((0, 5), dtype=np.float64)

    if normalization == "minmax":
        sim_min = np.min(sims, axis=1, keepdims=True)
        numerator = sims - sim_min
        if epsilon > 0:
            min_idx = np.argmin(sims, axis=1)
            numerator[np.arange(sims.shape[0]), min_idx] += epsilon
        denominator = np.sum(sims, axis=1, keepdims=True) - 5.0 * sim_min + epsilon
        safe_zero = np.squeeze(denominator <= 1e-12, axis=1)
        pmf = np.divide(
            numerator,
            denominator,
            out=np.full_like(sims, 0.2, dtype=np.float64),
            where=~safe_zero[:, None],
        )
        return scale_pmfs(pmf, temperature=temperature)

    if temperature <= 0:
        raise ValueError("temperature must be positive for softmax normalization.")
    scaled = (sims - np.max(sims, axis=1, keepdims=True)) / temperature
    exp_s = np.exp(scaled)
    return np.asarray(exp_s / np.sum(exp_s, axis=1, keepdims=True), dtype=np.float64)


class SSREngine:
    """Compute Likert 1-5 probability distributions from free-text agent responses."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        anchor_sets: list[AnchorSet] | None = None,
        normalization: Literal["minmax", "softmax"] = "minmax",
        temperature: float = 1.0,
        epsilon: float = 0.0,
    ) -> None:
        if not anchor_sets:
            raise ValueError("At least one AnchorSet is required.")

        self.model = SentenceTransformer(model_name, device="cpu")
        self.anchor_sets = anchor_sets
        self.normalization = normalization
        self.temperature = temperature
        self.epsilon = epsilon

        self._anchor_embs: list[NDArray[np.float64]] = [
            np.asarray(
                self.model.encode(
                    list(aset.phrases),
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                ),
                dtype=np.float64,
            )
            for aset in self.anchor_sets
        ]

    def encode_responses(self, responses: list[str], batch_size: int = 64) -> NDArray[np.float64]:
        """Encode free-text responses once into L2-normalized embeddings."""
        if not responses:
            return np.empty((0, 0), dtype=np.float64)
        return np.asarray(
            self.model.encode(
                responses,
                batch_size=batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
            ),
            dtype=np.float64,
        )

    def score_embeddings(
        self,
        resp_embs: NDArray[np.float64],
        temperature: float | None = None,
        epsilon: float | None = None,
    ) -> NDArray[np.float64]:
        """Score precomputed response embeddings (fast for calibration grid sweeps)."""
        if resp_embs.shape[0] == 0:
            return np.empty((0, 5), dtype=np.float64)

        temp = self.temperature if temperature is None else temperature
        eps = self.epsilon if epsilon is None else epsilon
        accumulated = np.zeros((resp_embs.shape[0], 5), dtype=np.float64)

        for anchor_mat in self._anchor_embs:
            # Rescale cosine similarity from [-1, 1] to [0, 1]: (1 + cos) / 2
            sims = (1.0 + (resp_embs @ anchor_mat.T)) / 2.0
            accumulated += similarities_matrix_to_probs(
                sims,
                normalization=self.normalization,
                temperature=temp,
                epsilon=eps,
            )

        return accumulated / len(self._anchor_embs)

    def score_responses(self, responses: list[str], batch_size: int = 64) -> NDArray[np.float64]:
        """Return an (N, 5) matrix of Likert probabilities for N free-text responses."""
        if not responses:
            return np.empty((0, 5), dtype=np.float64)
        resp_embs = self.encode_responses(responses, batch_size=batch_size)
        return self.score_embeddings(resp_embs)

    @staticmethod
    def expected_rating(probs: NDArray[np.float64]) -> NDArray[np.float64]:
        """Compute expected Likert score E[X] in [1, 5] for each row."""
        scale = np.array([1.0, 2.0, 3.0, 4.0, 5.0], dtype=np.float64)
        return np.asarray(probs @ scale, dtype=np.float64)
