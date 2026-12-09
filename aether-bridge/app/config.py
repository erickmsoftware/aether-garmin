from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_token: str
    cluster_name: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    fast_model: str
    stt_base_url: str
    stt_api_key: str
    stt_model: str
    use_local_whisper: bool
    local_whisper_model: str
    ha_url: str
    ha_token: str


def load_settings() -> Settings:
    return Settings(
        api_token=os.environ.get("AETHER_API_TOKEN", "").strip(),
        cluster_name=os.environ.get("AETHER_CLUSTER_NAME", "Homelab").strip() or "Homelab",
        llm_base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/"),
        llm_api_key=os.environ.get("LLM_API_KEY", "").strip(),
        llm_model=os.environ.get("LLM_MODEL", "qwen2.5:14b").strip(),
        fast_model=os.environ.get("FAST_MODEL", "").strip()
        or os.environ.get("LLM_MODEL", "qwen2.5:7b").strip(),
        stt_base_url=os.environ.get("STT_BASE_URL", "").rstrip("/"),
        stt_api_key=os.environ.get("STT_API_KEY", "").strip(),
        stt_model=os.environ.get("STT_MODEL", "whisper-1").strip(),
        use_local_whisper=os.environ.get("USE_LOCAL_WHISPER", "false").lower()
        in ("1", "true", "yes"),
        local_whisper_model=os.environ.get("LOCAL_WHISPER_MODEL", "base.en").strip(),
        ha_url=os.environ.get("HA_URL", "").rstrip("/"),
        ha_token=os.environ.get("HA_TOKEN", "").strip(),
    )
