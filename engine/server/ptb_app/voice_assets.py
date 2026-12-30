"""Speech-to-text files for the Record button of the Hermit app (hermit-app/index.html, script `hm-rec`).

The words are worked out in the person's own browser; the sound never reaches this server. The browser only asks for the program (the sealed Phantom
copy, engine/phantom/static/whisper) and for the speech and voice models, so the page's rules stay "this address only". A model is downloaded from
Hugging Face once per server, not once per device, and only the listed files of the listed models are ever served."""
from __future__ import annotations

import os, re, tempfile, urllib.request
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse

router = APIRouter()
PROGRAM = Path(__file__).resolve().parent.parent.parent / "phantom" / "static" / "whisper"
# Hermit's own, beside the sealed files and served as one of them: it says who is speaking while the recording runs (the same file as static/whisper/live.js in Phantom)
LIVE = Path(__file__).resolve().parent / "voice_live.js"
OWN = {"live.js": LIVE, "alert.js": Path(__file__).resolve().parent / "voice_alert.js", "report.js": Path(__file__).resolve().parent / "voice_report.js"}      # alert.js: heated moments while recording
FILES = {"worker.js": "text/javascript", "speakers.js": "text/javascript", "heard.js": "text/javascript", "transformers.js": "text/javascript",
         "ort-wasm-simd-threaded.mjs": "text/javascript", "ort-wasm-simd-threaded.wasm": "application/wasm"}
# the speech worker runs WebAssembly: its own rules allow that and nothing from another address
WORKER_RULES = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'"

# the same files as engine/phantom/whisper_models.py (that module needs Phantom's own settings to be imported)
SOURCE = "https://huggingface.co/"
_SPEECH = ("Xenova/whisper-tiny", "Xenova/whisper-base")
_SPEECH_FILES = ("config.json", "generation_config.json", "preprocessor_config.json", "tokenizer.json", "tokenizer_config.json", "normalizer.json",
                 "added_tokens.json", "special_tokens_map.json", "vocab.json", "merges.txt",
                 "onnx/encoder_model_quantized.onnx", "onnx/decoder_model_merged_quantized.onnx")
_VOICE = "onnx-community/wespeaker-voxceleb-resnet34-LM"
_VOICE_FILES = ("config.json", "preprocessor_config.json", "onnx/model_quantized.onnx")
_OVERLAP = "onnx-community/pyannote-segmentation-3.0"       # hears two people talking at once (MIT, 1.5 MB); voice_live.js


def _any(words) -> str:
    return "(?:" + "|".join(re.escape(w) for w in words) + ")"


WANTED = re.compile(_any(_SPEECH) + "/resolve/main/" + _any(_SPEECH_FILES) + "|" + _any((_VOICE, _OVERLAP)) + "/resolve/main/" + _any(_VOICE_FILES))


def folder() -> Path:
    given = (os.environ.get("FELIXA_WHISPER_DIR") or "").strip()
    if given: return Path(given)
    data = (os.environ.get("PTB_DATA_DIR") or "").strip()
    return (Path(data) if data else Path(tempfile.gettempdir()) / "hermit") / "whisper-models"


def model_file(path: str) -> Path | None:
    """The local copy of a model file, downloaded on first use; None when the path is not one we serve or the download fails."""
    if not WANTED.fullmatch(path): return None
    target = folder() / path
    if target.is_file(): return target
    part = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(SOURCE + path, headers={"User-Agent": "hermit-model-cache"}), timeout=60) as response, \
                tempfile.NamedTemporaryFile(dir=target.parent, prefix=".part-", delete=False) as out:
            part = Path(out.name)
            while True:
                block = response.read(1 << 20)
                if not block: break
                out.write(block)
        os.replace(part, target)
    except Exception:
        if part is not None: part.unlink(missing_ok=True)
        return None
    return target


def _missing() -> JSONResponse:
    return JSONResponse({"error": "not_found", "message": "There is no such file."}, status_code=404)


@router.api_route("/voice/static/whisper/{name}", methods=["GET", "HEAD"], include_in_schema=False)
def program(name: str):
    kind, file = ("text/javascript", OWN[name]) if name in OWN else (FILES.get(name), PROGRAM / name)
    if not kind or not file.is_file(): return _missing()
    headers = {"Content-Security-Policy": WORKER_RULES} if name == "worker.js" or name in OWN else {}
    return FileResponse(str(file), media_type=kind, headers=headers)


@router.api_route("/voice/whisper-models/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def model(path: str):
    found = model_file(path)
    if found is None: return _missing()
    return FileResponse(str(found), media_type="application/json" if path.endswith(".json") else "application/octet-stream",
                        headers={"Cache-Control": "private, max-age=31536000, immutable"})
