import pytest
from PIL import Image

from app.colors import main_color


@pytest.mark.parametrize(
    ("cloth", "name"),
    [
        ("#101012", "black"),
        ("#fafafa", "white"),
        ("#1f2a4d", "navy"),
        ("#a9c8e6", "light blue"),
        ("#6b4a30", "brown"),
    ],
)
def test_plain_cloth_gets_its_color_name(cloth: str, name: str) -> None:
    assert main_color(Image.new("RGBA", (50, 50), cloth)) == name


def test_transparent_background_is_ignored() -> None:
    cutout = Image.new("RGBA", (100, 100), (255, 255, 255, 0))
    cutout.paste((178, 34, 40, 255), (40, 40, 60, 60))

    assert main_color(cutout) == "red"
