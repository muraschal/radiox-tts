# radiox-tts (Docker)

Dieses Repo ist **Docker-first**: du kannst den Service auf einem neuen Host sauber “spawnen”, inkl. optionalem GPU‑Zugriff und Cloudflare Tunnel.

## Voraussetzungen

### GPU (Linux Host)
- NVIDIA Treiber
- `nvidia-container-toolkit` installiert

Smoketest:

```bash
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

### GPU (Windows + Docker Desktop)
- Docker Desktop: **WSL2 engine** aktiv, **Linux containers**
- NVIDIA Treiber mit WSL Support

Smoketest (PowerShell):

```powershell
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

## Struktur / Volumes

Lege diese Ordner an (neben `docker-compose.yml`):

- `out/` (Outputs: `job_id.wav` + `job_id.json`)
- `voices/` (Referenzclips: `<voice_id>.wav`)
- `hf/` und `cache/` (Model-/Cache-Verzeichnisse)

## Start (CPU)

```bash
docker compose up --build -d
```

## Start (GPU)

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build -d
```

Health:

```bash
curl http://127.0.0.1:8088/health
```

## API Smoke Test

```bash
curl -X POST http://127.0.0.1:8088/v1/tts \
  -H "Content-Type: application/json" \
  -d '{"text":"Guten Tag. Das ist ein Docker-Test.","model":"multilingual","language_id":"de"}'
```

Dann Status pollen und WAV holen:

```bash
curl http://127.0.0.1:8088/v1/tts/<job_id>/status
curl http://127.0.0.1:8088/v1/tts/<job_id> --output out.wav
```

## Cloudflare Tunnel (optional, sidecar)

1) In Cloudflare Zero Trust einen Tunnel erstellen und den **Token** holen.\n
2) Token als Env setzen (Host):\n

```bash
export CLOUDFLARE_TUNNEL_TOKEN="..."
```

3) Start mit Tunnel-Profil:

```bash
docker compose --profile tunnel up --build -d
```

Cloudflare Access schützt den Hostname (empfohlen).

