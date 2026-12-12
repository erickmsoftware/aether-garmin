# Aether Suite for Garmin Connect IQ (`v3.0.1` live · `v3.1.1` 7-language staged)

![Aether Chrono](docs/assets/aether-chrono-banner.png)

Official documentation, privacy & setup portal, and open-source **Self-Hosted HTTPS Bridge (`aether-bridge`)** for **Aether Chrono** (Luxury AMOLED Watch Face) and **Aether AI** (Push-to-Talk Voice & Homelab Command Deck).

**Languages:** `EN` · `DE` · `ES` · `FR` · `IT` · `ZH` · `JA` — the upcoming `v3.1.1` localizes every app settings and watch-face configuration string for both apps, with localized `1440×720` Featured-Carousel hero banners for each language. `v3.1.1` is staged and **not yet published**: the Connect IQ Store currently serves `v3.0.1` in English.

## Live on the Garmin Connect IQ Store

| App | Store Link | Price |
| --- | --- | --- |
| **Aether Chrono** — Luxury & AI Watch Face | [apps.garmin.com/apps/9efdaf71…](https://apps.garmin.com/apps/9efdaf71-83ff-45f0-a5b5-e50f8f79642b) | **$3.99 USD** |
| **Aether AI** — Voice & Homelab Deck | [apps.garmin.com/apps/05c83a60…](https://apps.garmin.com/apps/05c83a60-2e84-46be-a531-b9892df48c43) | **$4.99 USD** |

Both are `v3.0.1`, one-time purchase through Garmin Connect IQ Commerce (Garmin's standard 48-hour refund window). Pricing uses Garmin's `.99` tier — `.00` prices are not permitted.

**Buy on your phone:** Garmin has closed web-store installs and purchases, so a listing opened on a computer is view-only. Open the Store link on the paired smartphone and it hands off to the **Connect IQ Store** app; keep that app open on **My Device** until the install lands (~1 minute of Bluetooth sync).

- **Website & Live Interface Gallery:** [docs/index.html](docs/index.html)
- **Setup Guide & 46 Supported Watches:** [docs/support.html](docs/support.html)
- **Privacy Policy (GDPR):** [docs/privacy.html](docs/privacy.html)

---

![Aether AI](docs/assets/aether-ai-banner.png)

## 5-Minute Self-Hosted Bridge Setup (`aether-bridge/`)

Both **Aether Chrono** (watch face) and **Aether AI** (voice companion) talk **exclusively** to your own HTTPS bridge endpoint — zero developer clouds, zero analytics, and zero subscriptions.

> Note: **Aether Chrono** also runs 100% standalone with zero server required.

### Option 1: Docker Compose (Recommended)

```bash
cd aether-bridge
cp .env.example .env

# Generate a strong bearer token and set AETHER_API_TOKEN + LLM_BASE_URL in .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

docker compose up -d --build
curl http://127.0.0.1:8796/health
```

### Option 2: `uv` Native

```bash
cd aether-bridge
cp .env.example .env
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8796
```

### Expose Over Valid HTTPS for Garmin Connect IQ

Garmin Connect on iOS/Android requires valid public HTTPS TLS certificates:

- **Tailscale Serve (Private Mesh VPN — Recommended):**
  ```bash
  tailscale serve --bg --https=9445 http://127.0.0.1:8796
  ```
- **Cloudflare Tunnel:**
  ```bash
  cloudflared tunnel --url http://127.0.0.1:8796
  ```

Then open **Garmin Connect IQ → My Device → Aether AI / Aether Chrono → Settings** and enter your **AI Bridge HTTPS URL**, **AI Bridge Bearer Token**, and optional **Cluster / Host Name**.

---

## Bridge HTTP/JSON API Contract (`/health` + `/v1/*`)

All `/v1/*` endpoints require `Authorization: Bearer <AETHER_API_TOKEN>`:

| Endpoint | Method | Purpose | Key JSON Response Fields |
| --- | --- | --- | --- |
| `/health` | `GET` | Diagnostics health ping | `{"ok": true, "version": "3.0.0"}` |
| `/v1/status` | `GET` | Live cluster & GPU telemetry | `{"badge", "model", "power_w", "gpu_temp", "gpu_util", "mem_pct", "mem_used_gb", "mem_total_gb", "nodes_up", "nodes_total", "services_up", "services_total", "sessions_24h", "nodes": [{"name","up","temp","util","mem"}]}` |
| `/v1/watchface` | `GET` | Compact 5-min watch face sync | `{"b", "m", "w", "t", "u", "r", "nu", "nt", "s", "rp"}` |
| `/v1/latest` | `GET` | Latest watch AI reply | `{"has_reply", "prompt", "reply", "pages": [...]}` |
| `/v1/history` | `GET` | Recent Q&A history | `{"items": [{"prompt", "reply"}]}` |
| `/v1/services` | `GET` | Server service status list | `{"items": [{"id", "label", "up"}]}` |
| `/v1/kanban` | `GET` | Active background/agent tasks | `{"active", "items": [{"title", "status"}]}` |
| `/v1/voice/start` | `POST` | Start push-to-talk audio session | `{"sid": "..."}` |
| `/v1/voice/chunk` | `POST` | Stream base64 Opus/WAV chunk | `{"bytes": 8192}` |
| `/v1/jobs/voice/finish` | `POST` | Transcribe audio & run AI prompt | `{"job_id": "...", "stage": "transcribing"}` |
| `/v1/jobs/quick` | `POST` | Trigger quick prompt action | `{"job_id": "...", "stage": "thinking"}` |
| `/v1/jobs/{job_id}` | `GET` | Poll running/finished job | `{"status", "stage", "transcript", "title", "reply", "pages", "ms", "mode"}` |
| `/v1/deck/action` | `POST` | Trigger Smart Home / webhook | `{"ok": true, "message": "..."}` |
| `/v1/deck/restart` | `POST` | Restart a configured service | `{"ok": true, "message": "..."}` |

---

## Supported Garmin AMOLED Watches

- **23 System 8+ Mic-Equipped Watches (`390px`–`466px`)** — Full **Aether Chrono** (including on-watch `WatchFaceConfig` Customize) + **Aether AI** (`Forerunner 970 / 570 / 170 / 70`, `fēnix 9 / 9 Pro / 8 / 8 Pro / E`, `Venu 4`, `vívoactive 6`, `MARQ Gen 3`, `D2 Mach 2 / Pro`, `Approach S72`).
- **23 Additional Flagship Round AMOLED Watches (`360px`–`454px`)** — Full **Aether Chrono** (`Forerunner 965 / 265 / 265S / 165`, `epix Gen 2 / Pro`, `Venu 3 / 3S`, `vívoactive 5`, `MARQ Gen 2`, `D2 Mach 1`, `Descent Mk3 / G2`, `Approach S70 / S50`, `Instinct 3 AMOLED`).

See the full device matrix & troubleshooting guide in [docs/support.html](docs/support.html).

---

## License

The `aether-bridge/` server and `docs/` documentation in this repository are released under the **MIT License** ([LICENSE](LICENSE)). The Aether Chrono and Aether AI Garmin Connect IQ watch binaries are distributed separately on the Garmin Connect IQ Store.
