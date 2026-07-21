"""SSIM: structural similarity between a rendered screenshot and a mock."""
import numpy as np
import pytest
from PIL import Image

from mosaic_harness.ssim import ssim_score


def _img(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(arr.astype("uint8"))


def _card_like(shift: int = 0) -> np.ndarray:
    """A synthetic 'screen': light bg, dark header band, mid card block."""
    arr = np.full((200, 300), 240, dtype=np.uint8)
    arr[20 + shift : 50 + shift, 20:280] = 34  # header band
    arr[70 + shift : 160 + shift, 20:280] = 200  # card block
    return arr


def test_identical_images_score_one():
    img = _img(_card_like())
    assert ssim_score(img, img) == pytest.approx(1.0, abs=1e-6)


def test_unrelated_noise_scores_low():
    rng = np.random.default_rng(42)
    a = _img(_card_like())
    b = _img(rng.integers(0, 256, size=(200, 300)))
    assert ssim_score(a, b) < 0.35


def test_small_layout_shift_scores_between():
    a = _img(_card_like())
    b = _img(_card_like(shift=6))
    score = ssim_score(a, b)
    assert 0.35 < score < 0.995


def test_rgb_images_are_accepted():
    arr = _card_like()
    rgb = np.stack([arr, arr, arr], axis=-1)
    assert ssim_score(_img(rgb), _img(arr)) == pytest.approx(1.0, abs=1e-3)


def test_size_mismatch_raises():
    a = _img(_card_like())
    b = _img(_card_like()[:100, :150])
    with pytest.raises(ValueError, match="size"):
        ssim_score(a, b)
