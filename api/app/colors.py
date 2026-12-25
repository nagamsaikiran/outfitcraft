"""Names the main color of a piece of clothing."""

import numpy as np
from PIL import Image

PALETTE = {
    "black": (28, 28, 30),
    "gray": (135, 135, 138),
    "white": (242, 241, 238),
    "beige": (214, 196, 165),
    "brown": (105, 70, 45),
    "red": (178, 34, 40),
    "pink": (232, 160, 180),
    "orange": (225, 120, 45),
    "yellow": (235, 200, 70),
    "green": (55, 115, 70),
    "olive": (110, 110, 65),
    "light blue": (150, 190, 225),
    "blue": (45, 95, 180),
    "navy": (32, 42, 80),
    "purple": (110, 65, 140),
}


# People name dark or faded clothes by their hue, so brightness counts for less.
LIGHTNESS_WEIGHT = 0.5


def _color_position(rgb: np.ndarray) -> np.ndarray:
    """Place sRGB values in CIELAB, where nearby colors look alike."""
    channel = rgb / 255
    linear = np.where(
        channel <= 0.04045, channel / 12.92, ((channel + 0.055) / 1.055) ** 2.4
    )
    to_xyz = np.array(
        [
            [0.4124, 0.3576, 0.1805],
            [0.2126, 0.7152, 0.0722],
            [0.0193, 0.1192, 0.9505],
        ]
    )
    xyz = linear @ to_xyz.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    x, y, z = f[..., 0], f[..., 1], f[..., 2]
    return np.stack(
        [LIGHTNESS_WEIGHT * (116 * y - 16), 500 * (x - y), 200 * (y - z)], axis=-1
    )


def main_color(cutout: Image.Image) -> str:
    """Return the palette color that covers most of the visible pixels."""
    pixels = np.asarray(cutout.convert("RGBA").resize((96, 96))).reshape(-1, 4)
    visible = pixels[pixels[:, 3] > 200][:, :3].astype(float)
    if not len(visible):
        return "gray"

    palette = _color_position(np.array(list(PALETTE.values()), dtype=float))
    distances = np.linalg.norm(_color_position(visible)[:, None] - palette, axis=2)
    winner = np.bincount(distances.argmin(axis=1)).argmax()
    return list(PALETTE)[winner]
