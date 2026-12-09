from __future__ import annotations

import tempfile
from pathlib import Path

import httpx

from .config import Settings

WATCH_SYSTEM_PROMPT = (
    "You are Aether, a concise AI assistant displayed on a round Garmin smartwatch screen. "
    "Answer clearly in 1-3 short plain-text sentences without markdown tables or code fences."
)


def paginate_for_watch(text: str, page_chars: int = 155) -> list[str]:
    clean = " ".join(text.strip().split())
    if not clean:
        return ["(empty response)"]
    words = clean.split(" ")
    pages: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for word in words:
        add = len(word) + (1 if cur else 0)
        if cur and (cur_len + add) > page_chars:
            pages.append(" ".join(cur))
            cur = [word]
            cur_len = len(word)
        else:
            cur.append(word)
            cur_len += add
    if cur:
        pages.append(" ".join(cur))
    return pages[:8]


async def ask_llm(settings: Settings, prompt: str, mode: str = "agent") -> str:
    model = settings.fast_model if mode == "fast" else settings.llm_model
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": WATCH_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 220,
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(
            f"{settings.llm_base_url}/chat/completions", headers=headers, json=payload
        )
        resp.raise_for_status()
        data = resp.json()
        return str(data["choices"][0]["message"]["content"]).strip()


async def transcribe_audio(settings: Settings, raw_audio: bytes, fmt: str) -> str:
    suffix = ".ogg" if fmt == "ogg" else ".wav"
    if settings.stt_base_url:
        headers = {}
        if settings.stt_api_key:
            headers["Authorization"] = f"Bearer {settings.stt_api_key}"
        files = {
            "file": (f"voice{suffix}", raw_audio, "audio/ogg" if fmt == "ogg" else "audio/wav")
        }
        data = {"model": settings.stt_model}
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{settings.stt_base_url}/audio/transcriptions",
                headers=headers,
                files=files,
                data=data,
            )
            resp.raise_for_status()
            return str(resp.json().get("text", "")).strip()

    if settings.use_local_whisper:
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Install optional extra `[local-whisper]` or set STT_BASE_URL."
            ) from exc
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
            Path(tmp.name).write_bytes(raw_audio)
            model = WhisperModel(settings.local_whisper_model, device="cpu", compute_type="int8")
            segments, _ = model.transcribe(tmp.name, vad_filter=True)
            return " ".join(seg.text.strip() for seg in segments).strip()

    raise RuntimeError(
        "Configure STT_BASE_URL or USE_LOCAL_WHISPER=true in .env to enable voice STT."
    )
