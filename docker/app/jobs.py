from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Optional

JobState = Literal["queued", "running", "done", "error"]


@dataclass
class JobMeta:
    job_id: str
    status: JobState
    created_at: float
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    error: Optional[str] = None
    output_wav: Optional[str] = None


class JobStore:
    def __init__(self, output_dir: str) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def meta_path(self, job_id: str) -> Path:
        return self.output_dir / f"{job_id}.json"

    def wav_path(self, job_id: str) -> Path:
        return self.output_dir / f"{job_id}.wav"

    def put(self, meta: JobMeta) -> None:
        tmp = self.meta_path(meta.job_id).with_suffix(".json.tmp")
        tmp.write_text(json.dumps(asdict(meta), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.meta_path(meta.job_id))

    def get(self, job_id: str) -> Optional[JobMeta]:
        p = self.meta_path(job_id)
        if not p.is_file():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        return JobMeta(**data)

    def exists_wav(self, job_id: str) -> bool:
        return self.wav_path(job_id).is_file()

    def cleanup_expired(self, ttl_seconds: int) -> int:
        """Best-effort cleanup. Returns count of deleted job files."""
        if ttl_seconds <= 0:
            return 0

        now = time.time()
        deleted = 0
        for meta_file in self.output_dir.glob("*.json"):
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                created_at = float(data.get("created_at", 0))
                job_id = str(data.get("job_id", meta_file.stem))
            except Exception:
                continue

            if created_at and (now - created_at) > ttl_seconds:
                try:
                    wav = self.wav_path(job_id)
                    if wav.is_file():
                        wav.unlink()
                    meta_file.unlink(missing_ok=True)  # py311
                    deleted += 1
                except Exception:
                    pass
        return deleted

