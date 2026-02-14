from __future__ import annotations

import base64
import json
import mimetypes
import os
import secrets
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Optional

OPENAI_API_BASE = "https://api.openai.com/v1"
FILES_ENDPOINT = f"{OPENAI_API_BASE}/files"
RESPONSES_ENDPOINT = f"{OPENAI_API_BASE}/responses"
DEFAULT_MODEL = "gpt-5.1"


class VisualIntakeError(RuntimeError):
    """Raised when document intake fails."""


def _load_api_key(explicit_api_key: Optional[str] = None) -> str:
    key = explicit_api_key or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise VisualIntakeError("OPENAI_API_KEY is not set.")
    return key


def _request_json(
    url: str,
    method: str,
    api_key: str,
    body: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    retries: int = 3,
    backoff: float = 1.8,
) -> Dict[str, Any]:
    attempt = 0
    while True:
        attempt += 1
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", f"Bearer {api_key}")
        if headers:
            for key, value in headers.items():
                req.add_header(key, value)
        try:
            with urllib.request.urlopen(req) as resp:
                payload = resp.read().decode("utf-8")
            return json.loads(payload)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8") if exc.fp else ""
            retryable = exc.code >= 500 or exc.code == 429
            if retryable and attempt <= retries:
                time.sleep(backoff ** attempt)
                continue
            raise VisualIntakeError(f"HTTP {exc.code} {exc.reason}: {detail}") from exc


def _upload_file(api_key: str, path: str) -> str:
    filename = os.path.basename(path)
    root, ext = os.path.splitext(filename)
    if ext and ext != ext.lower():
        filename = f"{root}{ext.lower()}"
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    boundary = f"----OpenAIBoundary{secrets.token_hex(16)}"
    parts: list[bytes] = []

    def add_part(headers: str, data: bytes) -> None:
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(headers.encode("utf-8"))
        parts.append(b"\r\n\r\n")
        parts.append(data)
        parts.append(b"\r\n")

    add_part('Content-Disposition: form-data; name="purpose"', b"user_data")
    with open(path, "rb") as f:
        file_bytes = f.read()
    add_part(
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {mime}",
        file_bytes,
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    resp = _request_json(FILES_ENDPOINT, "POST", api_key, body=body, headers=headers)
    file_id = resp.get("id")
    if not file_id:
        raise VisualIntakeError(f"Unexpected Files API response: {resp}")
    return file_id


def _delete_file(api_key: str, file_id: str) -> None:
    _request_json(f"{FILES_ENDPOINT}/{file_id}", "DELETE", api_key)


def _data_url_for_image(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


@dataclass
class IntakeDocument:
    """A single source document that can be queried with one or more prompts."""

    path: str
    api_key: str
    _input_part: Dict[str, str]
    _uploaded_file_id: Optional[str] = None

    def ask(self, prompt: str, model: str = DEFAULT_MODEL, store: bool = False) -> Dict[str, Any]:
        if not prompt.strip():
            raise VisualIntakeError("Prompt must not be empty.")

        payload = {
            "model": model,
            "store": store,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt},
                        self._input_part,
                    ],
                }
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        return _request_json(RESPONSES_ENDPOINT, "POST", self.api_key, body=body, headers=headers)

    def close(self) -> None:
        if self._uploaded_file_id:
            file_id = self._uploaded_file_id
            self._uploaded_file_id = None
            try:
                _delete_file(self.api_key, file_id)
            except Exception:
                pass

    def __enter__(self) -> "IntakeDocument":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


def open_document(path: str, api_key: Optional[str] = None) -> IntakeDocument:
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        raise VisualIntakeError(f"Input file not found: {abs_path}")

    loaded_api_key = _load_api_key(api_key)
    mime = mimetypes.guess_type(abs_path)[0] or ""

    if mime.startswith("image/"):
        return IntakeDocument(
            path=abs_path,
            api_key=loaded_api_key,
            _input_part={"type": "input_image", "image_url": _data_url_for_image(abs_path)},
        )

    file_id = _upload_file(loaded_api_key, abs_path)
    return IntakeDocument(
        path=abs_path,
        api_key=loaded_api_key,
        _input_part={"type": "input_file", "file_id": file_id},
        _uploaded_file_id=file_id,
    )


def extract_output_text(response: Dict[str, Any]) -> str:
    for item in response.get("output", []):
        if item.get("type") == "message":
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    return part.get("text", "")
    return ""


def parse_json_object(text: str) -> Dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass

    raise VisualIntakeError("Failed to parse JSON object from model output.")
