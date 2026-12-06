"""ONNX Runtime loader for a fine-tuned vision model.

Two exported shapes are supported, because they are the two a small team actually
produces from a Davanagere labelling round:

* **classification** - output rank 2, ``[1, n_classes]`` logits or probabilities,
  from an EfficientNet/MobileNet fine-tune. Category comes from the winning class;
  the severity cues degrade to a size-free estimate (documented below).
* **detection** - output rank 3, YOLOv8's ``[1, 4 + n_classes, n_boxes]``. The
  best box per class wins, and its area becomes the ``size`` cue, which is what
  makes severity meaningful for potholes and piles.

``app.vision.labels`` fixes the class order. A model trained with a different
order must ship its own JSON label file (``VISION_LABELS_PATH``); guessing would
silently relabel every verdict.

ONNX Runtime is imported lazily so a development machine without the wheel can
still run the heuristic model and the test suite.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.vision.types import CUE_NAMES, VisionCategory, VisionSignal

DEFAULT_INPUT_EDGE = 640
#: Classification models have no box, so size is assumed mid-scale: the score then
#: leans on the category's own cue weights instead of pretending to measure area.
CLASSIFICATION_SIZE_PRIOR = 0.5


class ModelError(RuntimeError):
    """The ONNX model file could not be loaded or produced an unusable output."""


def load_labels(path: str, expected: Sequence[VisionCategory]) -> tuple[VisionCategory, ...]:
    """Read a class-order file, or fall back to the built-in order.

    Args:
        path: JSON file holding a list of category values; empty means "default".
        expected: The built-in order used when ``path`` is empty.

    Returns:
        tuple[VisionCategory, ...]: Category per model class index.

    Raises:
        ModelError: The file is missing, is not a JSON list, or names a category
            this service does not know.
    """
    if not path.strip():
        return tuple(expected)
    labels_path = Path(path)
    if not labels_path.is_file():
        raise ModelError(f"label file not found: {labels_path}")
    try:
        raw = json.loads(labels_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelError(f"label file {labels_path} is not valid JSON") from exc
    if not isinstance(raw, list) or not raw:
        raise ModelError(f"label file {labels_path} must hold a non-empty list")

    labels: list[VisionCategory] = []
    known = {category.value: category for category in VisionCategory}
    for entry in raw:
        if not isinstance(entry, str) or entry not in known:
            raise ModelError(f"label file {labels_path} names an unknown category: {entry!r}")
        labels.append(known[entry])
    return tuple(labels)


def _softmax(logits: np.ndarray) -> np.ndarray:
    """Return a numerically stable softmax over a 1-D array."""
    shifted = logits - np.max(logits)
    exponentials = np.exp(shifted)
    return exponentials / np.sum(exponentials)


class OnnxVisionModel:
    """Run a fine-tuned YOLOv8 or classification ONNX file.

    Attributes:
        model_version: Label stored with every verdict.
    """

    def __init__(
        self,
        model_path: str,
        *,
        model_version: str,
        labels: Sequence[VisionCategory],
        input_edge: int = DEFAULT_INPUT_EDGE,
    ) -> None:
        """Load the ONNX file and resolve its input name.

        Args:
            model_path: Path to the ``.onnx`` artefact.
            model_version: Version label from settings or the filename.
            labels: Category per class index.
            input_edge: Square input size the model was exported with.

        Raises:
            ModelError: ONNX Runtime is unavailable, the file is missing, or the
                model exposes no usable input.
        """
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover - depends on the install
            raise ModelError("onnxruntime is not installed") from exc

        self.model_version = model_version
        self._labels = tuple(labels)
        self._input_edge = input_edge
        path = Path(model_path)
        if not path.is_file():
            raise ModelError(f"model file not found: {path}")
        try:
            self._session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        except Exception as exc:  # noqa: BLE001 - onnxruntime raises its own types
            raise ModelError(f"could not load {path}: {type(exc).__name__}") from exc
        self._input_name = self._session.get_inputs()[0].name

    def _tensor(self, image: Image.Image) -> np.ndarray:
        """Letterbox a photo into the model's NCHW float32 input.

        Args:
            image: Decoded RGB photo.

        Returns:
            np.ndarray: ``(1, 3, edge, edge)`` in 0..1.
        """
        resized = image.resize((self._input_edge, self._input_edge))
        array = np.asarray(resized, dtype=np.float32) / 255.0
        return np.transpose(array, (2, 0, 1))[np.newaxis, ...]

    def _classification_signal(self, output: np.ndarray) -> VisionSignal:
        """Turn a ``[1, n_classes]`` output into a signal."""
        scores_array = output[0].astype(np.float32)
        if np.any(scores_array < 0) or not np.isclose(float(np.sum(scores_array)), 1.0, atol=0.05):
            scores_array = _softmax(scores_array)

        scores: dict[VisionCategory, float] = {}
        for index, category in enumerate(self._labels):
            if index < scores_array.size:
                scores[category] = float(scores_array[index])
        top = max(scores.values()) if scores else 0.0
        ranking = sorted(scores.values(), reverse=True)
        gap = ranking[0] - ranking[1] if len(ranking) > 1 else ranking[0]

        # A classifier sees the whole frame, not a box, so it cannot measure how
        # much of the road is broken. The score still varies with category and
        # confidence instead of pretending to know the size.
        size = CLASSIFICATION_SIZE_PRIOR * top
        cues = dict(
            zip(
                CUE_NAMES,
                (size, top, top, top, top),
                strict=True,
            )
        )
        return VisionSignal(
            category_scores=scores,
            cues=cues,
            confidence=min(1.0, 0.6 * top + 2.0 * gap),
            model_version=self.model_version,
        )

    def _detection_signal(self, output: np.ndarray) -> VisionSignal:
        """Turn a YOLOv8 ``[1, 4 + n_classes, n]`` output into a signal.

        Args:
            output: Raw detection tensor.

        Returns:
            VisionSignal: Best box per class, with its area as the size cue.

        Raises:
            ModelError: The tensor does not look like a detection output.
        """
        tensor = output[0].astype(np.float32)
        if tensor.ndim != 2:
            raise ModelError("detection output must be rank 3: (1, 4 + n_classes, n_boxes)")
        if tensor.shape[0] > tensor.shape[1]:
            tensor = tensor.T  # tolerate (1, n_boxes, 4 + n_classes) exports
        class_count = tensor.shape[0] - 4
        if class_count <= 0:
            raise ModelError("detection output has no class scores")

        boxes = tensor[:4]
        class_scores = tensor[4:]
        scores: dict[VisionCategory, float] = {}
        areas: dict[VisionCategory, float] = {}
        for index, category in enumerate(self._labels[:class_count]):
            column = class_scores[index]
            best = int(np.argmax(column))
            scores[category] = float(column[best])
            width, height = float(boxes[2][best]), float(boxes[3][best])
            areas[category] = min(1.0, max(0.0, width * height))

        best_category = max(scores, key=lambda category: scores[category]) if scores else None
        area = areas.get(best_category, 0.0) if best_category else 0.0
        confidence = scores.get(best_category, 0.0) if best_category else 0.0
        cues = dict(
            zip(
                CUE_NAMES,
                (area, area, area, area, area),
                strict=True,
            )
        )
        return VisionSignal(
            category_scores=scores,
            cues=cues,
            confidence=float(confidence),
            model_version=self.model_version,
        )

    def predict(self, image: Image.Image) -> VisionSignal:
        """Run one photo through the model.

        Args:
            image: Decoded RGB photo.

        Returns:
            VisionSignal: Scores, cues and confidence.

        Raises:
            ModelError: The model produced an output this service cannot read.
        """
        outputs: list[Any] = self._session.run(None, {self._input_name: self._tensor(image)})
        if not outputs:
            raise ModelError("model returned no outputs")
        output = np.asarray(outputs[0])
        if output.ndim == 2:
            return self._classification_signal(output)
        if output.ndim == 3:
            return self._detection_signal(output)
        raise ModelError(f"unsupported model output rank {output.ndim}")
