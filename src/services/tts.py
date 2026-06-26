from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from src.common import PROJECT_ROOT


class SpeechSynthesizer:
    def __init__(
        self,
        model_name: str = "tts_models/zh-CN/baker/tacotron2-DDC-GST",
        output_dir: str | Path = "outputs/runtime/audio",
        prefer_coqui: bool = True,
        coqui_timeout_seconds: int = 300,
    ) -> None:
        self.model_name = model_name
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.prefer_coqui = prefer_coqui
        self.coqui_failed = False
        self.coqui_timeout_seconds = coqui_timeout_seconds
        self.last_backend = "not-run"
        self.last_error: str | None = None

    def _coqui_model_cached(self) -> bool:
        model_dir_name = self.model_name.replace("/", "--")
        tts_home = Path(
            os.environ.get("TTS_HOME", PROJECT_ROOT / "models" / "coqui")
        )
        candidates = (
            tts_home / "tts" / model_dir_name,
            tts_home / model_dir_name,
        )
        return any(
            candidate.is_dir()
            and any(candidate.glob("config*.json"))
            and any(candidate.glob("model*.pth"))
            for candidate in candidates
        )

    def _coqui_wav(self, text: str, path: Path) -> bool:
        if self.coqui_failed:
            return False
        if not self._coqui_model_cached():
            self.coqui_failed = True
            self.last_error = (
                "Coqui Baker model is not cached. Run "
                "`python scripts/prefetch_models.py --include-tts` first."
            )
            return False
        command = [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "coqui_tts_worker.py"),
            "--model",
            self.model_name,
            "--text",
            text,
            "--output",
            str(path),
        ]
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        try:
            completed = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                timeout=self.coqui_timeout_seconds,
                check=False,
                startupinfo=startupinfo,
            )
            generated = (
                completed.returncode == 0
                and path.exists()
                and path.stat().st_size > 46
            )
            if generated:
                self.last_backend = "Coqui TTS Baker"
                self.last_error = None
            else:
                self.last_error = (
                    completed.stderr.strip()
                    or completed.stdout.strip()
                    or f"Coqui exited with code {completed.returncode}."
                )
                self.coqui_failed = True
            return generated
        except subprocess.TimeoutExpired:
            self.coqui_failed = True
            self.last_error = (
                f"Coqui worker timed out after {self.coqui_timeout_seconds}s."
            )
            return False
        except Exception as exc:
            self.coqui_failed = True
            self.last_error = str(exc)
            return False

    @staticmethod
    def _windows_sapi_wav(text: str, path: Path) -> bool:
        if os.name != "nt":
            return False
        script = (
            "$ErrorActionPreference='Stop'; "
            "$voice=New-Object -ComObject SAPI.SpVoice; "
            "$voice.AllowAudioOutputFormatChangesOnNextSet=$true; "
            "$stream=New-Object -ComObject SAPI.SpFileStream; "
            "$zh=$voice.GetVoices() | Where-Object "
            "{$_.GetDescription() -match 'Huihui|Chinese'} | Select-Object -First 1; "
            "if($zh){$voice.Voice=$zh}; "
            "$stream.Open($env:BLIP_TTS_OUT,3,$false); "
            "$voice.AudioOutputStream=$stream; "
            "[void]$voice.Speak($env:BLIP_TTS_TEXT); "
            "$stream.Close()"
        )
        env = os.environ.copy()
        env["BLIP_TTS_OUT"] = str(path.resolve())
        env["BLIP_TTS_TEXT"] = text
        try:
            completed = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            return (
                completed.returncode == 0
                and path.exists()
                and path.stat().st_size > 46
            )
        except (OSError, subprocess.TimeoutExpired):
            return False

    @staticmethod
    def _to_mp3(wav_path: Path, mp3_path: Path) -> bool:
        try:
            import imageio_ffmpeg

            command = [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(wav_path),
                str(mp3_path),
            ]
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            return completed.returncode == 0 and mp3_path.exists()
        except Exception:
            return False

    def synthesize(self, text: str) -> str:
        if not text.strip():
            raise ValueError("Speech text cannot be empty.")
        stem = f"caption_{uuid.uuid4().hex}"
        wav_path = self.output_dir / f"{stem}.wav"
        mp3_path = self.output_dir / f"{stem}.mp3"
        generated = False
        if self.prefer_coqui:
            generated = self._coqui_wav(text, wav_path)
        if not generated:
            generated = self._windows_sapi_wav(text, wav_path)
            if generated:
                self.last_backend = "Windows SAPI Chinese"
        if not generated:
            self.last_backend = "failed"
            raise RuntimeError("Coqui TTS and Windows Chinese speech both failed.")
        if self._to_mp3(wav_path, mp3_path):
            return str(mp3_path)
        return str(wav_path)
