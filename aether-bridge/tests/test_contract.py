from __future__ import annotations

import base64
import os
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


def _headers(tok: str = "test-secret-token") -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_health_open_without_auth() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["version"] == "3.0.0"


def test_bearer_auth_enforced() -> None:
    with patch.dict(os.environ, {"AETHER_API_TOKEN": "test-secret-token"}):
        client = TestClient(app)
        assert client.get("/v1/status").status_code == 401
        assert client.get("/v1/status", headers=_headers("wrong")).status_code == 401
        resp = client.get("/v1/status", headers=_headers())
        assert resp.status_code == 200
        data = resp.json()
        assert data["badge"] in ("OK", "WARN")
        assert isinstance(data["nodes"], list) and len(data["nodes"]) >= 1


def test_watchface_compact_payload() -> None:
    with patch.dict(os.environ, {"AETHER_API_TOKEN": "test-secret-token"}):
        client = TestClient(app)
        resp = client.get("/v1/watchface", headers=_headers())
        assert resp.status_code == 200
        data = resp.json()
        for key in ("b", "m", "w", "t", "u", "r", "nu", "nt", "s", "rp"):
            assert key in data


def test_voice_and_deck_contract() -> None:
    with patch.dict(os.environ, {"AETHER_API_TOKEN": "test-secret-token"}):
        client = TestClient(app)
        start = client.post("/v1/voice/start", headers=_headers())
        assert start.status_code == 200
        sid = start.json()["sid"]

        chunk = client.post(
            "/v1/voice/chunk",
            headers=_headers(),
            json={"sid": sid, "seq": 0, "b64": base64.b64encode(b"RIFFtest").decode()},
        )
        assert chunk.status_code == 200
        assert chunk.json()["bytes"] == 8

        with (
            patch("app.main.transcribe_audio", new=AsyncMock(return_value="Check server status")),
            patch(
                "app.main.ask_llm",
                new=AsyncMock(return_value="All nodes healthy at 42 percent RAM."),
            ),
        ):
            fin = client.post(
                "/v1/jobs/voice/finish",
                headers=_headers(),
                json={"sid": sid, "fmt": "wav", "sample_rate": 16000, "mode": "fast", "tts": False},
            )
            assert fin.status_code == 200
            job_id = fin.json()["job_id"]
            poll = client.get(f"/v1/jobs/{job_id}", headers=_headers())
            assert poll.status_code == 200

        deck = client.post(
            "/v1/deck/action",
            headers=_headers(),
            json={"action": "smart_lights_toggle", "arg": "", "entity": ""},
        )
        assert deck.status_code == 200
        assert deck.json()["ok"] is True
