FROM pytorch/pytorch:2.9.1-cuda12.8-cudnn9-runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (audio)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    ca-certificates \
  && rm -rf /var/lib/apt/lists/*

COPY docker/requirements.txt /app/requirements.txt

# Install service deps + Chatterbox itself (without pulling pkuseg, which is problematic to build)
RUN pip install --upgrade pip \
  && pip install -r /app/requirements.txt \
  && pip install --no-deps "s3tokenizer==0.3.0" \
  && pip install --no-deps "chatterbox-tts==0.1.6" \
  && python -c "from chatterbox.mtl_tts import ChatterboxMultilingualTTS; print('chatterbox_import_ok')"

# Non-root user + writable data dirs
RUN useradd -m -u 10001 appuser
RUN mkdir -p /data/out /data/voices /data/hf /data/cache && chown -R 10001:10001 /data
USER 10001

COPY docker/app /app/radiox_tts

ENV PORT=8088 \
    OUTPUT_DIR=/data/out \
    VOICES_DIR=/data/voices \
    HF_HOME=/data/hf \
    XDG_CACHE_HOME=/data/cache \
    MAX_TEXT_CHARS=2000 \
    JOB_TTL_SECONDS=0

EXPOSE 8088

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8088/health').read()" || exit 1

CMD ["uvicorn","radiox_tts.main:app","--host","0.0.0.0","--port","8088","--proxy-headers","--workers","1"]

