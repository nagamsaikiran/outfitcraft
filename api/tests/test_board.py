import io

from PIL import Image, ImageDraw

from app.board import BACKDROP, SIZE, draw_board
from app.cutout import to_webp
from app.folding import fold
from app.items import ItemView
from app.models import Category
from app.outfits import Slot
from tests.conftest import add_item


def garment(size: tuple[int, int], color: str) -> Image.Image:
    """A plain block of cloth in the middle of an empty square."""
    picture = Image.new("RGBA", (800, 800))
    left, top = (800 - size[0]) // 2, (800 - size[1]) // 2
    box = (left, top, left + size[0] - 1, top + size[1] - 1)
    ImageDraw.Draw(picture).rectangle(box, fill=color)
    return picture


def test_a_shirt_is_folded_in_half() -> None:
    folded = fold(garment((600, 700), "white"), Category.SHIRT)
    assert 300 <= folded.width <= 330
    assert folded.height == 700


def test_trousers_are_folded_at_the_knee() -> None:
    folded = fold(garment((300, 700), "navy"), Category.TROUSERS)
    assert folded.height < 700 * 0.7
    assert folded.width < 300


def test_shoes_only_lose_the_space_around_them() -> None:
    assert fold(garment((500, 400), "black"), Category.SHOES).size == (500, 400)


def test_a_photo_with_its_background_stays_whole() -> None:
    photo = Image.new("RGB", (800, 800), "red")
    assert fold(photo, Category.SHIRT).size == (800, 800)


def test_board_shows_every_piece(sign_in) -> None:
    client = sign_in("sam")
    looks = {Slot.TOP: "red", Slot.BOTTOM: "blue", Slot.SHOES: "lime"}
    names = {Slot.TOP: "shirt", Slot.BOTTOM: "skirt", Slot.SHOES: "shoes"}
    outfit = {
        slot: ItemView.model_validate(add_item(client, category=name) | VERSION)
        for slot, name in names.items()
    }

    class Pictures:
        def read(self, item_id: str, kind: str) -> bytes:
            slot = next(s for s, item in outfit.items() if item.id == item_id)
            return to_webp(garment((400, 400), looks[slot]))

    board = Image.open(io.BytesIO(draw_board(outfit, Pictures())))

    assert board.size == (SIZE, SIZE)
    colors = {max(range(3), key=board.getpixel(at).__getitem__) for at in SPOTS}
    assert colors == {0, 1, 2}
    assert max(abs(a - b) for a, b in zip(board.getpixel((5, 5)), RGB, strict=True)) < 4


VERSION = {"photo_version": 1}
SPOTS = [(400, 300), (640, 200), (640, 700)]
RGB = tuple(bytes.fromhex(BACKDROP[1:]))


def test_the_folded_picture_is_only_for_its_owner(sign_in) -> None:
    owner = sign_in("sam")
    item = add_item(owner, category="shirt")
    picture = owner.get(item["folded_url"])
    assert picture.headers["Content-Type"] == "image/webp"
    assert Image.open(io.BytesIO(picture.content)).format == "WEBP"
    assert sign_in("alex").get(item["folded_url"]).status_code == 404
