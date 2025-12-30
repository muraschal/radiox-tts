from __future__ import annotations

from dataclasses import dataclass
import functools
from pathlib import Path
from typing import Any, Dict, Optional

import anyio


@dataclass(frozen=True)
class _ModelWrap:
    kind: str
    model: Any
    sr: int


class ChatterboxProvider:
    def __init__(self, voices_dir: str) -> None:
        self._voices_dir = Path(voices_dir)
        self._models: Dict[str, _ModelWrap] = {}
        self._device = self._detect_device()

    @property
    def device(self) -> str:
        return self._device

    def models_cached(self) -> list[str]:
        return sorted(self._models.keys())

    def _detect_device(self) -> str:
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"

    def _voice_path(self, voice_id: str) -> Path:
        return self._voices_dir / f"{voice_id}.wav"

    def validate_request(self, model_kind: str, voice_id: Optional[str]) -> None:
        if model_kind == "turbo" and not voice_id:
            raise ValueError("turbo requires voice_id (reference clip)")
        if voice_id:
            p = self._voice_path(voice_id)
            if not p.is_file():
                raise FileNotFoundError(f"voice_id not found: {voice_id}")

    def _load_model(self, kind: str) -> _ModelWrap:
        if kind in self._models:
            return self._models[kind]

        if kind == "turbo":
            from chatterbox.tts_turbo import ChatterboxTurboTTS  # type: ignore

            m = ChatterboxTurboTTS.from_pretrained(device=self.device)
        elif kind == "english":
            from chatterbox.tts import ChatterboxTTS  # type: ignore

            m = ChatterboxTTS.from_pretrained(device=self.device)
        elif kind == "multilingual":
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS  # type: ignore

            m = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
        else:
            raise ValueError(f"unknown model kind: {kind}")

        wrap = _ModelWrap(kind=kind, model=m, sr=int(getattr(m, "sr", 24000)))
        self._models[kind] = wrap
        return wrap

    def _generate_sync(
        self,
        *,
        text: str,
        model: str,
        language_id: Optional[str],
        voice_id: Optional[str],
        exaggeration: Optional[float],
        cfg_weight: Optional[float],
        output_path: str,
    ) -> None:
        import torchaudio as ta

        wrap = self._load_model(model)

        kwargs: Dict[str, Any] = {}
        if voice_id:
            kwargs["audio_prompt_path"] = str(self._voice_path(voice_id))
        if model == "multilingual":
            kwargs["language_id"] = (language_id or "de").strip() or "de"
        if exaggeration is not None:
            kwargs["exaggeration"] = float(exaggeration)
        if cfg_weight is not None:
            kwargs["cfg_weight"] = float(cfg_weight)

        try:
            wav = wrap.model.generate(text, **kwargs)
        except TypeError:
            kwargs.pop("exaggeration", None)
            kwargs.pop("cfg_weight", None)
            wav = wrap.model.generate(text, **kwargs)

        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        ta.save(str(out), wav, wrap.sr, format="wav")

    async def generate_to_wav(
        self,
        *,
        text: str,
        model: str,
        language_id: Optional[str],
        voice_id: Optional[str],
        exaggeration: Optional[float],
        cfg_weight: Optional[float],
        output_path: str,
    ) -> None:
        fn = functools.partial(
            self._generate_sync,
            text=text,
            model=model,
            language_id=language_id,
            voice_id=voice_id,
            exaggeration=exaggeration,
            cfg_weight=cfg_weight,
            output_path=output_path,
        )
        await anyio.to_thread.run_sync(fn)

