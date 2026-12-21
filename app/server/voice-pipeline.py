#!/usr/bin/env python3
"""Small JSON bridge for Monitor voice WebSocket.

stdin: JSON payload.
argv[1]: "asr" or "tts".
stdout: JSON result.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict


def _read_payload() -> Dict[str, Any]:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    return json.loads(raw)


def _write(payload: Dict[str, Any], code: int = 0) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    sys.stdout.flush()
    raise SystemExit(code)


def _container(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            head = fh.read(12)
    except Exception:
        return "missing"
    if head.startswith(b"OggS"):
        return "ogg"
    if head.startswith(b"RIFF") and head[8:12] == b"WAVE":
        return "wav"
    if head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return "m4a"
    return "unknown"


def _asr(payload: Dict[str, Any]) -> None:
    path = str(payload.get("path") or "")
    if not path or not os.path.isfile(path):
        _write({"success": False, "error": f"audio file not found: {path}"}, 2)
    from speech.voice.mode import transcribe_recording

    result = transcribe_recording(path)
    if not isinstance(result, dict):
        _write({"success": False, "error": f"invalid ASR result: {result!r}"}, 2)
    _write(result, 0 if result.get("success") else 2)


def _tts(payload: Dict[str, Any]) -> None:
    text = str(payload.get("text") or "").strip()
    output_path = str(payload.get("output_path") or "")
    if not text:
        _write({"success": False, "error": "text is required"}, 2)
    if not output_path:
        _write({"success": False, "error": "output_path is required"}, 2)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    from tools.tts_tool import text_to_speech_tool

    raw = text_to_speech_tool(text, output_path=output_path)
    try:
        result = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        _write({"success": False, "error": f"invalid TTS result: {raw!r}"}, 2)
    if not isinstance(result, dict):
        _write({"success": False, "error": f"invalid TTS result: {result!r}"}, 2)
    if not result.get("success"):
        _write(result, 2)

    file_path = str(result.get("file_path") or output_path)
    if not os.path.isfile(file_path):
        _write({"success": False, "error": f"TTS output not found: {file_path}", **result}, 2)
    result["file_path"] = file_path
    result["container"] = _container(file_path)
    result["size"] = os.path.getsize(file_path)
    _write(result)


def main() -> None:
    try:
        action = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
        payload = _read_payload()
        if action == "asr":
            _asr(payload)
        if action == "tts":
            _tts(payload)
        _write({"success": False, "error": f"unknown action: {action}"}, 2)
    except SystemExit:
        raise
    except Exception as exc:
        _write({"success": False, "error": str(exc), "error_type": type(exc).__name__}, 2)


if __name__ == "__main__":
    main()
