# 07 Deployment

Status: **implemented** for Docker Compose (single-host); native process deployment is
supported the same way as local dev (see [docs/guides/Setup_Guide.md](../guides/Setup_Guide.md)).

## Docker Compose (recommended)

```bash
cp .env.example .env
docker compose up --build
```

This builds and runs two services (`docker-compose.yml`):

| Service | Image base | Exposes | Notes |
|---|---|---|---|
| `backend` | `python:3.12-slim` | `${BACKEND_PORT:-8000}` → 8000 | Runs as non-root user `chintu`; SQLite data and logs persisted in named volumes (`backend-data`, `backend-logs`); `CMD` runs `alembic upgrade head` before starting uvicorn — see [03_DATABASE_DESIGN.md](03_DATABASE_DESIGN.md) |
| `frontend-dashboard` | `node:22-alpine` (build) → `nginx:alpine` (runtime) | `${FRONTEND_PORT:-5173}` → 80 | Multi-stage: Vite build, then static files served by Nginx; waits for `backend`'s healthcheck before starting |

All three base images (`python:3.12-slim`, `node:22-alpine`, `nginx:alpine`)
are multi-arch, so the same compose file runs unmodified on Linux, Windows
(Docker Desktop), and Raspberry Pi (arm64/armv7).

### Configuration

Every backend setting is passed through from the repo-root `.env` (loaded
automatically by `docker compose`) — see `.env.example` for the full list
(`APP_NAME`, `APP_ENV`, `DEBUG`, `LOG_LEVEL`, `CORS_ORIGINS`, port overrides).
`VITE_API_BASE_URL` is a **build-time** argument (Vite inlines `VITE_*` vars
at build, not at container start), so it must point at wherever the backend
will be reachable *from the browser* — not from inside the Docker network.

If you change `BACKEND_PORT` or `FRONTEND_PORT`, also update
`VITE_API_BASE_URL` / `CORS_ORIGINS` to match — they aren't derived from the
port variables automatically.

### Image build details worth knowing

- **`backend/Dockerfile`** installs dependencies in a separate layer from
  the application source (against a throwaway placeholder package), so
  editing `app/` code doesn't force a full dependency reinstall on rebuild —
  only `pyproject.toml` changes do.
- **`.dockerignore`** exists for both services — without it, the host's
  `node_modules`/`.venv` would be sent into the build context.
- Both services have a Compose `healthcheck`; `frontend-dashboard` won't
  start serving until `backend` reports healthy
  (`depends_on: condition: service_healthy`).
- Both services have fixed resource limits (`mem_limit: 512m`/`128m`,
  `cpus: 1.0`/`0.5`) — conservative for a Raspberry Pi, edit directly in
  `docker-compose.yml` if your device needs different values. Not templated
  via `.env`: Docker Compose 2.2.x mis-parses a memory-unit string like
  `"512m"` when it comes through `${VAR:-default}` substitution instead of a
  YAML literal. Memory limits are confirmed enforced (`docker inspect`); CPU
  limits depend on the Docker Engine version (not enforced on Engine 20.10 in
  testing, harmless no-op there — should work on newer engines).

### Common operations

```bash
docker compose ps                       # check health status
docker compose logs -f backend          # tail backend logs
docker compose build --no-cache backend # force a full rebuild
docker compose down                     # stop + remove containers/network (keeps volumes)
docker compose down -v                  # also remove the named volumes (destroys SQLite data)
```

## Native (non-Docker) deployment

Same commands as local dev — apply migrations first (`alembic upgrade
head`), then run the backend with a production ASGI process (`uvicorn
app.main:app --host 0.0.0.0 --port 8000`, no `--reload`) behind whatever
reverse proxy/process manager the host provides, and serve
the frontend's `npm run build` output (`frontend-dashboard/dist/`) via any
static file server. Set `DEBUG=false` and `APP_ENV=production` in
`backend/.env` — the code defaults to `debug=False` already, so this only
matters if you're relying on a `.env` file at all; see
[06_SECURITY.md](06_SECURITY.md).

## Voice / Wake Word, Speech-to-Text & Text-to-Speech

`011_Wake_Word`, `012_Speech_To_Text`, and `013_Text_To_Speech`
(`backend/app/core/voice/`) integrate
[OpenWakeWord](https://github.com/dscripka/openWakeWord),
[whisper.cpp](https://github.com/ggml-org/whisper.cpp) (via `pywhispercpp`),
and [Piper](https://github.com/OHF-Voice/piper1-gpl) (via `piper-tts`) as a
single **opt-in** capability — `pip install '.[voice]'` (`openwakeword`,
`onnxruntime`, `sounddevice`, `numpy`, `pywhispercpp`, `piper-tts`; see
`backend/pyproject.toml`), never installed by default or in CI. Without it,
the backend still boots and serves everything else;
`GET /api/v1/wake-word/status` / `GET /api/v1/stt/status` /
`GET /api/v1/tts/status` report why detection/transcription/synthesis are
inactive, and `POST /api/v1/wake-word/trigger` (push-to-talk) always works
regardless — it just won't produce a transcription if STT isn't available.

**Resource footprint** — published/community numbers, not benchmarked on
real hardware by this feature (no physical device was available; see
Sources below):

| Device | Guidance |
|---|---|
| Raspberry Pi 3B+ | Practical minimum. One Pi 3 core can run 15-20 openWakeWord models simultaneously in real time. |
| Raspberry Pi 4/5 | Recommended — an 80ms audio chunk processes in under 5ms, leaving headroom for the rest of the assistant. |
| Raspberry Pi Zero 2W | Reported issues maxing a CPU core running `openwakeword` (see linked GitHub issues) — install the `voice` extra here only after testing on your actual unit, and use `WAKE_WORD_ENABLED=false` (via `PATCH /api/v1/settings`) or skip the extra entirely if it doesn't keep up. |
| RAM | Roughly 50-100MB including the Python process. |

**Model files aren't bundled** in the pip package — `openwakeword`
downloads them from GitHub releases on first real startup
(`openwakeword.utils.download_models()`), cached **inside the installed
package itself** (`<site-packages>/openwakeword/resources/models/` —
correcting an earlier version of this doc, which claimed
`~/.openwakeword/models`; verified against the real installed package
source while building `051_Browser_Wake_Word`, not assumed). The first
startup with detection enabled needs network access once; a fully
air-gapped deployment needs to pre-stage the model files manually.

### Browser-side wake-word detection (`051_Browser_Wake_Word`)

A viewer can opt into detecting the wake word locally in their own
browser tab (`browser_wake_word_enabled`, default `false`,
`PATCH /api/v1/settings`) instead of relying on the server/device's own
microphone — see
[docs/features/051_Browser_Wake_Word.md](../features/051_Browser_Wake_Word.md)
for the full design. This still needs the backend's `voice` extra
installed: `GET /api/v1/wake-word/models/{key}` resolves and serves the
same ONNX files `WakeWordEngine` would load, which requires
`openwakeword`/`onnxruntime` importable server-side (it does **not**
need real audio hardware, network reachability for a browser client, or
`libportaudio2`/`/dev/snd` passthrough — only the Docker constraints
above apply to *server-side* mic capture, not to serving model files to a
browser). A deployment that never installs the `voice` extra therefore
cannot serve model files to any browser either — `GET /api/v1/wake-word/
models/{key}` returns `503`, the same fail-soft posture every other
voice endpoint already has. The browser side itself needs only a modern
browser with `AudioWorklet` + WebAssembly support (all current Chrome/
Firefox/Safari/Edge) — no native modules, no container/OS audio
passthrough concerns at all, since the browser's own OS handles
microphone access.

### Speech-to-Text

`012_Speech_To_Text` reuses the same audio format/capture code and the
same "opt-in, fails soft" philosophy — see
[docs/features/012_Speech_To_Text.md](../features/012_Speech_To_Text.md)
for the full design rationale, including why STT doesn't require any
changes to `011`'s wake-word code. Model sizing is the concrete Pi
trade-off (source: whisper.cpp's own README, not measured on physical
hardware by this feature):

| Model | Disk | RAM | Fits the 512m backend `mem_limit` below? |
|---|---|---|---|
| tiny(.en) | 75 MiB | ~273 MB | Yes — **the default** (`STT_MODEL=tiny.en`) |
| base(.en) | 142 MiB | ~388 MB | Tight — little headroom for the rest of the app |
| small | 466 MiB | ~852 MB | No — exceeds the limit outright |
| medium/large | 1.5-2.9 GiB | 2.1-3.9 GB | No — desktop/server hardware only |

On a Raspberry Pi 4, `tiny` runs comfortably faster than real-time; `base`
runs around real-time using 4 threads. Raise `docker-compose.yml`'s
backend `mem_limit` (see below) before trying `base`/`small` — the default
512m only has headroom for `tiny`. Whisper.cpp/its models are **MIT
licensed** (unlike OpenWakeWord's CC-BY-NC-SA-4.0 models above) — no
non-commercial restriction. Model files are likewise downloaded once on
first real use, not bundled in the pip package — same one-time-network
caveat as wake-word's models.

**Docker**: the default image does **not** install the `voice` extra or
`libportaudio2`, and `docker-compose.yml` doesn't bind-mount `/dev/snd` —
real microphone capture from inside a container (needed by both wake-word
detection and STT's utterance capture) needs a Linux host with `/dev/snd`
passed through and PortAudio installed in a custom image, and does **not**
work through Docker Desktop on Windows/Mac at all (no host mic
passthrough). For always-on listening, run the backend natively on the
Pi/Linux box rather than in Docker; push-to-talk via the API is the
portable fallback everywhere, including Docker (though without a working
mic, STT still can't produce a transcription from it).

**Wake phrase vs. acoustic model**: OpenWakeWord ships six pretrained
models (`alexa`, `hey_mycroft`, `hey_jarvis`, `hey_rhasspy`, plus two
command phrases) — none matches an arbitrary assistant name. `WAKE_WORD_MODEL`
(env default) or the DB-overridable `wake_word_model` setting
(`PATCH /api/v1/settings`, see `docs/features/031_Voice_Settings.md`) picks
which model actually listens; the *displayed/spoken* phrase
(`GET /api/v1/config`'s `wake_word`, derived from the assistant name) is
cosmetic until real custom-wake-word training exists. See
[docs/features/011_Wake_Word.md](../features/011_Wake_Word.md) for the
full design rationale.

### Text-to-Speech

`013_Text_To_Speech` uses [Piper](https://github.com/OHF-Voice/piper1-gpl)
— see [docs/features/013_Text_To_Speech.md](../features/013_Text_To_Speech.md)
for the full design rationale, including why TTS is request-driven (a
plain `synthesize()` call) rather than event-driven like `011`/`012`.

**Licensing — read before installing**: the actively-maintained `piper-tts`
package is **GPL-3.0-or-later** (`OHF-Voice/piper1-gpl`). The original
`rhasspy/piper` was MIT but is archived/unmaintained since October 2025.
This differs from the other voice-pipeline dependencies (which are
MIT/Apache with only model *weights* under other licenses) — here the
*code* itself is GPL. Flagged to, and confirmed by, the project owner
before integration; mitigated the same way every other optional ML
dependency here is: `piper-tts` is listed only in the opt-in `voice`
extras group, never bundled or distributed by this repository — an
operator's own `pip install '.[voice]'` is what pulls it in.

**Model sizing** — quality tiers, not size-in-parameters like STT's models
(source: Piper community benchmarks, not measured on physical hardware by
this feature):

| Quality tier | Speed vs. real-time | Notes |
|---|---|---|
| low/x_low | 3-5x faster than high | **The default** (`TTS_VOICE=en_US-lessac-low`) — best fit for Pi 4 and below |
| medium | Best balance for most deployments | Noticeably slower on a Pi 4; fine on Pi 5 |
| high | Most natural-sounding | Desktop/Pi 5+ only if latency matters |

**Voice models aren't bundled** in the pip package — the first use of a
given voice name triggers `python -m piper.download_voices <voice>
--data-dir <TTS_MODELS_DIR>` (subprocess; no documented Python-callable
download function exists). Every later startup finds the cached `.onnx`
file and needs no network — offline-first after the first successful
download, same as wake-word/STT's models. In Docker, `TTS_MODELS_DIR` is
fixed inside the `backend-data` volume (see the compose file), so this
persists across container restarts automatically.

**Voice model licensing**: mostly MIT (the `piper-voices` dataset shell on
Hugging Face), but a handful of individual voices carry other licenses
(e.g. CC BY 4.0, or research-only for some Blizzard-derived voices) — check
a voice's own `MODEL_CARD` before using anything other than the default.

### Sources

- [dscripka/openWakeWord (GitHub)](https://github.com/dscripka/openWakeWord)
- [Wake Word Detection on Raspberry Pi — Outspoken](https://outspoken.cloud/blog/raspberry-pi-wake-word-detection)
- [rhasspy/wyoming-openwakeword#47](https://github.com/rhasspy/wyoming-openwakeword/issues/47), [#30](https://github.com/rhasspy/wyoming-openwakeword/issues/30)
- [Installation and Setup — DeepWiki](https://deepwiki.com/dscripka/openWakeWord/2-installation-and-setup)
- [ggml-org/whisper.cpp (GitHub)](https://github.com/ggml-org/whisper.cpp)
- [absadiki/pywhispercpp (GitHub)](https://github.com/absadiki/pywhispercpp)
- [Real-time transcription on Raspberry Pi 4 — whisper.cpp Discussion #166](https://github.com/ggml-org/whisper.cpp/discussions/166)
- [OHF-Voice/piper1-gpl (GitHub)](https://github.com/OHF-Voice/piper1-gpl)
- [piper-tts on PyPI](https://pypi.org/project/piper-tts/)
- [rhasspy/piper-voices (Hugging Face)](https://huggingface.co/rhasspy/piper-voices)

## Cloud voice provider configuration (`052_Cloud_Voice_Endpoints`)

The voice pipeline above (openWakeWord + whisper.cpp) is real CPU/RAM
cost a minimal cloud instance may not want to pay — `052a` introduced
`SpeechProvider`/`WakeWordProvider` `Protocol` boundaries
(`backend/app/core/voice/{stt_engine,engine}.py`) specifically so a cloud
deployment could eventually point at a hosted STT/wake-word API instead
of running whisper.cpp/openWakeWord locally, without any call site
(`SttRuntime`, `WakeWordRuntime`, `VoiceSessionManager`) needing to
change.

**Honest status**: only the Protocol boundary exists today.
`SttEngine`/`WakeWordEngine` (local whisper.cpp/openWakeWord) remain the
only real implementations — no Azure/Deepgram/OpenAI/Google adapter
ships with this repo, and building one is explicitly out of
`052_Cloud_Voice_Endpoints`' own scope (see that epic's Non-goals). This
section exists so a future contributor adding a cloud adapter knows
where the seam already is: implement `SpeechProvider.transcribe(pcm:
bytes) -> str` (or `WakeWordProvider.detect(frame: bytes) ->
list[Detection]`), inject it wherever `SttEngine()`/`WakeWordEngine()` is
constructed today (`app/main.py`'s `lifespan()`), and everything else —
event publishing, the conversation WebSocket, `VoiceSessionManager`'s own
capability negotiation — keeps working unmodified.

## Health checks & monitoring (`044_Monitoring`)

`GET /api/v1/health` (unchanged) stays the cheap, always-`200` liveness
signal `docker-compose.yml`'s own `HEALTHCHECK` polls — no dependency
checks, so a transient disk-space blip never causes Docker to restart an
otherwise-healthy container. `GET /api/v1/health/detailed` is the
readiness-style counterpart: it actually checks the database, the
APScheduler instance, and free disk space (via `HEALTH_MIN_DISK_FREE_PERCENT`,
default 10% — the one check specifically relevant to a Raspberry Pi's
limited SD-card storage), returning `503` if any of them is unhealthy.
Point an external monitor (uptime checker, Kubernetes-style readiness
probe if you ever run this under an orchestrator) at that endpoint
instead of the plain one if you want real dependency-aware alerting — it
needs no credentials, the same posture `/health` already has.

The Admin Panel's own "Monitoring" section (`GET /api/v1/admin/metrics`,
behind the existing admin session gate) surfaces basic request/error
rates for the running process — in-memory only, resets on restart, no
new persistence. See [docs/features/044_Monitoring.md](../features/044_Monitoring.md)
for the full design.

## Exposing beyond your LAN (`040_Web_App`)

This app's default posture assumes a trusted LAN — most `/api/v1`
endpoints are unauthenticated by design (see
[06_SECURITY.md](06_SECURITY.md)'s "Not implemented yet"), and neither
service terminates TLS itself. `040_Web_App` hardened what's reasonable
to hardening *without* pretending this is production-ready for the open
internet:

- Both the backend (`SecurityHeadersMiddleware`) and the dashboard's
  own `nginx.conf` now send baseline security headers
  (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
  `Permissions-Policy`) and the admin login endpoint is rate-limited —
  see `06_SECURITY.md`'s "Public/remote access hardening" for the full
  list.
- **TLS is still your responsibility.** Put a reverse proxy (nginx,
  Caddy, Traefik) in front of both services, terminate TLS there, and
  add `Strict-Transport-Security` at that layer — this app deliberately
  never asserts HSTS itself (see `06_SECURITY.md`), since it can't tell
  whether it's being served over plain HTTP or already-terminated TLS.
- **Restrict `/api/v1/admin/*` at the proxy layer (or don't expose it
  at all) until `037_User_Profiles` lands.** The admin panel's rate
  limiter slows brute force; it does not replace real authentication
  for a household-wide, single-shared-password gate reachable from the
  open internet. A VPN, an IP allow-list, or basic-auth at the reverse
  proxy in front of just that path are all reasonable stopgaps.
- Every other `/api/v1` endpoint (reminders, todos, notes, etc.)
  remains completely unauthenticated — treat exposing this backend
  beyond a network you trust as exposing that data to anyone who can
  reach it, full stop, until `037_User_Profiles` exists.

## Not yet implemented

- No CI/CD pipeline publishes images or deploys anywhere — `.github/workflows/ci.yml`
  only runs lint/type-check/tests on push and PR.
- No orchestration beyond Compose (no Kubernetes manifests, no multi-host setup).
- No backup/restore tooling for the SQLite volume (tracked as a future feature,
  see `docs/features/036_Backup_Restore.md`).
