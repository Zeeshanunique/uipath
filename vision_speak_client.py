"""Thin Orchestrator client for Vision Speak RPA."""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests
from deep_translator import GoogleTranslator
from dotenv import load_dotenv
from gtts import gTTS
from uipath.platform import UiPath

PROJECT_ROOT = Path(__file__).resolve().parent
AUTH_PATH = PROJECT_ROOT / ".uipath" / ".auth.json"
CLIENT_ID = "36dea5b8-e8bb-423d-8e7b-c808df8f1c00"

load_dotenv(PROJECT_ROOT / ".env", override=True)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

LANGUAGES = {
    "Spanish": "es-ES",
    "French": "fr-FR",
    "Hindi": "hi-IN",
    "German": "de-DE",
    "Kannada": "kn-IN",
    "Tamil": "ta-IN",
    "Telugu": "te-IN",
    "Malayalam": "ml-IN",
}

TERMINAL_JOB_STATES = {"successful", "faulted", "stopped", "suspended"}


@dataclass
class VisionSpeakResult:
    caption_english: str
    caption_translated: str
    audio_blob: str
    audio_bytes: bytes | None
    job_id: int
    image_blob: str
    caption_accuracy: float | None = None
    caption_accuracy_note: str | None = None


def _token_expiry(token: str) -> int:
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return int(json.loads(base64.urlsafe_b64decode(payload)).get("exp", 0))


def _refresh_access_token(refresh_token: str) -> dict[str, Any]:
    response = requests.post(
        "https://cloud.uipath.com/identity_/connect/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": CLIENT_ID,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _save_auth(data: dict[str, Any]) -> None:
    AUTH_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if AUTH_PATH.exists():
        existing = json.loads(AUTH_PATH.read_text())
    existing.update(data)
    AUTH_PATH.write_text(json.dumps(existing, indent=2))


def _load_token() -> str:
    """Always prefer .uipath/.auth.json over a stale .env token."""
    if not AUTH_PATH.exists():
        token = os.getenv("UIPATH_ACCESS_TOKEN")
        if not token:
            raise RuntimeError("Missing token. Run: uipath auth")
        os.environ["UIPATH_ACCESS_TOKEN"] = token
        return token

    auth = json.loads(AUTH_PATH.read_text())
    token = auth.get("access_token", "")
    refresh = auth.get("refresh_token", "")

    if token and _token_expiry(token) <= int(time.time()) + 60:
        if not refresh:
            raise RuntimeError("Access token expired. Run: uipath auth --force")
        refreshed = _refresh_access_token(refresh)
        token = refreshed["access_token"]
        auth.update(refreshed)
        _save_auth(auth)

    if not token:
        raise RuntimeError("Missing token. Run: uipath auth")

    os.environ["UIPATH_ACCESS_TOKEN"] = token
    return token


def _sdk() -> UiPath:
    _load_token()
    if not os.getenv("UIPATH_URL"):
        raise RuntimeError(
            "Set UIPATH_URL in .env (e.g. https://cloud.uipath.com/quantvjghdyk/DefaultTenant)"
        )
    os.environ.setdefault("UIPATH_FOLDER_PATH", folder_path())
    return UiPath()


def folder_path() -> str:
    return os.getenv("UIPATH_FOLDER_PATH", "Shared")


def bucket_name() -> str:
    return os.getenv("UIPATH_BUCKET_NAME", "VisionSpeak")


def process_name() -> str:
    return os.getenv("UIPATH_PROCESS_NAME", "Vision Speak RPA")


def list_folder_releases(folder: str) -> list[dict[str, Any]]:
    _load_token()
    base = os.getenv("UIPATH_URL", "").rstrip("/")
    token = os.getenv("UIPATH_ACCESS_TOKEN", "")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "X-UIPATH-FolderPath": folder,
    }
    response = requests.get(f"{base}/orchestrator_/odata/Releases", headers=headers, timeout=30)
    response.raise_for_status()
    return response.json().get("value", [])


def resolve_process_name(folder: str, preferred: str) -> str:
    releases = list_folder_releases(folder)
    names = [r.get("Name", "") for r in releases if r.get("Name")]
    if preferred in names:
        return preferred
    for hint in ("Vision Speak RPA", "VisionSpeak.process.Vision.Speak.RPA", "VisionSpeak2", "Vision Speak"):
        for name in names:
            if hint.lower() in name.lower():
                return name
    if names:
        return names[0]
    raise RuntimeError(
        f"No process found in folder '{folder}'. Publish 'Vision Speak RPA' to Orchestrator first."
    )


def _language_code(bcp47: str) -> str:
    return (bcp47 or "en").split("-")[0].lower()


def _guess_mime(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(ext, "image/jpeg")


def _gemini_json_with_image(file_bytes: bytes, filename: str, prompt: str) -> tuple[dict[str, Any] | None, str | None]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "GEMINI_API_KEY is not set in .env"

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": _guess_mime(filename),
                            "data": base64.b64encode(file_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        params={"key": api_key},
        json=payload,
        timeout=60,
    )
    if not response.ok:
        try:
            message = response.json().get("error", {}).get("message", response.text)
        except Exception:
            message = response.text
        return None, f"Gemini API error ({response.status_code}): {message[:200]}"

    parts = response.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        return None, "Gemini returned an empty response."

    try:
        return json.loads(text), None
    except json.JSONDecodeError:
        return None, "Gemini response was not valid JSON."


def measure_caption_accuracy(
    caption: str,
    *,
    file_bytes: bytes,
    filename: str,
) -> tuple[float | None, str | None]:
    """Score how well the generated caption matches the image (0-100)."""
    caption = (caption or "").strip()
    if not caption:
        return None, "No caption to score."

    prompt = (
        "You are grading image caption accuracy.\n"
        f'Caption: "{caption}"\n\n'
        "Compare the caption to the image. Score 0-100 where 100 means the caption "
        "is fully correct with no hallucinations or missed major elements.\n"
        'Return JSON only: {"score": <integer>, "note": "<one short sentence>"}'
    )
    result, error = _gemini_json_with_image(file_bytes, filename, prompt)
    if not result:
        return None, error or "Could not score caption."

    try:
        score = float(result.get("score", 0))
    except (TypeError, ValueError):
        return None, "Could not parse accuracy score."

    score = max(0.0, min(100.0, score))
    note = str(result.get("note") or "").strip() or None
    return score, note


def _translate_caption(text: str, target_language: str) -> str:
    if not text.strip():
        return ""
    lang = _language_code(target_language)
    if lang == "en":
        return text
    return GoogleTranslator(source="auto", target=lang).translate(text)


def _synthesize_speech(text: str, target_language: str) -> bytes:
    if not text.strip():
        return b""
    buffer = io.BytesIO()
    gTTS(text=text, lang=_language_code(target_language)).write_to_fp(buffer)
    return buffer.getvalue()


def _upload_audio(sdk: UiPath, audio_bytes: bytes, folder: str) -> str:
    blob_path = f"output/{uuid.uuid4()}.mp3"
    sdk.buckets.upload(
        name=bucket_name(),
        blob_file_path=blob_path,
        content=audio_bytes,
        folder_path=folder,
    )
    return blob_path


def _complete_missing_outputs(
    sdk: UiPath,
    *,
    caption_english: str,
    caption_translated: str,
    audio_blob: str,
    audio_bytes: bytes | None,
    target_language: str,
    folder: str,
) -> tuple[str, str, bytes | None]:
    """Fill translate/TTS locally when the published RPA package only returns caption."""
    translated = caption_translated or ""
    audio = audio_bytes

    if caption_english and not translated:
        translated = _translate_caption(caption_english, target_language)

    if translated and not audio:
        audio = _synthesize_speech(translated, target_language)

    if audio and not audio_blob:
        audio_blob = _upload_audio(sdk, audio, folder)

    return translated, audio_blob, audio


def upload_image(sdk: UiPath, file_bytes: bytes, filename: str, folder: str) -> str:
    ext = Path(filename).suffix.lower() or ".jpg"
    blob_path = f"uploads/{uuid.uuid4()}{ext}"
    sdk.buckets.upload(
        name=bucket_name(),
        blob_file_path=blob_path,
        content=file_bytes,
        folder_path=folder,
    )
    return blob_path


def run_vision_speak(
    file_bytes: bytes,
    filename: str,
    target_language: str,
    *,
    measure_accuracy: bool = True,
    folder: str | None = None,
    release_name: str | None = None,
    poll_seconds: float = 2.0,
    timeout_seconds: float = 600.0,
) -> VisionSpeakResult:
    sdk = _sdk()
    folder = folder or folder_path()
    release_name = release_name or resolve_process_name(folder, process_name())

    image_blob = upload_image(sdk, file_bytes, filename, folder)
    job = sdk.processes.invoke(
        name=release_name,
        input_arguments={
            "imageBlob": image_blob,
            "targetLanguage": target_language,
        },
        folder_path=folder,
        run_as_me=True,
    )

    deadline = time.time() + timeout_seconds
    current = job
    while (current.state or "").lower() not in TERMINAL_JOB_STATES:
        if time.time() > deadline:
            raise TimeoutError(f"Job {job.id} did not finish within {timeout_seconds}s")
        time.sleep(poll_seconds)
        current = sdk.jobs.retrieve(job.key, folder_path=folder)

    state = (current.state or "").lower()
    if state != "successful":
        detail = current.info or ""
        if current.job_error and current.job_error.detail:
            detail = current.job_error.detail
        raise RuntimeError(f"Job failed ({state}): {detail or 'No details'}")

    outputs: dict[str, Any] = {}
    if current.output_arguments:
        outputs = json.loads(current.output_arguments)

    caption_english = (outputs.get("captionEnglish") or "").strip()
    caption_translated = outputs.get("captionTranslated", "")
    audio_blob = outputs.get("audioBlob", "")

    caption_accuracy = None
    caption_accuracy_note = None
    if measure_accuracy and caption_english:
        caption_accuracy, caption_accuracy_note = measure_caption_accuracy(
            caption_english,
            file_bytes=file_bytes,
            filename=filename,
        )

    audio_bytes = None
    if audio_blob:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            sdk.buckets.download(
                name=bucket_name(),
                blob_file_path=audio_blob,
                destination_path=str(temp_path),
                folder_path=folder,
            )
            audio_bytes = temp_path.read_bytes()
        finally:
            if temp_path.exists():
                temp_path.unlink()

    caption_translated, audio_blob, audio_bytes = _complete_missing_outputs(
        sdk,
        caption_english=caption_english,
        caption_translated=caption_translated or "",
        audio_blob=audio_blob or "",
        audio_bytes=audio_bytes,
        target_language=target_language,
        folder=folder,
    )

    return VisionSpeakResult(
        caption_english=caption_english,
        caption_translated=caption_translated,
        audio_blob=audio_blob,
        audio_bytes=audio_bytes,
        job_id=current.id,
        image_blob=image_blob,
        caption_accuracy=caption_accuracy,
        caption_accuracy_note=caption_accuracy_note,
    )
