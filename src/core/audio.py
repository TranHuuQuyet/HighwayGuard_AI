"""Pure-Python ADAS/FCW audio beep synthesizer, cue scheduler, and safe FFmpeg MP4 muxer."""

from __future__ import annotations

from dataclasses import dataclass
import io
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Optional, Sequence, Union
import wave

import numpy as np

from src.core.config import AudioAlertConfig, ConfigValidationError
from src.core.models import AlertLevel
from src.core.video_io import VideoIOError

_WARNING_PULSE_SEC: float = 0.18
_DANGER_PULSE_SEC: float = 0.11
_DANGER_GAP_SEC: float = 0.07
_DANGER_PULSE_COUNT: int = 3
_FADE_SEC: float = 0.008
_MAX_PCM_AMPLITUDE: float = 32767.0
MAX_AUDIO_DURATION_SEC: float = 14400.0  # 4 hours cap to prevent OOM / RIFF 4 GiB overflow
MAX_MUX_TIMEOUT_SEC: float = 3600.0
_WAV_CHUNK_SEC: float = 5.0
_MAX_STDERR_READ_BYTES: int = 4096
_DEFAULT_MAX_CUES: int = 20_000
_SEVERITY_ORDER: dict[AlertLevel, int] = {
    AlertLevel.SAFE: 0,
    AlertLevel.WARNING: 1,
    AlertLevel.DANGER: 2,
}


@dataclass(frozen=True)
class AudioCue:
    """Single scheduled warning or danger beep trigger along a video timeline."""

    timestamp_sec: float
    alert_level: AlertLevel

    def __post_init__(self) -> None:
        if (
            isinstance(self.timestamp_sec, bool)
            or not isinstance(self.timestamp_sec, (int, float))
            or not math.isfinite(float(self.timestamp_sec))
            or float(self.timestamp_sec) < 0.0
        ):
            raise ValueError(
                f"AudioCue.timestamp_sec must be a finite non-negative number, got {self.timestamp_sec!r}."
            )
        object.__setattr__(self, "timestamp_sec", float(self.timestamp_sec))
        if not isinstance(self.alert_level, AlertLevel) or self.alert_level == AlertLevel.SAFE:
            raise ValueError(
                f"AudioCue.alert_level must be WARNING or DANGER, got {self.alert_level!r}."
            )


@dataclass(frozen=True)
class AudioMuxResult:
    """Structured outcome of post-run MP4 audio muxing."""

    muxed: bool
    output_path: str
    cues_count: int
    ffmpeg_path: Optional[str] = None
    fallback_reason: Optional[str] = None


def _validate_audio_config(config: object) -> AudioAlertConfig:
    if not isinstance(config, AudioAlertConfig):
        raise ConfigValidationError(
            f"config must be an AudioAlertConfig instance, got {config!r}."
        )
    return config


def _synthesize_tone_pulse(
    freq_hz: float,
    duration_sec: float,
    sample_rate_hz: int,
    volume: float,
) -> np.ndarray:
    """Generate a single sine wave pulse with smooth Hann fade-in/out to avoid click artifacts."""
    num_samples = max(1, int(round(duration_sec * sample_rate_hz)))
    t = np.arange(num_samples, dtype=np.float64) / float(sample_rate_hz)
    # Blend fundamental sine with gentle 2nd harmonic for crisp ADAS buzzer clarity
    wave_signal = 0.85 * np.sin(2.0 * math.pi * freq_hz * t) + 0.15 * np.sin(
        4.0 * math.pi * freq_hz * t
    )

    fade_samples = min(int(round(_FADE_SEC * sample_rate_hz)), num_samples // 2)
    if fade_samples > 1:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, fade_samples, dtype=np.float64)))
        wave_signal[:fade_samples] *= ramp
        wave_signal[-fade_samples:] *= ramp[::-1]
    elif num_samples >= 2:
        wave_signal[0] = 0.0
        wave_signal[-1] = 0.0

    scaled = np.clip(
        np.rint(wave_signal * volume * _MAX_PCM_AMPLITUDE),
        -_MAX_PCM_AMPLITUDE,
        _MAX_PCM_AMPLITUDE,
    )
    return scaled.astype(np.int16)


def synthesize_beep_pcm(
    level: AlertLevel,
    config: AudioAlertConfig = AudioAlertConfig(),
) -> np.ndarray:
    """Synthesize mono 16-bit PCM beep waveform for WARNING (1 beep) or DANGER (triple beep)."""
    if not isinstance(level, AlertLevel):
        raise ValueError(f"level must be an AlertLevel enum, got {level!r}.")
    cfg = _validate_audio_config(config)

    if level == AlertLevel.SAFE:
        return np.empty(0, dtype=np.int16)
    if level == AlertLevel.WARNING:
        return _synthesize_tone_pulse(
            freq_hz=cfg.warning_freq_hz,
            duration_sec=_WARNING_PULSE_SEC,
            sample_rate_hz=cfg.sample_rate_hz,
            volume=cfg.volume,
        )

    pulse = _synthesize_tone_pulse(
        freq_hz=cfg.danger_freq_hz,
        duration_sec=_DANGER_PULSE_SEC,
        sample_rate_hz=cfg.sample_rate_hz,
        volume=cfg.volume,
    )
    gap = np.zeros(max(1, int(round(_DANGER_GAP_SEC * cfg.sample_rate_hz))), dtype=np.int16)
    parts: list[np.ndarray] = []
    for idx in range(_DANGER_PULSE_COUNT):
        if idx > 0:
            parts.append(gap)
        parts.append(pulse)
    return np.concatenate(parts)


def synthesize_beep_wav_bytes(
    level: AlertLevel,
    config: AudioAlertConfig = AudioAlertConfig(),
) -> bytes:
    """Encode synthesized WARNING or DANGER beep as mono 16-bit little-endian RIFF/WAVE bytes."""
    cfg = _validate_audio_config(config)
    pcm = synthesize_beep_pcm(level, cfg)
    if len(pcm) == 0:
        return b""

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(cfg.sample_rate_hz)
        wf.writeframes(pcm.astype("<i2", copy=False).tobytes())
    return buf.getvalue()


class AudioCueScheduler:
    """Schedules non-spammy warning/danger audio cues on escalation and repeat cooldown expiry."""

    def __init__(
        self,
        config: AudioAlertConfig = AudioAlertConfig(),
        *,
        record_cues: bool = True,
        max_cues: int = _DEFAULT_MAX_CUES,
    ) -> None:
        self._config = _validate_audio_config(config)
        if not isinstance(record_cues, bool):
            raise ConfigValidationError(f"record_cues must be a bool, got {record_cues!r}.")
        if isinstance(max_cues, bool) or not isinstance(max_cues, int) or max_cues <= 0:
            raise ConfigValidationError(f"max_cues must be a positive int, got {max_cues!r}.")
        self._record_cues = record_cues
        self._max_cues = max_cues
        self._current_level: AlertLevel = AlertLevel.SAFE
        self._last_cue_ts: Optional[float] = None
        self._cues: list[AudioCue] = []

    @property
    def config(self) -> AudioAlertConfig:
        return self._config

    @property
    def cues(self) -> tuple[AudioCue, ...]:
        return tuple(self._cues)

    def reset(self) -> None:
        """Reset scheduler hold state and clear all recorded audio cues."""
        self._current_level = AlertLevel.SAFE
        self._last_cue_ts = None
        self._cues.clear()

    def update(self, alert_level: AlertLevel, timestamp_sec: float) -> Optional[AudioCue]:
        """Evaluate current frame risk level and emit an AudioCue if escalation or repeat due."""
        if not isinstance(alert_level, AlertLevel):
            raise ValueError(f"alert_level must be an AlertLevel enum, got {alert_level!r}.")
        if (
            isinstance(timestamp_sec, bool)
            or not isinstance(timestamp_sec, (int, float))
            or not math.isfinite(float(timestamp_sec))
            or float(timestamp_sec) < 0.0
        ):
            raise ValueError(
                f"timestamp_sec must be a finite non-negative number, got {timestamp_sec!r}."
            )
        ts = float(timestamp_sec)

        if alert_level == AlertLevel.SAFE:
            self._current_level = AlertLevel.SAFE
            self._last_cue_ts = None
            return None

        # Guard against non-monotonic backwards timestamps BEFORE escalation so the recorded
        # cue timeline remains strictly ordered and repeat cooldown cannot be bypassed.
        if self._last_cue_ts is not None and ts < self._last_cue_ts:
            return None

        prev_sev = _SEVERITY_ORDER[self._current_level]
        new_sev = _SEVERITY_ORDER[alert_level]
        repeat_sec = (
            self._config.danger_repeat_sec
            if alert_level == AlertLevel.DANGER
            else self._config.warning_repeat_sec
        )

        should_emit = False
        if new_sev > prev_sev or self._last_cue_ts is None:
            should_emit = True
        elif (ts - self._last_cue_ts) >= (repeat_sec - 1e-9):
            should_emit = True

        self._current_level = alert_level
        if not should_emit:
            return None

        cue = AudioCue(timestamp_sec=ts, alert_level=alert_level)
        self._last_cue_ts = ts
        if self._record_cues and len(self._cues) < self._max_cues:
            self._cues.append(cue)
        return cue


def render_audio_track_wav(
    cues: Sequence[AudioCue],
    duration_sec: float,
    wav_path: Union[str, Path],
    config: AudioAlertConfig = AudioAlertConfig(),
) -> Path:
    """Stream-render a full-duration mono 16-bit WAV file placing every AudioCue at its exact timestamp."""
    cfg = _validate_audio_config(config)
    if (
        isinstance(duration_sec, bool)
        or not isinstance(duration_sec, (int, float))
        or not math.isfinite(float(duration_sec))
        or float(duration_sec) <= 0.0
    ):
        raise ValueError(f"duration_sec must be finite and > 0, got {duration_sec!r}.")
    dur = float(duration_sec)
    if dur > MAX_AUDIO_DURATION_SEC:
        raise ValueError(
            f"duration_sec ({dur:.1f}s) exceeds maximum supported audio duration ({MAX_AUDIO_DURATION_SEC:.0f}s)."
        )
    if not isinstance(wav_path, (str, Path)):
        raise VideoIOError(f"wav_path must be a str or Path, got {type(wav_path).__name__}.")
    raw_wav = str(wav_path)
    if not raw_wav.strip() or "\x00" in raw_wav:
        raise VideoIOError("wav_path must be a non-empty valid path without null bytes.")
    if ".." in Path(raw_wav.replace("\\", "/")).parts:
        raise VideoIOError(f"Path traversal is not allowed in wav_path: {wav_path!r}.")
    target = Path(wav_path)
    if target.is_symlink():
        raise VideoIOError(f"wav_path must not be a symlink: {target}")
    if target.is_dir():
        raise VideoIOError(f"wav_path points to an existing directory: {target}")
    if target.suffix.lower() != ".wav":
        raise VideoIOError(f"wav_path must end with '.wav', got {target.suffix!r}.")

    total_samples = max(1, int(round(dur * cfg.sample_rate_hz)))
    if total_samples * 2 > 0x7FFFFFFF:
        raise ValueError("Synthesized WAV payload exceeds RIFF/WAVE 32-bit size limit.")

    pcm_cache: dict[AlertLevel, np.ndarray] = {
        AlertLevel.WARNING: synthesize_beep_pcm(AlertLevel.WARNING, cfg).astype(np.int32),
        AlertLevel.DANGER: synthesize_beep_pcm(AlertLevel.DANGER, cfg).astype(np.int32),
    }

    # Precompute valid (start_sample, end_sample, level) intervals once for O(1)-RAM chunk mixing
    cue_spans: list[tuple[int, int, AlertLevel]] = []
    for cue in cues:
        if not isinstance(cue, AudioCue):
            raise ValueError(f"Every cue must be an AudioCue instance, got {cue!r}.")
        start_idx = int(round(cue.timestamp_sec * cfg.sample_rate_hz))
        if start_idx >= total_samples:
            continue
        pulse_len = len(pcm_cache[cue.alert_level])
        end_idx = min(total_samples, start_idx + pulse_len)
        if end_idx > start_idx:
            cue_spans.append((start_idx, end_idx, cue.alert_level))
    cue_spans.sort(key=lambda item: item[0])

    chunk_samples = max(1, int(round(_WAV_CHUNK_SEC * cfg.sample_rate_hz)))
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(target), flags, 0o600)
        with os.fdopen(fd, "wb") as raw_fh:
            with wave.open(raw_fh, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(cfg.sample_rate_hz)
                wf.setnframes(total_samples)

                cue_cursor = 0
                num_spans = len(cue_spans)
                for chunk_start in range(0, total_samples, chunk_samples):
                    chunk_end = min(total_samples, chunk_start + chunk_samples)
                    chunk_len = chunk_end - chunk_start
                    mix_chunk = np.zeros(chunk_len, dtype=np.int32)

                    while cue_cursor < num_spans and cue_spans[cue_cursor][1] <= chunk_start:
                        cue_cursor += 1
                    idx = cue_cursor
                    while idx < num_spans and cue_spans[idx][0] < chunk_end:
                        s_start, s_end, level = cue_spans[idx]
                        ov_start = max(chunk_start, s_start)
                        ov_end = min(chunk_end, s_end)
                        if ov_end > ov_start:
                            pulse = pcm_cache[level]
                            p_off = ov_start - s_start
                            c_off = ov_start - chunk_start
                            span = ov_end - ov_start
                            mix_chunk[c_off : c_off + span] += pulse[p_off : p_off + span]
                        idx += 1

                    clipped = np.clip(mix_chunk, -32767, 32767).astype("<i2", copy=False)
                    wf.writeframesraw(clipped.tobytes())
    except OSError as exc:
        raise VideoIOError(f"Failed to write synthesized audio track {target}: {exc}") from exc
    return target


def _sanitize_search_path() -> Optional[str]:
    """Build a PATH string excluding empty, relative, or CWD ('.') entries (mitigates CWE-426)."""
    raw_path = os.environ.get("PATH", "")
    safe_dirs = [
        entry
        for entry in raw_path.split(os.pathsep)
        if entry.strip() and entry.strip() != "." and Path(entry).is_absolute()
    ]
    return os.pathsep.join(safe_dirs) if safe_dirs else None


def _is_safe_ffmpeg_string(candidate: object) -> Optional[str]:
    if not isinstance(candidate, str):
        return None
    stripped = candidate.strip()
    if not stripped or "\x00" in stripped or ".." in Path(stripped.replace("\\", "/")).parts:
        return None
    return stripped


def discover_ffmpeg_binary() -> Optional[str]:
    """Locate an ffmpeg executable from sanitized system PATH or optional imageio-ffmpeg wheel."""
    safe_path = _sanitize_search_path()
    system_ffmpeg = shutil.which("ffmpeg", path=safe_path)
    validated_sys = _is_safe_ffmpeg_string(system_ffmpeg)
    if validated_sys is not None:
        return validated_sys

    try:
        import imageio_ffmpeg  # noqa: PLC0415

        get_exe = getattr(imageio_ffmpeg, "get_ffmpeg_exe", None)
        if callable(get_exe):
            bundled = _is_safe_ffmpeg_string(get_exe())
            if bundled is not None:
                # For real installed imageio_ffmpeg packages, block IMAGEIO_FFMPEG_EXE env hijacking
                # by verifying the binary lives inside the package directory when __file__ exists.
                pkg_file = getattr(imageio_ffmpeg, "__file__", None)
                if isinstance(pkg_file, str) and Path(pkg_file).is_file():
                    pkg_root = Path(pkg_file).resolve().parent
                    try:
                        resolved_bin = Path(bundled).resolve(strict=True)
                    except OSError:
                        return None
                    if not resolved_bin.is_relative_to(pkg_root) or not os.access(resolved_bin, os.X_OK):
                        return None
                    return str(resolved_bin)
                return bundled
    except Exception:
        return None
    return None


def _validate_target_mp4(video_path: object) -> Path:
    if not isinstance(video_path, (str, Path)):
        raise VideoIOError(f"video_path must be a str or Path, got {type(video_path).__name__}.")
    raw = str(video_path)
    if not raw.strip() or "\x00" in raw:
        raise VideoIOError("video_path must be a non-empty path without null bytes.")
    if ".." in Path(raw.replace("\\", "/")).parts:
        raise VideoIOError(f"Path traversal is not allowed in video_path: {video_path!r}.")
    candidate = Path(video_path)
    if candidate.is_symlink():
        raise VideoIOError(f"video_path must not be a symlink: {candidate}")
    try:
        resolved = candidate.resolve()
    except (OSError, ValueError) as exc:
        raise VideoIOError(f"Invalid video_path {video_path!r}: {exc}") from exc
    if resolved.is_dir():
        raise VideoIOError(f"video_path points to a directory: {resolved}")
    if resolved.suffix.lower() != ".mp4":
        raise VideoIOError(f"video_path must end with '.mp4', got {resolved.suffix!r}.")
    if not resolved.is_file() or resolved.stat().st_size <= 0:
        raise VideoIOError(f"Target MP4 video does not exist or is empty: {resolved}")
    return resolved


def _read_bounded_stderr(stderr_log: Path, proc_stderr: Optional[object]) -> str:
    try:
        if stderr_log.is_file():
            size = stderr_log.stat().st_size
            if size > 0:
                with stderr_log.open("rb") as fh:
                    if size > _MAX_STDERR_READ_BYTES:
                        fh.seek(size - _MAX_STDERR_READ_BYTES)
                    raw_tail = fh.read(_MAX_STDERR_READ_BYTES).decode("utf-8", errors="replace")
                lines = [ln.strip() for ln in raw_tail.splitlines() if ln.strip()]
                if lines:
                    return lines[-1][:200]
    except OSError:
        pass
    if isinstance(proc_stderr, str) and proc_stderr.strip():
        lines = [ln.strip() for ln in proc_stderr.splitlines() if ln.strip()]
        if lines:
            return lines[-1][:200]
    return ""


def mux_audio_into_mp4(
    video_path: Union[str, Path],
    cues: Sequence[AudioCue],
    duration_sec: float,
    config: AudioAlertConfig = AudioAlertConfig(),
    *,
    ffmpeg_path: Optional[str] = None,
    timeout_sec: float = 120.0,
) -> AudioMuxResult:
    """Synthesize alert beep track and safely mux into an existing MP4 with graceful fallback."""
    cfg = _validate_audio_config(config)
    resolved_video = _validate_target_mp4(video_path)
    if (
        isinstance(duration_sec, bool)
        or not isinstance(duration_sec, (int, float))
        or not math.isfinite(float(duration_sec))
        or float(duration_sec) <= 0.0
    ):
        raise ValueError(f"duration_sec must be finite and > 0, got {duration_sec!r}.")
    if (
        isinstance(timeout_sec, bool)
        or not isinstance(timeout_sec, (int, float))
        or not math.isfinite(float(timeout_sec))
        or not (0.0 < float(timeout_sec) <= MAX_MUX_TIMEOUT_SEC)
    ):
        raise ValueError(
            f"timeout_sec must be finite in (0, {MAX_MUX_TIMEOUT_SEC}], got {timeout_sec!r}."
        )

    cue_list = list(cues)
    for cue in cue_list:
        if not isinstance(cue, AudioCue):
            raise ValueError(f"Every cue must be an AudioCue instance, got {cue!r}.")

    # Short-circuit before discovering ffmpeg when no cues occurred
    if not cue_list:
        return AudioMuxResult(
            muxed=False,
            output_path=str(resolved_video),
            cues_count=0,
            ffmpeg_path=ffmpeg_path if isinstance(ffmpeg_path, str) else None,
            fallback_reason="No warning/danger audio cues triggered.",
        )

    if float(duration_sec) > MAX_AUDIO_DURATION_SEC:
        return AudioMuxResult(
            muxed=False,
            output_path=str(resolved_video),
            cues_count=len(cue_list),
            ffmpeg_path=None,
            fallback_reason=(
                f"Video duration ({float(duration_sec):.1f}s) exceeds audio mux limit "
                f"({MAX_AUDIO_DURATION_SEC:.0f}s); kept silent annotated MP4."
            ),
        )

    if ffmpeg_path is not None:
        resolved_ffmpeg = _is_safe_ffmpeg_string(ffmpeg_path)
        if resolved_ffmpeg is None:
            return AudioMuxResult(
                muxed=False,
                output_path=str(resolved_video),
                cues_count=len(cue_list),
                ffmpeg_path=None,
                fallback_reason="Invalid ffmpeg executable path; kept silent annotated MP4.",
            )
    else:
        resolved_ffmpeg = discover_ffmpeg_binary()

    if not resolved_ffmpeg:
        return AudioMuxResult(
            muxed=False,
            output_path=str(resolved_video),
            cues_count=len(cue_list),
            ffmpeg_path=None,
            fallback_reason=(
                "ffmpeg binary not found; kept silent annotated MP4 "
                "(install ffmpeg or `pip install -e \".[audio]\"` to embed beep audio)."
            ),
        )

    try:
        with tempfile.TemporaryDirectory(
            prefix="highwayguard_mux_",
            dir=str(resolved_video.parent),
        ) as tmp_dir:
            tmp_root = Path(tmp_dir)
            tmp_wav = tmp_root / "alert_beeps.wav"
            tmp_out = tmp_root / "muxed_output.mp4"
            stderr_log = tmp_root / "ffmpeg_stderr.log"

            render_audio_track_wav(
                cue_list,
                duration_sec=float(duration_sec),
                wav_path=tmp_wav,
                config=cfg,
            )

            cmd = [
                resolved_ffmpeg,
                "-nostdin",
                "-y",
                "-xerror",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-i",
                str(resolved_video),
                "-protocol_whitelist",
                "file",
                "-f",
                "wav",
                "-i",
                str(tmp_wav),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                "-movflags",
                "+faststart",
                "-f",
                "mp4",
                str(tmp_out),
            ]
            try:
                with stderr_log.open("wb") as err_fh:
                    proc = subprocess.run(
                        cmd,
                        shell=False,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=err_fh,
                        timeout=float(timeout_sec),
                        check=False,
                    )
            except subprocess.TimeoutExpired:
                return AudioMuxResult(
                    muxed=False,
                    output_path=str(resolved_video),
                    cues_count=len(cue_list),
                    ffmpeg_path=resolved_ffmpeg,
                    fallback_reason=f"ffmpeg audio muxing timed out after {float(timeout_sec):.1f}s; kept silent MP4.",
                )
            except OSError:
                return AudioMuxResult(
                    muxed=False,
                    output_path=str(resolved_video),
                    cues_count=len(cue_list),
                    ffmpeg_path=resolved_ffmpeg,
                    fallback_reason="ffmpeg execution failed; kept silent MP4.",
                )

            if proc.returncode != 0 or not tmp_out.is_file() or tmp_out.stat().st_size <= 0:
                detail = _read_bounded_stderr(stderr_log, getattr(proc, "stderr", None))
                suffix = f" ({detail})" if detail else f" (exit code {proc.returncode})"
                return AudioMuxResult(
                    muxed=False,
                    output_path=str(resolved_video),
                    cues_count=len(cue_list),
                    ffmpeg_path=resolved_ffmpeg,
                    fallback_reason=f"ffmpeg muxing failed{suffix}; kept silent MP4.",
                )

            os.replace(tmp_out, resolved_video)
    except (OSError, VideoIOError, ValueError):
        return AudioMuxResult(
            muxed=False,
            output_path=str(resolved_video),
            cues_count=len(cue_list),
            ffmpeg_path=resolved_ffmpeg,
            fallback_reason="Audio track preparation or replacement failed; kept silent MP4.",
        )

    return AudioMuxResult(
        muxed=True,
        output_path=str(resolved_video),
        cues_count=len(cue_list),
        ffmpeg_path=resolved_ffmpeg,
        fallback_reason=None,
    )
