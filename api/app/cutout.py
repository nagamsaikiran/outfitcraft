"""Turns a photo of clothing into a clean picture with no background."""

import hashlib
import io
import os
import urllib.request
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime
from PIL import Image, ImageOps

from app.storage import data_dir

# IS-Net from https://github.com/xuebinqin/DIS (Apache 2.0), in ONNX format.
MODEL_URL = (
    "https://github.com/danielgatis/rembg/releases/download/v0.0.0/"
    "isnet-general-use.onnx"
)
MODEL_SHA256 = "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"
# The model was made for the larger size. The smaller one needs a third of the
# memory and half the time, and finds clothing about as well.
ORIGINAL_INPUT = 1024
MODEL_INPUT = 768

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
def _model() -> onnxruntime.InferenceSession:
    path = data_dir() / "models" / f"isnet-{MODEL_INPUT}.onnx"
    if not path.exists():
        prepare_model(path)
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


def prepare_model(path: Path) -> None:
    """Download the model, and make it work on smaller pictures."""
    import onnx
    from onnx import numpy_helper

    with urllib.request.urlopen(MODEL_URL) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != MODEL_SHA256:
        raise RuntimeError("The background removal model is corrupted.")
    graph = (model := onnx.load_from_string(content)).graph

    # The other outputs are only useful for training.
    del graph.output[1:]
    for picture in (graph.input[0], graph.output[0]):
        for side in picture.type.tensor_type.shape.dim[2:]:
            side.dim_value = MODEL_INPUT
    # Between its layers, the model enlarges to sizes that are written into it.
    made_by = {node.output[0]: node for node in graph.node}
    for resize in (node for node in graph.node if node.op_type == "Resize"):
        for name in made_by[resize.input[3]].input:
            if made_by[name].op_type == "Constant":
                size = made_by[name].attribute[0].t
                smaller = numpy_helper.to_array(size) * MODEL_INPUT // ORIGINAL_INPUT
                size.CopyFrom(numpy_helper.from_array(smaller, size.name))

    path.parent.mkdir(parents=True, exist_ok=True)
    weights = f"{path.stem}.weights"
    (path.parent / weights).unlink(missing_ok=True)
    partial = path.with_suffix(".partial")
    onnx.save(model, partial, save_as_external_data=True, location=weights)
    os.replace(partial, path)


def find_clothing(photo: Image.Image) -> Image.Image:
    """Return a mask of the photo: white on the clothing, black elsewhere."""
    resized = photo.resize((MODEL_INPUT, MODEL_INPUT), Image.Resampling.LANCZOS)
    pixels = np.asarray(resized, dtype=np.float32) / 255 - 0.5
    with _model_lock:
        model = _model()
        [masks] = model.run(
            None, {model.get_inputs()[0].name: pixels.transpose(2, 0, 1)[None]}
        )
    mask = masks[0, 0]
    spread = max(float(np.ptp(mask)), 1e-6)
    confidence = (mask - mask.min()) / spread
    # Drop faint guesses, such as shadows, and keep a soft edge.
    levels = np.clip((confidence - 0.25) / 0.5, 0, 1) * 255
    return Image.fromarray(levels.astype(np.uint8)).resize(
        photo.size, Image.Resampling.LANCZOS
    )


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
    _model()
