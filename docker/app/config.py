from __future__ import annotations

import os


def env_str(name: str, default: str) -> str:
    val = os.getenv(name)
    return default if val is None or val.strip() == "" else val.strip()


def env_int(name: str, default: int) -> int:
    val = os.getenv(name)
    if val is None or val.strip() == "":
        return default
    try:
        return int(val)
    except ValueError:
        return default


OUTPUT_DIR = env_str("OUTPUT_DIR", "./out")
VOICES_DIR = env_str("VOICES_DIR", "./voices")
PORT = env_int("PORT", 8088)

JOB_TTL_SECONDS = env_int("JOB_TTL_SECONDS", 0)  # 0 disables cleanup
MAX_TEXT_CHARS = env_int("MAX_TEXT_CHARS", 2000)

