"""Structural similarity (SSIM) between two images, numpy-only.

Standard SSIM (Wang et al. 2004) computed over uniform WINDOWxWINDOW windows
using integral images — deterministic, no scipy/scikit dependency.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

WINDOW = 7
K1, K2 = 0.01, 0.03
DYNAMIC_RANGE = 255.0


def _to_gray(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L"), dtype=np.float64)


def _window_means(arr: np.ndarray, w: int) -> np.ndarray:
    """Mean of every w×w window, via a padded cumulative sum (integral image)."""
    integral = np.zeros((arr.shape[0] + 1, arr.shape[1] + 1))
    integral[1:, 1:] = arr.cumsum(axis=0).cumsum(axis=1)
    sums = (
        integral[w:, w:] - integral[:-w, w:] - integral[w:, :-w] + integral[:-w, :-w]
    )
    return sums / (w * w)


def ssim_score(a: Image.Image, b: Image.Image) -> float:
    """Mean SSIM over the two images. 1.0 = identical structure."""
    if a.size != b.size:
        raise ValueError(f"image size mismatch: {a.size} vs {b.size}")
    x, y = _to_gray(a), _to_gray(b)
    if min(x.shape) < WINDOW:
        raise ValueError(f"images must be at least {WINDOW}px on each side")

    c1 = (K1 * DYNAMIC_RANGE) ** 2
    c2 = (K2 * DYNAMIC_RANGE) ** 2

    mu_x = _window_means(x, WINDOW)
    mu_y = _window_means(y, WINDOW)
    var_x = _window_means(x * x, WINDOW) - mu_x * mu_x
    var_y = _window_means(y * y, WINDOW) - mu_y * mu_y
    cov_xy = _window_means(x * y, WINDOW) - mu_x * mu_y

    ssim_map = ((2 * mu_x * mu_y + c1) * (2 * cov_xy + c2)) / (
        (mu_x * mu_x + mu_y * mu_y + c1) * (var_x + var_y + c2)
    )
    return float(ssim_map.mean())
