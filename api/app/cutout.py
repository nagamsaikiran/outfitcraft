"""Turns a photo of clothing into a clean picture with no background.

One model finds what the photo is of. When that is a person, a second one finds
the piece of clothing on them, and leaves out skin, hair and everything else.
"""

import hashlib
import io
import os
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime
from PIL import Image, ImageOps

from app.models import Part
from app.storage import data_dir

DOWNLOADS = "https://github.com/danielgatis/rembg/releases/download/v0.0.0"


@dataclass(frozen=True)
class Model:
    """A model in ONNX format. It is made to work on smaller pictures.

    That needs a fraction of the memory and time, and works about as well.
    """

    file: str
    sha256: str
    original_input: int
    input: int


# IS-Net from https://github.com/xuebinqin/DIS (Apache 2.0).
SUBJECT_MODEL = Model(
    file="isnet-general-use.onnx",
    sha256="60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
    original_input=1024,
    input=768,
)
# U2NET from https://github.com/levindabhi/cloth-segmentation (MIT).
GARMENT_MODEL = Model(
    file="u2net_cloth_seg.onnx",
    sha256="6d2cbc27bfbdc989e1fd325656d65902ecc6a3ccbe94b2d3655ec114efcb128e",
    original_input=768,
    input=384,
)

# What the garment model calls each part of an outfit.
GARMENT_NUMBERS = {Part.TOP: 1, Part.BOTTOM: 2, Part.ONE_PIECE: 3}
# A smaller part is more likely to be a mistake.
SMALLEST_GARMENT = 0.02

MAX_PIXELS = 50_000_000
ORIGINAL_SIZE = 1200
CUTOUT_SIZE = 800
CUTOUT_MARGIN = 48

_model_lock = Lock()


class UnreadablePhoto(ValueError):
    pass


def open_photo(content: bytes) -> Image.Image:
    """Read an uploaded photo, turned the right way up."""
    try:
        photo = Image.open(io.BytesIO(content), formats=["JPEG", "PNG", "WEBP"])
        if photo.width * photo.height > MAX_PIXELS:
            raise UnreadablePhoto("This photo is too large.")
        photo = ImageOps.exif_transpose(photo).convert("RGB")
    except (OSError, Image.DecompressionBombError) as error:
        raise UnreadablePhoto("This file is not a readable photo.") from error
    photo.thumbnail((ORIGINAL_SIZE, ORIGINAL_SIZE))
    return photo


@cache
def _open(model: Model) -> onnxruntime.InferenceSession:
    path = data_dir() / "models" / f"{Path(model.file).stem}-{model.input}.onnx"
    if not path.exists():
        prepare_model(model, path)
    # The weights stay in their file and are read from there when needed. The
    # last level of optimization would copy them all into memory.
    options = onnxruntime.SessionOptions()
    options.graph_optimization_level = (
        onnxruntime.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    )
    # A free server has a fraction of a processor, which more threads only waste.
    options.intra_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    return onnxruntime.InferenceSession(
        path, options, providers=["CPUExecutionProvider"]
    )


def prepare_model(source: Model, path: Path) -> None:
    """Download a model, and make it work on smaller pictures."""
    import onnx
    from onnx import numpy_helper

    with urllib.request.urlopen(f"{DOWNLOADS}/{source.file}") as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != source.sha256:
        raise RuntimeError(f"The model {source.file} is corrupted.")
    graph = (model := onnx.load_from_string(content)).graph

    # The other outputs are only useful for training.
    del graph.output[1:]
    for picture in (graph.input[0], graph.output[0]):
        for side in picture.type.tensor_type.shape.dim[2:]:
            side.dim_value = source.input
    # Between its layers, the model enlarges to sizes that are written into it.
    made_by = {node.output[0]: node for node in graph.node}
    for resize in (node for node in graph.node if node.op_type == "Resize"):
        for name in made_by[resize.input[3]].input:
            if made_by[name].op_type == "Constant":
                size = made_by[name].attribute[0].t
                smaller = (
                    numpy_helper.to_array(size) * source.input // source.original_input
                )
                size.CopyFrom(numpy_helper.from_array(smaller, size.name))

    path.parent.mkdir(parents=True, exist_ok=True)
    weights = f"{path.stem}.weights"
    (path.parent / weights).unlink(missing_ok=True)
    partial = path.with_suffix(".partial")
    onnx.save(model, partial, save_as_external_data=True, location=weights)
    os.replace(partial, path)


def find_clothing(photo: Image.Image) -> Image.Image:
    """Return a mask of the photo: white on the clothing, black elsewhere."""
    mask = _run(SUBJECT_MODEL, photo, average=0.5, spread=1)[0]
    spread = max(float(np.ptp(mask)), 1e-6)
    confidence = (mask - mask.min()) / spread
    # Drop faint guesses, such as shadows, and keep a soft edge.
    levels = np.clip((confidence - 0.25) / 0.5, 0, 1) * 255
    return _to_mask(levels, photo.size)


def find_garments(photo: Image.Image) -> dict[Part, Image.Image]:
    """Return a mask for each piece of clothing that someone is wearing."""
    scores = _run(
        GARMENT_MODEL,
        photo,
        average=np.array([0.485, 0.456, 0.406]),
        spread=np.array([0.229, 0.224, 0.225]),
    )
    kinds = scores.argmax(axis=0)
    return {
        part: _to_mask((kinds == number) * 255, photo.size)
        for part, number in GARMENT_NUMBERS.items()
        if (kinds == number).mean() >= SMALLEST_GARMENT
    }


def _run(model: Model, photo: Image.Image, average, spread) -> np.ndarray:
    resized = photo.resize((model.input, model.input), Image.Resampling.LANCZOS)
    pixels = (np.asarray(resized, dtype=np.float32) / 255 - average) / spread
    pixels = pixels.astype(np.float32).transpose(2, 0, 1)[None]
    with _model_lock:
        session = _open(model)
        [result] = session.run(None, {session.get_inputs()[0].name: pixels})
    return result[0]


def _to_mask(levels: np.ndarray, size: tuple[int, int]) -> Image.Image:
    mask = Image.fromarray(levels.astype(np.uint8))
    return mask.resize(size, Image.Resampling.LANCZOS)


def cut_out(photo: Image.Image, mask: Image.Image) -> Image.Image:
    """Keep the masked part of the photo, centered on a transparent square."""
    clothing = photo.convert("RGBA")
    clothing.putalpha(mask)
    clothing = clothing.crop(clothing_box(mask))

    room = CUTOUT_SIZE - 2 * CUTOUT_MARGIN
    clothing = ImageOps.contain(clothing, (room, room))
    square = Image.new("RGBA", (CUTOUT_SIZE, CUTOUT_SIZE))
    square.paste(
        clothing,
        (
            (CUTOUT_SIZE - clothing.width) // 2,
            (CUTOUT_SIZE - clothing.height) // 2,
        ),
    )
    return square


def crop_around(box: Sequence[int], photo: Image.Image) -> Image.Image:
    """Cut away the surroundings, leaving a little space around the clothing."""
    left, top, right, bottom = box
    space = max(right - left, bottom - top) // 12
    return photo.crop(
        (
            max(0, left - space),
            max(0, top - space),
            min(photo.width, right + space),
            min(photo.height, bottom + space),
        )
    )


def clothing_box(mask: Image.Image) -> tuple[int, int, int, int]:
    box = mask.point(lambda level: 255 if level > 25 else 0).getbbox()
    return box or (0, 0, *mask.size)


def to_webp(picture: Image.Image) -> bytes:
    output = io.BytesIO()
    picture.save(output, "WEBP", quality=82)
    return output.getvalue()


if __name__ == "__main__":
    for model in (SUBJECT_MODEL, GARMENT_MODEL):
        _open(model)
