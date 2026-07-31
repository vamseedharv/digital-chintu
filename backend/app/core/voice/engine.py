"""Wraps openWakeWord model inference. Lazily imports `openwakeword` (an
optional `voice` extra, see backend/pyproject.toml) so importing this
module never fails on a machine without it installed — see
docs/features/011_Wake_Word.md.

`WakeWordProvider` (052_Cloud_Voice_Endpoints) is a narrow `Protocol`
extracted around `WakeWordEngine`'s existing public surface — a pure typing
boundary, not a behavior change. Deliberately *not* the same interface a
client-side (browser) wake-word implementation would satisfy: this
Protocol's `detect()` is a synchronous, per-frame call inside a long-running
server-side listen loop (`WakeWordRuntime._listen_loop`), a fundamentally
different lifecycle from 051_Browser_Wake_Word's client-side detection
(per-utterance, HTTP-triggered via `POST /wake-word/trigger-client`). See
docs/features/052_Cloud_Voice_Endpoints.md's Design Decision 4 for why these
stay two concepts sharing a name rather than one forced interface."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.voice.audio import FRAME_SAMPLES

_FEATURE_MODEL_KEYS = {"melspectrogram", "embedding"}


@dataclass(frozen=True)
class Detection:
    model: str
    confidence: float


class ModelUnavailable(Exception):
    """Raised when the detection engine can't be constructed — library not
    installed, or the model files couldn't be downloaded/loaded (e.g. no
    network on first run). Always caught one level up
    (WakeWordRuntime.start()); must never crash the backend."""


class WakeWordProvider(Protocol):
    """Anything that can score one 80ms audio frame against a wake-word
    model. `frame` is raw PCM16 mono bytes, exactly `FRAME_SAMPLES` samples
    (see app/core/voice/audio.py) — matches `WakeWordEngine.detect`'s own
    contract, so `WakeWordRuntime._listen_loop` needs no changes regardless
    of which provider is configured."""

    def detect(self, frame: bytes) -> list[Detection]: ...


class WakeWordEngine:
    """Loads a single openWakeWord model and scores incoming audio frames
    against it. Satisfies `WakeWordProvider` structurally (no explicit
    inheritance needed — `Protocol` conformance is duck-typed) and is the
    default/only server-side implementation wired into `WakeWordRuntime`
    today."""

    def __init__(self, model_name: str, sensitivity: float) -> None:
        try:
            import openwakeword
            from openwakeword.model import Model
        except ImportError as exc:
            raise ModelUnavailable(
                "openwakeword/onnxruntime are not installed — run "
                "`pip install '.[voice]'` to enable wake-word detection"
            ) from exc

        try:
            openwakeword.utils.download_models([model_name])
            self._model = Model(wakeword_models=[model_name], inference_framework="onnx")
        except Exception as exc:
            raise ModelUnavailable(
                f"could not load wake-word model '{model_name}': {exc}"
            ) from exc

        self._model_name = model_name
        self._sensitivity = sensitivity

    def detect(self, frame: bytes) -> list[Detection]:
        import numpy as np

        pcm = np.frombuffer(frame, dtype=np.int16)
        if pcm.shape[0] != FRAME_SAMPLES:
            return []
        scores = self._model.predict(pcm)
        return [
            Detection(model=name, confidence=float(score))
            for name, score in scores.items()
            if score >= self._sensitivity
        ]


def resolve_model_file(key: str, model_name: str | None) -> Path:
    """Resolves the on-disk path of one of openWakeWord's ONNX model files,
    for 051_Browser_Wake_Word's model-serving endpoint (the browser needs
    the *same* files this server-side engine would load, to run the
    identical detection pipeline client-side). `key` is one of the two
    shared preprocessing stages ("melspectrogram", "embedding") or
    "classifier" (requires `model_name`, resolved via the same
    substring-match `openwakeword.model.Model.__init__` itself uses
    against `get_pretrained_model_paths("onnx")`, so a garbage/unsupported
    `model_name` — e.g. the non-functional `chintu` enum value, see
    docs/features/051_Browser_Wake_Word.md — fails the same way it would
    server-side).

    Downloads the files first if not already cached (idempotent — a no-op
    once cached). Raises `ModelUnavailable` (caught by the endpoint,
    surfaced as a 503) if `openwakeword` isn't installed, there's no
    network on a cold box, or the key/model_name doesn't resolve."""
    try:
        import openwakeword
        from openwakeword.utils import download_models
    except ImportError as exc:
        raise ModelUnavailable(
            "openwakeword/onnxruntime are not installed — run "
            "`pip install '.[voice]'` to enable wake-word model serving"
        ) from exc

    try:
        download_models([model_name] if model_name else [])
    except Exception as exc:
        raise ModelUnavailable(f"could not download wake-word models: {exc}") from exc

    if key in _FEATURE_MODEL_KEYS:
        path = Path(openwakeword.FEATURE_MODELS[key]["model_path"]).with_suffix(".onnx")
    elif key == "classifier":
        if not model_name:
            raise ModelUnavailable("a wake-word model name is required to resolve the classifier")
        pretrained_paths = openwakeword.get_pretrained_model_paths("onnx")
        matches = [p for p in pretrained_paths if model_name.replace(" ", "_") in Path(p).name]
        if not matches:
            raise ModelUnavailable(f"could not find pretrained model for model name '{model_name}'")
        path = Path(matches[0])
    else:
        raise ModelUnavailable(f"unknown wake-word model key '{key}'")

    if not path.exists():
        raise ModelUnavailable(f"model file not found on disk: {path}")
    return path
