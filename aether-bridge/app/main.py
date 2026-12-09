from __future__ import annotations

import asyncio
import base64
import hmac
import logging
import time
import uuid
from collections import deque
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from .config import Settings, load_settings
from .llm import ask_llm, paginate_for_watch, transcribe_audio
from .telemetry import collect_telemetry

APP_VERSION = "3.0.0"

logger = logging.getLogger(__name__)
app = FastAPI(title="Aether Bridge", version=APP_VERSION)

_voice_sessions: dict[str, dict[int, bytes]] = {}
_jobs: dict[str, dict[str, Any]] = {}
_history: deque[dict[str, str]] = deque(maxlen=25)
_sessions_count = 0

QUICK_PROMPTS: dict[str, tuple[str, str]] = {
    "cluster": (
        "Cluster Summary",
        "Give a 2-sentence status summary of my server and active AI model.",
    ),
    "models": ("Active Model", "Confirm the active LLM model name and suggest one quick task."),
    "tasks": (
        "Active Tasks",
        "Give a concise reminder checklist to keep a productive day on track.",
    ),
    "home": ("Home Check", "Summarize a quick smart-home evening check in 2 short sentences."),
    "brief": ("Daily Brief", "Give a crisp 2-sentence motivational focus briefing."),
    "announce": ("Voice Announce", "Write a 1-sentence friendly smart speaker announcement test."),
}


def get_settings() -> Settings:
    return load_settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]


def require_bearer(
    settings: SettingsDep,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.api_token or settings.api_token == "change-me-to-a-strong-random-token":
        raise HTTPException(status_code=503, detail="AETHER_API_TOKEN is not configured on bridge.")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token.")
    supplied = authorization[7:].strip()
    if not hmac.compare_digest(supplied, settings.api_token):
        raise HTTPException(status_code=401, detail="Invalid Bearer token.")


class VoiceChunkReq(BaseModel):
    sid: str
    seq: int
    b64: str


class VoiceFinishReq(BaseModel):
    sid: str
    fmt: str = "ogg"
    sample_rate: int = 16000
    mode: str = "agent"
    tts: bool = False


class QuickJobReq(BaseModel):
    action: str
    mode: str = "agent"
    tts: bool = False


class DeckActionReq(BaseModel):
    action: str
    arg: str = ""
    entity: str = ""


class RestartReq(BaseModel):
    unit: str


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "version": APP_VERSION}


@app.get("/v1/status", dependencies=[Depends(require_bearer)])
async def v1_status(settings: SettingsDep) -> dict[str, Any]:
    return collect_telemetry(settings.cluster_name, settings.llm_model, _sessions_count)


@app.get("/v1/watchface", dependencies=[Depends(require_bearer)])
async def v1_watchface(settings: SettingsDep) -> dict[str, Any]:
    st = collect_telemetry(settings.cluster_name, settings.llm_model, _sessions_count)
    last_rp = _history[0]["reply"][:44] if _history else ""
    return {
        "b": st["badge"],
        "m": st["model"][:24],
        "w": st["power_w"],
        "t": st["gpu_temp"],
        "u": st["gpu_util"],
        "r": st["mem_pct"],
        "nu": st["nodes_up"],
        "nt": st["nodes_total"],
        "s": st["sessions_24h"],
        "rp": last_rp,
    }


@app.get("/v1/latest", dependencies=[Depends(require_bearer)])
async def v1_latest() -> dict[str, Any]:
    if not _history:
        return {"has_reply": False}
    top = _history[0]
    return {
        "has_reply": True,
        "prompt": top["prompt"],
        "reply": top["reply"],
        "pages": paginate_for_watch(top["reply"]),
    }


@app.get("/v1/history", dependencies=[Depends(require_bearer)])
async def v1_history() -> dict[str, Any]:
    return {"items": list(_history)[:10]}


@app.get("/v1/services", dependencies=[Depends(require_bearer)])
async def v1_services(settings: SettingsDep) -> dict[str, Any]:
    llm_ok = False
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(f"{settings.llm_base_url}/models")
            llm_ok = r.status_code < 500
    except httpx.HTTPError as exc:
        logger.debug("LLM health probe failed: %s", exc)
        llm_ok = False
    return {
        "items": [
            {"id": "aether-bridge", "label": "Aether Bridge", "up": True},
            {"id": "llm-backend", "label": "LLM Backend", "up": llm_ok},
        ]
    }


@app.get("/v1/kanban", dependencies=[Depends(require_bearer)])
async def v1_kanban() -> dict[str, Any]:
    running = sum(1 for j in _jobs.values() if j.get("status") == "running")
    items = [
        {"title": j.get("title", "AI Job"), "status": j.get("status", "done")}
        for j in list(_jobs.values())[-10:][::-1]
    ]
    return {"active": running, "items": items}


@app.post("/v1/voice/start", dependencies=[Depends(require_bearer)])
async def v1_voice_start() -> dict[str, str]:
    sid = uuid.uuid4().hex[:12]
    _voice_sessions[sid] = {}
    return {"sid": sid}


@app.post("/v1/voice/chunk", dependencies=[Depends(require_bearer)])
async def v1_voice_chunk(req: VoiceChunkReq) -> dict[str, int]:
    if req.sid not in _voice_sessions:
        raise HTTPException(status_code=404, detail="Unknown voice session.")
    raw = base64.b64decode(req.b64)
    _voice_sessions[req.sid][req.seq] = raw
    total = sum(len(v) for v in _voice_sessions[req.sid].values())
    return {"bytes": total}


async def _run_job(job_id: str, title: str, prompt: str, mode: str, settings: Settings) -> None:
    global _sessions_count
    t0 = time.monotonic()
    try:
        reply = await ask_llm(settings, prompt, mode=mode)
        ms = int((time.monotonic() - t0) * 1000)
        pages = paginate_for_watch(reply)
        _sessions_count += 1
        _history.appendleft({"prompt": prompt[:80], "reply": reply})
        _jobs[job_id].update(
            {
                "status": "done",
                "stage": "done",
                "title": title,
                "reply": reply,
                "pages": pages,
                "ms": ms,
                "mode": mode,
            }
        )
    except (httpx.HTTPError, KeyError, RuntimeError, ValueError) as exc:
        logger.warning("Job %s failed: %s", job_id, exc)
        _jobs[job_id].update({"status": "error", "stage": "error", "error": str(exc)[:140]})


async def _run_voice_job(
    job_id: str, raw_audio: bytes, fmt: str, mode: str, settings: Settings
) -> None:
    try:
        transcript = await transcribe_audio(settings, raw_audio, fmt)
        if not transcript:
            _jobs[job_id].update({"status": "error", "error": "Empty voice transcript."})
            return
        _jobs[job_id].update({"stage": "thinking", "transcript": transcript})
        await _run_job(job_id, transcript[:22], transcript, mode, settings)
    except (httpx.HTTPError, KeyError, RuntimeError, ValueError) as exc:
        logger.warning("Voice job %s failed: %s", job_id, exc)
        _jobs[job_id].update({"status": "error", "stage": "error", "error": str(exc)[:140]})


@app.post("/v1/jobs/voice/finish", dependencies=[Depends(require_bearer)])
async def v1_voice_finish(req: VoiceFinishReq, settings: SettingsDep) -> dict[str, str]:
    chunks = _voice_sessions.pop(req.sid, None)
    if chunks is None:
        raise HTTPException(status_code=404, detail="Unknown voice session.")
    raw_audio = b"".join(chunks[k] for k in sorted(chunks))
    job_id = uuid.uuid4().hex[:10]
    _jobs[job_id] = {"status": "running", "stage": "transcribing", "title": "Voice Prompt"}
    asyncio.create_task(_run_voice_job(job_id, raw_audio, req.fmt, req.mode, settings))
    return {"job_id": job_id, "stage": "transcribing"}


@app.post("/v1/jobs/quick", dependencies=[Depends(require_bearer)])
async def v1_quick_job(req: QuickJobReq, settings: SettingsDep) -> dict[str, str]:
    title, prompt = QUICK_PROMPTS.get(
        req.action, ("Quick Ask", f"Respond concisely to: {req.action}")
    )
    job_id = uuid.uuid4().hex[:10]
    _jobs[job_id] = {"status": "running", "stage": "thinking", "title": title}
    asyncio.create_task(_run_job(job_id, title, prompt, req.mode, settings))
    return {"job_id": job_id, "stage": "thinking"}


@app.get("/v1/jobs/{job_id}", dependencies=[Depends(require_bearer)])
async def v1_poll_job(job_id: str) -> dict[str, Any]:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job expired or not found.")
    return job


@app.post("/v1/deck/action", dependencies=[Depends(require_bearer)])
async def v1_deck_action(req: DeckActionReq, settings: SettingsDep) -> dict[str, Any]:
    if settings.ha_url and settings.ha_token:
        # Forward cleanly to a Home Assistant webhook: webhook_id = aether_<action>
        webhook_url = f"{settings.ha_url}/api/webhook/aether_{req.action}"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    webhook_url,
                    headers={"Authorization": f"Bearer {settings.ha_token}"},
                    json={"action": req.action, "arg": req.arg, "entity": req.entity},
                )
                r.raise_for_status()
            return {"ok": True, "message": f"Triggered {req.action.replace('_', ' ')}"}
        except httpx.HTTPError as exc:
            return {"ok": False, "message": f"HA webhook error: {str(exc)[:80]}"}
    return {
        "ok": True,
        "message": f"Demo OK ({req.action.replace('_', ' ')}). Set HA_URL to connect.",
    }


@app.post("/v1/deck/restart", dependencies=[Depends(require_bearer)])
async def v1_deck_restart(req: RestartReq) -> dict[str, Any]:
    return {"ok": True, "message": f"Restart signal acknowledged for {req.unit}."}
