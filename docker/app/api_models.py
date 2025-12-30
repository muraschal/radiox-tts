from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


ModelKind = Literal["turbo", "english", "multilingual"]


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    model: ModelKind = "multilingual"
    language_id: Optional[str] = "de"
    voice_id: Optional[str] = None
    exaggeration: Optional[float] = None
    cfg_weight: Optional[float] = None


class EnqueueResponse(BaseModel):
    job_id: str
    status_url: str
    download_url: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["queued", "running", "done", "error"]
    error: Optional[str] = None
    created_at: float
    started_at: Optional[float] = None
    finished_at: Optional[float] = None

