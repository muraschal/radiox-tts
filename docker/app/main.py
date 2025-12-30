from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from radiox_tts import __version__
from radiox_tts.api_models import EnqueueResponse, JobStatusResponse, TTSRequest
from radiox_tts.config import JOB_TTL_SECONDS, MAX_TEXT_CHARS, OUTPUT_DIR, VOICES_DIR
from radiox_tts.jobs import JobMeta, JobStore
from radiox_tts.providers.chatterbox_provider import ChatterboxProvider


@dataclass(frozen=True)
class JobRequest:
    job_id: str
    req: TTSRequest


store = JobStore(OUTPUT_DIR)
queue: asyncio.Queue[JobRequest] = asyncio.Queue()
gpu_lock = asyncio.Lock()

provider = ChatterboxProvider(voices_dir=VOICES_DIR)


async def run_job(job: JobRequest) -> None:
    meta = store.get(job.job_id)
    if meta is None:
        meta = JobMeta(job_id=job.job_id, status="running", created_at=time.time())

    meta.status = "running"
    meta.started_at = time.time()
    meta.error = None
    store.put(meta)

    wav_path = store.wav_path(job.job_id)

    try:
        async with gpu_lock:
            await provider.generate_to_wav(
                text=job.req.text,
                model=job.req.model,
                language_id=job.req.language_id,
                voice_id=job.req.voice_id,
                exaggeration=job.req.exaggeration,
                cfg_weight=job.req.cfg_weight,
                output_path=str(wav_path),
            )
        meta.status = "done"
        meta.finished_at = time.time()
        meta.output_wav = str(wav_path)
        store.put(meta)
    except Exception as e:
        meta.status = "error"
        meta.finished_at = time.time()
        meta.error = str(e)
        store.put(meta)


async def worker(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            job = await asyncio.wait_for(queue.get(), timeout=0.5)
        except asyncio.TimeoutError:
            if JOB_TTL_SECONDS > 0:
                store.cleanup_expired(JOB_TTL_SECONDS)
            continue

        try:
            await run_job(job)
        finally:
            queue.task_done()


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()
    task = asyncio.create_task(worker(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="radiox-tts", version=__version__, lifespan=lifespan)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": __version__,
        "device": provider.device,
        "models_cached": provider.models_cached(),
        "queue_depth": queue.qsize(),
    }


@app.post("/v1/tts", response_model=EnqueueResponse, status_code=202)
async def enqueue_tts(req: TTSRequest):
    text = req.text.strip()
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, f"text too long (max {MAX_TEXT_CHARS} chars)")

    try:
        provider.validate_request(req.model, req.voice_id)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))

    job_id = uuid.uuid4().hex
    meta = JobMeta(job_id=job_id, status="queued", created_at=time.time())
    store.put(meta)

    await queue.put(JobRequest(job_id=job_id, req=req))

    return EnqueueResponse(
        job_id=job_id,
        status_url=f"/v1/tts/{job_id}/status",
        download_url=f"/v1/tts/{job_id}",
    )


@app.get("/v1/tts/{job_id}/status", response_model=JobStatusResponse)
def job_status(job_id: str):
    meta = store.get(job_id)
    if meta is None:
        raise HTTPException(404, "job not found")
    return JobStatusResponse(
        job_id=meta.job_id,
        status=meta.status,
        error=meta.error,
        created_at=meta.created_at,
        started_at=meta.started_at,
        finished_at=meta.finished_at,
    )


@app.get("/v1/tts/{job_id}")
def job_download(job_id: str):
    meta = store.get(job_id)
    if meta is None:
        raise HTTPException(404, "job not found")
    if meta.status != "done":
        raise HTTPException(409, {"status": meta.status, "error": meta.error})
    if not store.exists_wav(job_id):
        raise HTTPException(500, "job marked done but wav missing")
    return FileResponse(
        path=str(store.wav_path(job_id)),
        media_type="audio/wav",
        filename=f"{job_id}.wav",
    )

