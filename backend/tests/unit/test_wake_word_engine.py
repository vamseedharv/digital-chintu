"""Unit tests for `resolve_model_file` (051_Browser_Wake_Word). The real
ImportError fail-soft path is exercised directly — `openwakeword` genuinely
isn't installed in this dev/CI venv (see backend/pyproject.toml's `voice`
extra). The key-resolution logic itself is exercised via a small fake
module injected into `sys.modules`, so no real ONNX files are needed."""

import sys
import types
from pathlib import Path

import pytest

from app.core.voice.engine import ModelUnavailable, resolve_model_file


def test_resolve_model_file_fails_soft_when_openwakeword_is_not_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A `None` entry in sys.modules forces a real ImportError on `import
    # openwakeword`, deterministically — this venv actually has the real
    # `voice` extras installed (unlike most of this dev/CI setup's other
    # assumptions), so this can't rely on real absence like sibling tests
    # elsewhere in the suite do.
    monkeypatch.setitem(sys.modules, "openwakeword", None)

    with pytest.raises(ModelUnavailable, match="not installed"):
        resolve_model_file("melspectrogram", None)


@pytest.fixture
def fake_openwakeword(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> types.ModuleType:
    """Injects a minimal fake `openwakeword`/`openwakeword.utils` into
    `sys.modules`, mirroring just enough of the real package's shape
    (`FEATURE_MODELS`, `get_pretrained_model_paths`, `utils.download_models`)
    for `resolve_model_file`'s own resolution logic to run against real
    files on disk — without needing the real (large, network-downloaded)
    ONNX models."""
    melspec_path = tmp_path / "melspectrogram.onnx"
    embedding_path = tmp_path / "embedding_model.onnx"
    hey_jarvis_path = tmp_path / "hey_jarvis_v0.1.onnx"
    for path in (melspec_path, embedding_path, hey_jarvis_path):
        path.write_bytes(b"fake-onnx-bytes")

    fake_module = types.ModuleType("openwakeword")
    fake_module.FEATURE_MODELS = {  # type: ignore[attr-defined]
        "melspectrogram": {"model_path": str(tmp_path / "melspectrogram.tflite")},
        "embedding": {"model_path": str(tmp_path / "embedding_model.tflite")},
    }
    fake_module.get_pretrained_model_paths = lambda framework: [str(hey_jarvis_path)]  # type: ignore[attr-defined]

    fake_utils_module = types.ModuleType("openwakeword.utils")
    download_calls: list[list[str]] = []

    def _fake_download_models(model_names: list[str]) -> None:
        download_calls.append(model_names)

    fake_utils_module.download_models = _fake_download_models  # type: ignore[attr-defined]
    fake_module.utils = fake_utils_module  # type: ignore[attr-defined]
    fake_module.download_calls = download_calls  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "openwakeword", fake_module)
    monkeypatch.setitem(sys.modules, "openwakeword.utils", fake_utils_module)
    return fake_module


def test_resolve_model_file_resolves_a_feature_model(fake_openwakeword: types.ModuleType) -> None:
    path = resolve_model_file("melspectrogram", None)

    assert path.name == "melspectrogram.onnx"
    assert path.exists()


def test_resolve_model_file_resolves_the_classifier_by_substring_match(
    fake_openwakeword: types.ModuleType,
) -> None:
    path = resolve_model_file("classifier", "hey_jarvis")

    assert path.name == "hey_jarvis_v0.1.onnx"
    assert fake_openwakeword.download_calls == [["hey_jarvis"]]


def test_resolve_model_file_requires_a_model_name_for_the_classifier(
    fake_openwakeword: types.ModuleType,
) -> None:
    with pytest.raises(ModelUnavailable, match="model name is required"):
        resolve_model_file("classifier", None)


def test_resolve_model_file_fails_soft_for_an_unresolvable_model_name(
    fake_openwakeword: types.ModuleType,
) -> None:
    # Mirrors the real "chintu" case — a WakeWordModel enum value with no
    # matching pretrained file (see docs/features/051_Browser_Wake_Word.md).
    with pytest.raises(ModelUnavailable, match="could not find pretrained model"):
        resolve_model_file("classifier", "chintu")


def test_resolve_model_file_rejects_an_unknown_key(fake_openwakeword: types.ModuleType) -> None:
    with pytest.raises(ModelUnavailable, match="unknown wake-word model key"):
        resolve_model_file("not-a-real-key", None)
