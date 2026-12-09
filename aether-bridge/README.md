# Aether Bridge (Self-Hosted Reference Server)

A lightweight, open-source Python FastAPI server that connects **Aether Chrono** and **Aether AI** Garmin Connect IQ apps to your own local LLM (**Ollama**, **llama.cpp**, **vLLM**, **LM Studio**, **OpenRouter**, or **OpenAI**), speech-to-text, GPU/system telemetry, and **Home Assistant** webhooks.

- **100% Private:** Runs on your own hardware — zero third-party cloud relays or developer telemetry.
- **Zero Lock-In:** Standard OpenAI-compatible `/v1/chat/completions` & `/v1/audio/transcriptions` adapters.
- **5-Minute Setup:** Works via Docker Compose or `uv`.

---

## Quick Start (Docker Compose)

```bash
cp .env.example .env

# 1. Generate a secure bearer token and paste it into .env as AETHER_API_TOKEN
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# 2. Edit .env with your LLM_BASE_URL (e.g. http://host.docker.internal:11434/v1 for Ollama)
# 3. Start the bridge
docker compose up -d --build

# 4. Verify locally
curl http://127.0.0.1:8796/health
```

## Quick Start (`uv` Native)

```bash
cp .env.example .env
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8796
```

---

## Exposing Secure HTTPS for Your Garmin Watch

Garmin Connect IQ requires a valid **HTTPS** certificate (self-signed certs are rejected by iOS/Android Garmin Connect). Two zero-config private options:

### Option A: Tailscale Serve (Recommended — Private Mesh VPN)
```bash
tailscale serve --bg --https=9445 http://127.0.0.1:8796
```
Use `https://<your-host>.<your-tailnet>.ts.net:9445` as your **AI Bridge HTTPS URL** in Garmin Connect IQ Settings (keep Tailscale enabled on your paired phone).

### Option B: Cloudflare Tunnel
```bash
cloudflared tunnel --url http://127.0.0.1:8796
```
Or point a named Cloudflare Tunnel subdomain (`https://aether.yourdomain.com`) at `http://127.0.0.1:8796`.

---

## Connecting Your Garmin Watch

1. Open the **Garmin Connect IQ** app on your phone → **My Device** → **Aether AI** (or **Aether Chrono**) → **Settings**.
2. Set **AI Bridge HTTPS URL** to your HTTPS endpoint (e.g., `https://aether.yourdomain.com`).
3. Set **AI Bridge Bearer Token** to the `AETHER_API_TOKEN` from your `.env`.
4. Optionally set **Cluster / Host Name** (e.g., `HOMELAB`, `MACSTUDIO`, `GPU01`).
5. Save — then open **Aether AI → Deck → Diagnostics** on your watch to verify `200 OK` latency!
