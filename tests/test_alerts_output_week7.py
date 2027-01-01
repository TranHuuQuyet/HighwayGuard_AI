"""Offline CPU unit and integration tests for SPEC-007 (Week 7).

Covers:
- AC-1: AudioAlertConfig, PipelineConfig & DashboardSettings visual/audio toggles
- AC-2: Pure-Python WAV beep synthesis (WARNING single beep, DANGER triple beep) & AudioCueScheduler
- AC-3: Dynamic FrameVisualizer colors, alert borders, top banners & overlay toggle
- AC-4: Full-duration WAV track mixing & safe FFmpeg MP4 audio muxing with graceful fallback
- AC-5: Standalone CLI flags (--alert-overlay / --audio-alerts) & HighwayPipeline wiring
- AC-6: Dashboard sidebar toggles, live browser audio anti-spam, risk banner, toast & MP4 muxing
- AC-7: Architecture boundaries (no Any/streamlit/sqlite3/OS-audio in src/core/), pyproject & docs sync
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import math
from pathlib import Path
import subprocess
import sys
import types
from typing import Optional
from unittest.mock import patch
import wave

import numpy as np
import pytest

from src.app.controller import (
    DashboardSessionRunner,
    DashboardSettings,
    SessionRunResult,
    build_pipeline_config,
)
from src.core.audio import (
    MAX_AUDIO_DURATION_SEC,
    MAX_MUX_TIMEOUT_SEC,
    AudioCue,
    AudioMuxResult,
    AudioCueScheduler,
    discover_ffmpeg_binary,
    mux_audio_into_mp4,
    render_audio_track_wav,
    synthesize_beep_pcm,
    synthesize_beep_wav_bytes,
)
from src.core.cli import build_arg_parser, main as cli_main
from src.core.config import (
    AlertThresholds,
    AudioAlertConfig,
    CameraConfig,
    ConfigValidationError,
    PipelineConfig,
)
from src.core.models import (
    AlertLevel,
    BoundingBox,
    FrameAnalysisResult,
    LeadKinematics,
    TrackedVehicle,
    VehicleClass,
    VideoRunSummary,
    ZoneDensity,
)
from src.core.pipeline import HighwayPipeline
from src.core.video_io import VideoIOError, VideoReader, VideoWriter
from src.core.visualizer import FrameVisualizer
from src.storage.event_store import AlertEventStore

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_MODULE_PATH = PROJECT_ROOT / "src" / "app" / "dashboard.py"


class _ScriptedDetector:
    """Deterministic offline detector yielding scripted detections per frame."""

    def __init__(self, frames: list[list[TrackedVehicle]], device: str = "cpu") -> None:
        self._frames = frames
        self._device = device
        self._idx = 0

    @property
    def device(self) -> str:
        return self._device

    def reset(self) -> None:
        self._idx = 0

    def detect_and_track(self, frame_bgr: np.ndarray) -> list[TrackedVehicle]:
        if self._idx < len(self._frames):
            out = list(self._frames[self._idx])
        else:
            out = []
        self._idx += 1
        return out


def _create_synthetic_video(
    path: Path,
    num_frames: int = 8,
    width: int = 320,
    height: int = 180,
    fps: float = 10.0,
) -> Path:
    with VideoWriter(path, width=width, height=height, fps=fps) as writer:
        for idx in range(num_frames):
            frame = np.full((height, width, 3), fill_value=(20 + idx * 5) % 255, dtype=np.uint8)
            writer.write(frame)
    return path


def _make_lead_detection(
    track_id: int,
    *,
    bbox_height: float,
    frame_width: int = 320,
    frame_height: int = 180,
) -> TrackedVehicle:
    cx = frame_width / 2.0
    y2 = frame_height * 0.88
    y1 = max(2.0, y2 - bbox_height)
    half_w = min(frame_width * 0.25, max(10.0, bbox_height * 0.6))
    return TrackedVehicle(
        track_id=track_id,
        vehicle_class=VehicleClass.CAR,
        confidence=0.92,
        bbox=BoundingBox(x1=cx - half_w, y1=y1, x2=cx + half_w, y2=y2),
    )


class _FakeUploadedFile:
    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


class _FakePlaceholderV7:
    def __init__(self, st_mod: "_FakeStreamlitV7") -> None:
        self._st = st_mod

    def image(self, img: object, **kwargs: object) -> None:
        self._st.images.append((img, kwargs))

    def metric(self, label: str, value: object) -> None:
        self._st.metrics.append((label, value))

    def line_chart(self, data: object, x: Optional[str] = None, y: Optional[object] = None) -> None:
        self._st.charts.append(("line", data))

    def bar_chart(self, data: object, x: Optional[str] = None, y: Optional[object] = None) -> None:
        self._st.charts.append(("bar", data))

    def markdown(self, body: str, unsafe_allow_html: bool = False) -> None:
        self._st.markdowns.append((body, unsafe_allow_html))

    def audio(
        self,
        data: object,
        format: str = "audio/wav",
        autoplay: bool = False,
    ) -> None:
        self._st.audios.append((data, format, autoplay))

    def empty(self) -> None:
        self._st.cleared_placeholders += 1


class _FakeContextBlockV7:
    def __init__(self, st_mod: "_FakeStreamlitV7") -> None:
        self._st = st_mod

    def __enter__(self) -> "_FakeContextBlockV7":
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        return None

    def empty(self) -> _FakePlaceholderV7:
        return _FakePlaceholderV7(self._st)

    def metric(self, label: str, value: object) -> None:
        self._st.metrics.append((label, value))

    def selectbox(self, label: str, options: list[object], index: int = 0) -> object:
        return options[index]

    def download_button(
        self,
        label: str,
        data: object,
        file_name: str,
        mime: str,
    ) -> None:
        self._st.downloads.append((label, data, file_name, mime))


class _FakeSidebarV7:
    def __init__(self, st_mod: "_FakeStreamlitV7") -> None:
        self._st = st_mod

    def header(self, text: str) -> None:
        pass

    def subheader(self, text: str) -> None:
        pass

    def info(self, text: str) -> None:
        self._st.infos.append(text)

    def radio(self, label: str, options: tuple[str, ...], horizontal: bool = False) -> str:
        return str(self._st.sidebar_overrides.get(label, options[0]))

    def file_uploader(self, label: str, type: list[str]) -> object:
        return self._st.sidebar_overrides.get(label, None)

    def selectbox(
        self,
        label: str,
        options: list[object],
        index: int = 0,
        format_func: Optional[object] = None,
    ) -> object:
        self._st.selectboxes[label] = list(options)
        if label in self._st.sidebar_overrides:
            return self._st.sidebar_overrides[label]
        return options[index]

    def slider(
        self,
        label: str,
        min_value: float,
        max_value: float,
        value: float,
        step: float,
        disabled: bool = False,
    ) -> float:
        return self._st.sidebar_overrides.get(label, value)  # type: ignore[return-value]

    def checkbox(self, label: str, value: bool = False) -> bool:
        self._st.checkboxes[label] = value
        return bool(self._st.sidebar_overrides.get(label, value))

    def number_input(
        self,
        label: str,
        min_value: float,
        max_value: float,
        value: float,
        step: float,
    ) -> float:
        return self._st.sidebar_overrides.get(label, value)  # type: ignore[return-value]


class _FakeStreamlitV7(types.ModuleType):
    def __init__(self) -> None:
        super().__init__("streamlit")
        self.sidebar = _FakeSidebarV7(self)
        self.sidebar_overrides: dict[str, object] = {}
        self.selectboxes: dict[str, list[object]] = {}
        self.checkboxes: dict[str, bool] = {}
        self.button_clicked: bool = False
        self.session_state: dict[str, object] = {}
        self.images: list[tuple[object, dict[str, object]]] = []
        self.metrics: list[tuple[str, object]] = []
        self.charts: list[tuple[str, object]] = []
        self.markdowns: list[tuple[str, bool]] = []
        self.audios: list[tuple[object, str, bool]] = []
        self.toasts: list[tuple[str, Optional[str]]] = []
        self.downloads: list[tuple[str, object, str, str]] = []
        self.infos: list[str] = []
        self.warnings: list[str] = []
        self.errors: list[str] = []
        self.successes: list[str] = []
        self.cleared_placeholders: int = 0

    def set_page_config(self, page_title: str = "", layout: str = "wide") -> None:
        pass

    def title(self, text: str) -> None:
        pass

    def subheader(self, text: str) -> None:
        pass

    def tabs(self, labels: list[str]) -> list[_FakeContextBlockV7]:
        return [_FakeContextBlockV7(self) for _ in labels]

    def columns(self, spec: object) -> list[_FakeContextBlockV7]:
        count = spec if isinstance(spec, int) else len(spec)  # type: ignore[arg-type]
        return [_FakeContextBlockV7(self) for _ in range(count)]

    def button(self, label: str, type: str = "secondary") -> bool:
        return self.button_clicked

    def empty(self) -> _FakePlaceholderV7:
        return _FakePlaceholderV7(self)

    def info(self, text: str) -> None:
        self.infos.append(text)

    def warning(self, text: str) -> None:
        self.warnings.append(text)

    def error(self, text: str) -> None:
        self.errors.append(text)

    def success(self, text: str) -> None:
        self.successes.append(text)

    def toast(self, body: str, icon: Optional[str] = None) -> None:
        self.toasts.append((body, icon))

    def download_button(
        self,
        label: str,
        data: object,
        file_name: str,
        mime: str,
    ) -> None:
        self.downloads.append((label, data, file_name, mime))

    def dataframe(self, data: object, **kwargs: object) -> None:
        pass

    def image(self, img: object, **kwargs: object) -> None:
        self.images.append((img, kwargs))


def _load_dashboard_with_fake_st(fake_st: _FakeStreamlitV7) -> types.ModuleType:
    module_name = f"_test_dashboard_w7_{id(fake_st)}"
    spec = importlib.util.spec_from_file_location(module_name, DASHBOARD_MODULE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"streamlit": fake_st}):
        spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# AC-1: Config & Toggle Validation
# ---------------------------------------------------------------------------


def test_ac1_audio_and_visual_config_validation() -> None:
    audio_cfg = AudioAlertConfig()
    assert audio_cfg.sample_rate_hz == 22050
    assert audio_cfg.warning_freq_hz == pytest.approx(880.0)
    assert audio_cfg.danger_freq_hz == pytest.approx(1320.0)
    assert audio_cfg.volume == pytest.approx(0.65)
    assert audio_cfg.warning_repeat_sec == pytest.approx(2.5)
    assert audio_cfg.danger_repeat_sec == pytest.approx(1.2)

    # Invalid AudioAlertConfig bounds and types
    for bad_sr in (True, 0, 7999, 48001, 22050.5, "22050"):
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(sample_rate_hz=bad_sr)  # type: ignore[arg-type]

    for bad_freq in (True, 199.9, 6000.1, math.nan, math.inf, -500.0):
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(warning_freq_hz=bad_freq)  # type: ignore[arg-type]
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(danger_freq_hz=bad_freq)  # type: ignore[arg-type]

    for bad_vol in (True, 0.0, -0.1, 1.01, math.nan, math.inf):
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(volume=bad_vol)  # type: ignore[arg-type]

    for bad_rep in (True, 0.0, -0.5, math.nan, math.inf):
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(warning_repeat_sec=bad_rep)  # type: ignore[arg-type]
        with pytest.raises(ConfigValidationError):
            AudioAlertConfig(danger_repeat_sec=bad_rep)  # type: ignore[arg-type]

    # PipelineConfig defaults and validation
    default_pipe = PipelineConfig()
    assert default_pipe.enable_alert_overlay is True
    assert default_pipe.enable_audio_alerts is True
    assert isinstance(default_pipe.audio_config, AudioAlertConfig)

    custom_pipe = PipelineConfig(
        enable_alert_overlay=False,
        enable_audio_alerts=False,
        audio_config=AudioAlertConfig(sample_rate_hz=16000, volume=0.8),
    )
    assert custom_pipe.enable_alert_overlay is False
    assert custom_pipe.enable_audio_alerts is False
    assert custom_pipe.audio_config.sample_rate_hz == 16000

    for bad_bool in ("yes", 1, 0, None):
        with pytest.raises(ConfigValidationError):
            PipelineConfig(enable_alert_overlay=bad_bool)  # type: ignore[arg-type]
        with pytest.raises(ConfigValidationError):
            PipelineConfig(enable_audio_alerts=bad_bool)  # type: ignore[arg-type]
    with pytest.raises(ConfigValidationError):
        PipelineConfig(audio_config="invalid")  # type: ignore[arg-type]

    # DashboardSettings defaults, propagation & validation
    default_dash = DashboardSettings()
    assert default_dash.enable_alert_overlay is True
    assert default_dash.enable_audio_alerts is True
    mapped_default = build_pipeline_config(default_dash)
    assert mapped_default.enable_alert_overlay is True
    assert mapped_default.enable_audio_alerts is True

    mapped_off = build_pipeline_config(
        DashboardSettings(enable_alert_overlay=False, enable_audio_alerts=False)
    )
    assert mapped_off.enable_alert_overlay is False
    assert mapped_off.enable_audio_alerts is False

    with pytest.raises(ConfigValidationError):
        build_pipeline_config(DashboardSettings(enable_alert_overlay="true"))  # type: ignore[arg-type]
    with pytest.raises(ConfigValidationError):
        build_pipeline_config(DashboardSettings(enable_audio_alerts=1))  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# AC-2: Pure-Python Beep Synthesis & Anti-Spam Scheduler
# ---------------------------------------------------------------------------


def test_ac2_beep_synthesis_waveforms_and_wav_encoding() -> None:
    cfg = AudioAlertConfig(sample_rate_hz=22050, warning_freq_hz=880.0, danger_freq_hz=1320.0, volume=0.65)

    # SAFE produces empty PCM & empty bytes
    safe_pcm = synthesize_beep_pcm(AlertLevel.SAFE, cfg)
    assert isinstance(safe_pcm, np.ndarray)
    assert safe_pcm.dtype == np.int16
    assert safe_pcm.ndim == 1 and len(safe_pcm) == 0
    assert synthesize_beep_wav_bytes(AlertLevel.SAFE, cfg) == b""

    # WARNING: single 180 ms pulse with smooth fade-in/out
    warn_pcm = synthesize_beep_pcm(AlertLevel.WARNING, cfg)
    assert warn_pcm.dtype == np.int16
    expected_warn_samples = int(round(0.18 * cfg.sample_rate_hz))
    assert abs(len(warn_pcm) - expected_warn_samples) <= 2
    assert abs(int(warn_pcm[0])) <= 50
    assert abs(int(warn_pcm[-1])) <= 50
    max_warn = int(np.max(np.abs(warn_pcm)))
    assert 15000 <= max_warn <= 25000

    # DANGER: triple beep "bip-bip-bip" (3 x 110ms pulses separated by 2 x 70ms silence = 470ms)
    danger_pcm = synthesize_beep_pcm(AlertLevel.DANGER, cfg)
    assert danger_pcm.dtype == np.int16
    expected_danger_samples = int(round(0.47 * cfg.sample_rate_hz))
    assert abs(len(danger_pcm) - expected_danger_samples) <= 4
    # Verify 3 non-silent pulses and 2 silent gaps
    p = int(round(0.11 * cfg.sample_rate_hz))
    g = int(round(0.07 * cfg.sample_rate_hz))
    pulse1 = danger_pcm[:p]
    gap1 = danger_pcm[p + 10 : p + g - 10]
    pulse2 = danger_pcm[p + g : 2 * p + g]
    gap2 = danger_pcm[2 * p + g + 10 : 2 * p + 2 * g - 10]
    pulse3 = danger_pcm[2 * p + 2 * g :]
    assert int(np.max(np.abs(pulse1))) >= 15000
    assert int(np.max(np.abs(pulse2))) >= 15000
    assert int(np.max(np.abs(pulse3))) >= 15000
    assert int(np.max(np.abs(gap1))) == 0
    assert int(np.max(np.abs(gap2))) == 0

    # Valid mono 16-bit WAV headers for WARNING and DANGER
    for level, expected_len in ((AlertLevel.WARNING, len(warn_pcm)), (AlertLevel.DANGER, len(danger_pcm))):
        wav_bytes = synthesize_beep_wav_bytes(level, cfg)
        assert wav_bytes[:4] == b"RIFF"
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == cfg.sample_rate_hz
            assert wf.getnframes() == expected_len


def test_ac2_audio_cue_scheduler_escalation_cooldown_and_edge_cases() -> None:
    # AudioCue validation
    with pytest.raises(ValueError):
        AudioCue(timestamp_sec=1.0, alert_level=AlertLevel.SAFE)
    with pytest.raises(ValueError):
        AudioCue(timestamp_sec=-0.1, alert_level=AlertLevel.WARNING)
    with pytest.raises(ValueError):
        AudioCue(timestamp_sec=math.nan, alert_level=AlertLevel.DANGER)

    cfg = AudioAlertConfig(warning_repeat_sec=2.5, danger_repeat_sec=1.2)
    sched = AudioCueScheduler(cfg)

    # SAFE emits nothing
    assert sched.update(AlertLevel.SAFE, 0.0) is None
    assert sched.update(AlertLevel.SAFE, 0.5) is None
    assert sched.cues == ()

    # Escalation SAFE -> WARNING fires immediately
    c1 = sched.update(AlertLevel.WARNING, 1.0)
    assert c1 == AudioCue(timestamp_sec=1.0, alert_level=AlertLevel.WARNING)

    # Staying in WARNING suppresses spam within 2.5s cooldown
    assert sched.update(AlertLevel.WARNING, 1.1) is None
    assert sched.update(AlertLevel.WARNING, 2.0) is None
    assert sched.update(AlertLevel.WARNING, 3.49) is None

    # Repeat fires once cooldown expires
    c2 = sched.update(AlertLevel.WARNING, 3.5)
    assert c2 == AudioCue(timestamp_sec=3.5, alert_level=AlertLevel.WARNING)

    # Upward escalation WARNING -> DANGER fires immediately even inside WARNING cooldown
    c3 = sched.update(AlertLevel.DANGER, 3.6)
    assert c3 == AudioCue(timestamp_sec=3.6, alert_level=AlertLevel.DANGER)

    # Staying in DANGER respects 1.2s repeat cooldown
    assert sched.update(AlertLevel.DANGER, 4.0) is None
    assert sched.update(AlertLevel.DANGER, 4.79) is None
    c4 = sched.update(AlertLevel.DANGER, 4.8)
    assert c4 == AudioCue(timestamp_sec=4.8, alert_level=AlertLevel.DANGER)

    # De-escalation to SAFE resets hold state so next WARNING fires immediately
    assert sched.update(AlertLevel.SAFE, 5.0) is None
    c5 = sched.update(AlertLevel.WARNING, 5.1)
    assert c5 == AudioCue(timestamp_sec=5.1, alert_level=AlertLevel.WARNING)

    assert len(sched.cues) == 5

    # Edge cases: invalid timestamps raise ValueError; backwards timestamp handled safely
    with pytest.raises(ValueError):
        sched.update(AlertLevel.WARNING, -1.0)
    with pytest.raises(ValueError):
        sched.update(AlertLevel.DANGER, math.inf)
    with pytest.raises(ValueError):
        sched.update(AlertLevel.DANGER, True)  # type: ignore[arg-type]

    # Non-monotonic backwards timestamps (both same-level and escalating) are dropped cleanly,
    # preserving strictly ordered cue timestamps and NOT resetting repeat cooldown.
    assert sched.update(AlertLevel.WARNING, 2.0) is None
    assert sched.update(AlertLevel.DANGER, 2.1) is None
    assert sched.update(AlertLevel.WARNING, 5.2) is None  # Still within 2.5s of t=5.1!
    cue_timestamps = [c.timestamp_sec for c in sched.cues]
    assert cue_timestamps == sorted(cue_timestamps)
    assert len(sched.cues) == 5

    # record_cues=False emits live cues without accumulating memory
    live_sched = AudioCueScheduler(cfg, record_cues=False)
    assert live_sched.update(AlertLevel.DANGER, 1.0) == AudioCue(1.0, AlertLevel.DANGER)
    assert live_sched.cues == ()

    sched.reset()
    assert sched.cues == ()
    assert sched.update(AlertLevel.DANGER, 0.2) == AudioCue(0.2, AlertLevel.DANGER)


# ---------------------------------------------------------------------------
# AC-3: Visual Alert Border, Banner & Dynamic Colors
# ---------------------------------------------------------------------------


def test_ac3_visualizer_dynamic_colors_border_banner_pulse_and_toggle() -> None:
    roi_poly = np.array([[192, 684], [538, 418], [742, 418], [1088, 684]], dtype=np.int32)
    lead_box = BoundingBox(580.0, 420.0, 700.0, 560.0)
    lead_v = TrackedVehicle(1, VehicleClass.CAR, 0.92, lead_box, True, True, distance_m=10.5)

    def _make_result(level: AlertLevel, ts: float = 0.1) -> FrameAnalysisResult:
        return FrameAnalysisResult(
            frame_index=1,
            timestamp_sec=ts,
            frame_width=1280,
            frame_height=720,
            vehicles=(lead_v,),
            lead_vehicle=lead_v,
            density=ZoneDensity(0, 1, 0),
            inference_ms=10.0,
            fps=30.0,
            lead_kinematics=LeadKinematics(
                track_id=1,
                raw_distance_m=10.5,
                smoothed_distance_m=10.5,
                relative_velocity_mps=4.5,
                ttc_sec=2.3 if level != AlertLevel.SAFE else None,
                alert_level=level,
            ),
        )

    blank = np.zeros((720, 1280, 3), dtype=np.uint8)

    with pytest.raises(ConfigValidationError):
        FrameVisualizer(roi_poly, (0.33, 0.67), enable_alert_overlay="yes")  # type: ignore[arg-type]

    vis_on = FrameVisualizer(roi_poly, (0.33, 0.67), enable_alert_overlay=True)
    vis_off = FrameVisualizer(roi_poly, (0.33, 0.67), enable_alert_overlay=False)

    img_safe = vis_on.annotate(blank, _make_result(AlertLevel.SAFE, ts=0.10))
    img_warn = vis_on.annotate(blank, _make_result(AlertLevel.WARNING, ts=0.10))
    img_danger_hi = vis_on.annotate(blank, _make_result(AlertLevel.DANGER, ts=0.10))
    img_danger_lo = vis_on.annotate(blank, _make_result(AlertLevel.DANGER, ts=0.35))

    # SAFE: no alert border at outer bottom-right / top-right corners; lead box NOT red
    assert int(np.max(img_safe[2, 1277])) == 0
    assert int(np.max(img_safe[717, 1277])) == 0
    # Sample lead box bottom edge pixel (x=640, y=560) -> cyan/teal (B and G > R)
    lead_edge_patch = img_safe[557:563, 635:645]
    assert float(lead_edge_patch[:, :, 0].max()) > float(lead_edge_patch[:, :, 2].max())

    # WARNING: amber/orange border along all 4 outer edges + top banner + ROI tint shift
    for edge_px in (img_warn[2, 640], img_warn[717, 640], img_warn[360, 2], img_warn[360, 1277]):
        assert int(edge_px[2]) > 200 and int(edge_px[1]) > 100 and int(edge_px[0]) < 80
    assert not np.array_equal(img_safe[12:55, 500:780], img_warn[12:55, 500:780])
    # ROI interior pixel (x=640, y=640) shifts color from SAFE -> WARNING -> DANGER
    assert not np.array_equal(img_safe[640, 640], img_warn[640, 640])
    assert not np.array_equal(img_warn[640, 640], img_danger_hi[640, 640])

    # DANGER: thick red border along all 4 outer edges + deterministic ~2Hz pulse
    for edge_px in (img_danger_hi[4, 640], img_danger_hi[715, 640], img_danger_hi[360, 4], img_danger_hi[360, 1275]):
        assert int(edge_px[2]) > 200 and int(edge_px[0]) < 90
    danger_edge_hi = img_danger_hi[4, 1270]
    danger_edge_lo = img_danger_lo[4, 1270]
    assert int(danger_edge_lo[2]) > 100 and int(danger_edge_lo[0]) < 90
    assert not np.array_equal(danger_edge_hi, danger_edge_lo)
    assert not np.array_equal(img_warn, img_danger_hi)

    # NaN timestamp in DANGER frame must not crash pulsing
    img_danger_nan = vis_on.annotate(blank, _make_result(AlertLevel.DANGER, ts=math.nan))
    assert img_danger_nan.shape == (720, 1280, 3)

    # Toggle OFF: no outer border, no banner, and lead box stays non-red even during DANGER
    img_danger_off = vis_off.annotate(blank, _make_result(AlertLevel.DANGER, ts=0.10))
    assert int(np.max(img_danger_off[2, 1277])) == 0
    assert int(np.max(img_danger_off[717, 1277])) == 0
    assert int(np.max(img_danger_off[18:50, 560:720])) == 0
    lead_off_patch = img_danger_off[557:563, 635:645]
    assert float(lead_off_patch[:, :, 0].max()) > float(lead_off_patch[:, :, 2].max())
    assert not np.array_equal(img_danger_hi, img_danger_off)

    # Medium 640x360 frame: banner drops cleanly below HUD (never paints red over top-left HUD background)
    med_poly = np.array([[96, 342], [269, 209], [371, 209], [544, 342]], dtype=np.int32)
    med_vis = FrameVisualizer(med_poly, (0.33, 0.67), enable_alert_overlay=True)
    med_lead = TrackedVehicle(
        1, VehicleClass.CAR, 0.9, BoundingBox(280.0, 210.0, 360.0, 290.0), True, True, distance_m=8.0
    )
    med_res = FrameAnalysisResult(
        0, 0.1, 640, 360, (med_lead,), med_lead, ZoneDensity(0, 1, 0), 5.0, 30.0,
        lead_kinematics=LeadKinematics(1, 8.0, 8.0, 5.0, 1.6, AlertLevel.DANGER),
    )
    med_out = med_vis.annotate(np.zeros((360, 640, 3), dtype=np.uint8), med_res)
    # Top-left HUD dark fill pixel (y=22, x=22) stays dark slate (~11..30), NOT overwritten by red banner (R~210)
    assert int(med_out[22, 22, 2]) < 80

    # Boundary 240x120 frame: banner text shrinks cleanly and never overflows into right border strip
    min_poly = np.array([[30, 114], [95, 65], [145, 65], [210, 114]], dtype=np.int32)
    min_vis = FrameVisualizer(min_poly, (0.33, 0.67), enable_alert_overlay=True)
    min_lead = TrackedVehicle(
        1, VehicleClass.CAR, 0.9, BoundingBox(100.0, 65.0, 140.0, 108.0), True, True, distance_m=10.5
    )
    min_res = FrameAnalysisResult(
        0, 0.1, 240, 120, (min_lead,), min_lead, ZoneDensity(0, 1, 0), 5.0, 30.0,
        lead_kinematics=LeadKinematics(1, 10.5, 10.5, 5.0, 2.3, AlertLevel.DANGER),
    )
    min_out = min_vis.annotate(np.zeros((120, 240, 3), dtype=np.uint8), min_res)
    # Rightmost border column (x=239) stays pure red border, untouched by white banner text
    assert int(np.max(min_out[:, 239, 0])) <= 60

    # Small frame edge case (< 240x120) must render cleanly without OpenCV errors
    tiny_poly = np.array([[20, 95], [70, 55], [110, 55], [160, 95]], dtype=np.int32)
    tiny_vis = FrameVisualizer(tiny_poly, (0.33, 0.67), enable_alert_overlay=True)
    tiny_lead = TrackedVehicle(
        1, VehicleClass.CAR, 0.9, BoundingBox(75.0, 55.0, 105.0, 90.0), True, True, distance_m=8.0
    )
    tiny_res = FrameAnalysisResult(
        0, 0.1, 180, 100, (tiny_lead,), tiny_lead, ZoneDensity(0, 1, 0), 5.0, 30.0,
        lead_kinematics=LeadKinematics(1, 8.0, 8.0, 5.0, 1.6, AlertLevel.DANGER),
    )
    tiny_out = tiny_vis.annotate(np.zeros((100, 180, 3), dtype=np.uint8), tiny_res)
    assert tiny_out.shape == (100, 180, 3)


# ---------------------------------------------------------------------------
# AC-4: WAV Track Rendering & Safe FFmpeg MP4 Muxing with Fallback
# ---------------------------------------------------------------------------


def test_ac4_render_audio_track_wav_timing_clipping_and_truncation(tmp_path: Path) -> None:
    cfg = AudioAlertConfig(sample_rate_hz=16000, volume=1.0)
    wav_out = tmp_path / "track.wav"
    cues = [
        AudioCue(timestamp_sec=0.5, alert_level=AlertLevel.WARNING),
        # Two IDENTICAL overlapping DANGER cues at t=1.5s to prove true saturation clipping (not int16 wrap-around)
        AudioCue(timestamp_sec=1.5, alert_level=AlertLevel.DANGER),
        AudioCue(timestamp_sec=1.5, alert_level=AlertLevel.DANGER),
        # Tail cue extending past duration_sec=2.0s to verify clean truncation
        AudioCue(timestamp_sec=1.95, alert_level=AlertLevel.DANGER),
    ]
    rendered = render_audio_track_wav(cues, duration_sec=2.0, wav_path=wav_out, config=cfg)
    assert rendered == wav_out and wav_out.is_file()

    with wave.open(str(wav_out), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        total_frames = wf.getnframes()
        assert total_frames == 32000
        samples = np.frombuffer(wf.readframes(total_frames), dtype="<i2")

    # Silence before first cue (0.0s .. 0.45s)
    assert int(np.max(np.abs(samples[: int(0.45 * 16000)]))) == 0
    # WARNING cue audible around 0.55s
    assert int(np.max(np.abs(samples[int(0.51 * 16000) : int(0.65 * 16000)]))) > 15000
    # Superposed identical DANGER cues must saturate at +/-32767 AND preserve sign of single-cue waveform
    single_ref = synthesize_beep_pcm(AlertLevel.DANGER, cfg)
    start_15 = int(1.50 * 16000)
    overlap_slice = samples[start_15 : start_15 + int(0.11 * 16000)]
    ref_slice = single_ref[: len(overlap_slice)]
    assert int(np.max(overlap_slice)) == 32767
    assert int(np.min(overlap_slice)) == -32767
    strong_mask = np.abs(ref_slice) > 20000
    assert np.any(strong_mask)
    assert np.array_equal(np.sign(overlap_slice[strong_mask]), np.sign(ref_slice[strong_mask]))

    # Invalid duration / OOM cap / bad wav_path rejected upfront
    with pytest.raises(ValueError):
        render_audio_track_wav(cues, duration_sec=0.0, wav_path=tmp_path / "bad.wav", config=cfg)
    with pytest.raises(ValueError):
        render_audio_track_wav(cues, duration_sec=math.nan, wav_path=tmp_path / "bad2.wav", config=cfg)
    with pytest.raises(ValueError):
        render_audio_track_wav(
            cues, duration_sec=MAX_AUDIO_DURATION_SEC + 1.0, wav_path=tmp_path / "huge.wav", config=cfg
        )
    with pytest.raises(VideoIOError):
        render_audio_track_wav(cues, duration_sec=1.0, wav_path=tmp_path / "sub" / ".." / "x.wav", config=cfg)
    with pytest.raises(VideoIOError):
        render_audio_track_wav(cues, duration_sec=1.0, wav_path=tmp_path / "bad.txt", config=cfg)


def test_ac4_discover_ffmpeg_and_mux_audio_into_mp4_success_and_fallbacks(tmp_path: Path) -> None:
    # 1) discover_ffmpeg_binary priority: PATH -> imageio_ffmpeg -> None
    with patch("src.core.audio.shutil.which", return_value="/usr/bin/ffmpeg"):
        assert discover_ffmpeg_binary() == "/usr/bin/ffmpeg"

    fake_imageio = types.ModuleType("imageio_ffmpeg")
    fake_imageio.get_ffmpeg_exe = lambda: "/opt/bundled/ffmpeg"  # type: ignore[attr-defined]
    with patch("src.core.audio.shutil.which", return_value=None):
        with patch.dict(sys.modules, {"imageio_ffmpeg": fake_imageio}):
            assert discover_ffmpeg_binary() == "/opt/bundled/ffmpeg"

    with patch("src.core.audio.shutil.which", return_value=None):
        with patch.dict(sys.modules, {"imageio_ffmpeg": None}):
            assert discover_ffmpeg_binary() is None

    # 2) Input validation on mux_audio_into_mp4 (including real existing .avi & path traversal)
    mp4_path = _create_synthetic_video(tmp_path / "clip.mp4", num_frames=4)
    orig_bytes = mp4_path.read_bytes()
    cues = [AudioCue(0.1, AlertLevel.DANGER)]

    real_avi = tmp_path / "bad.avi"
    real_avi.write_bytes(b"NON_EMPTY_AVI_PLACEHOLDER")
    symlink_mp4 = tmp_path / "link.mp4"
    symlink_mp4.symlink_to(mp4_path)
    (tmp_path / "sub").mkdir()
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4(tmp_path / "missing.mp4", cues, duration_sec=1.0)
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4(tmp_path, cues, duration_sec=1.0)
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4(symlink_mp4, cues, duration_sec=1.0)
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4(real_avi, cues, duration_sec=1.0)
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4(tmp_path / "sub" / ".." / "clip.mp4", cues, duration_sec=1.0)
    with pytest.raises(VideoIOError):
        mux_audio_into_mp4("bad\x00.mp4", cues, duration_sec=1.0)
    with pytest.raises(ValueError):
        mux_audio_into_mp4(mp4_path, cues, duration_sec=1.0, timeout_sec=MAX_MUX_TIMEOUT_SEC + 1.0)

    # Graceful fallbacks for malformed ffmpeg_path (null byte) and excessive duration (OOM DoS guard)
    res_bad_ff = mux_audio_into_mp4(mp4_path, cues, duration_sec=1.0, ffmpeg_path="ffmpeg\x00bad")
    assert res_bad_ff.muxed is False and res_bad_ff.fallback_reason is not None
    res_huge_dur = mux_audio_into_mp4(
        mp4_path, cues, duration_sec=MAX_AUDIO_DURATION_SEC + 60.0, ffmpeg_path="/usr/bin/ffmpeg"
    )
    assert res_huge_dur.muxed is False and res_huge_dur.fallback_reason is not None
    assert mp4_path.read_bytes() == orig_bytes

    # 3) Zero cues skips subprocess completely
    with patch("src.core.audio.subprocess.run") as mock_run:
        res_empty = mux_audio_into_mp4(mp4_path, [], duration_sec=1.0, ffmpeg_path="/usr/bin/ffmpeg")
        assert isinstance(res_empty, AudioMuxResult)
        assert res_empty.muxed is False
        assert res_empty.cues_count == 0
        mock_run.assert_not_called()
    assert mp4_path.read_bytes() == orig_bytes

    # 4) Missing ffmpeg falls back gracefully and preserves original MP4
    with patch("src.core.audio.discover_ffmpeg_binary", return_value=None):
        res_missing = mux_audio_into_mp4(mp4_path, cues, duration_sec=1.0)
        assert res_missing.muxed is False
        assert res_missing.cues_count == 1
        assert res_missing.ffmpeg_path is None
        assert res_missing.fallback_reason is not None and "ffmpeg" in res_missing.fallback_reason.lower()
    assert mp4_path.read_bytes() == orig_bytes

    # 5) Mocked ffmpeg non-zero exit preserves original MP4 and cleans up temp files
    before_entries = set(tmp_path.iterdir())
    with patch(
        "src.core.audio.subprocess.run",
        return_value=subprocess.CompletedProcess(args=["ffmpeg"], returncode=1, stdout="", stderr="codec err"),
    ):
        res_fail = mux_audio_into_mp4(mp4_path, cues, duration_sec=1.0, ffmpeg_path="/usr/bin/ffmpeg")
        assert res_fail.muxed is False
        assert res_fail.fallback_reason is not None
    assert mp4_path.read_bytes() == orig_bytes
    assert set(tmp_path.iterdir()) == before_entries

    # 6) Mocked ffmpeg timeout preserves original MP4 and cleans up temp files
    with patch(
        "src.core.audio.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd=["ffmpeg"], timeout=5.0),
    ):
        res_timeout = mux_audio_into_mp4(
            mp4_path, cues, duration_sec=1.0, ffmpeg_path="/usr/bin/ffmpeg", timeout_sec=5.0
        )
        assert res_timeout.muxed is False
        assert res_timeout.fallback_reason is not None and "timed out" in res_timeout.fallback_reason.lower()
    assert mp4_path.read_bytes() == orig_bytes
    assert set(tmp_path.iterdir()) == before_entries

    # 7) Mocked ffmpeg success verifies safe argv (shell=False, -c:v copy, -c:a aac) and atomic replace
    captured_cmd: list[str] = []
    captured_kwargs: dict[str, object] = {}

    def _fake_ffmpeg_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured_cmd.extend(cmd)
        captured_kwargs.update(kwargs)
        out_file = Path(cmd[-1])
        # Verify synthesized WAV input exists while ffmpeg is running
        wav_in = Path(cmd[cmd.index("-i", cmd.index("-i") + 1) + 1])
        assert wav_in.is_file() and wav_in.stat().st_size > 44
        out_file.write_bytes(b"MUXED_MP4_PAYLOAD_WITH_AAC_AUDIO")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    with patch("src.core.audio.subprocess.run", side_effect=_fake_ffmpeg_run):
        res_ok = mux_audio_into_mp4(mp4_path, cues, duration_sec=1.0, ffmpeg_path="/usr/bin/ffmpeg")
    assert res_ok.muxed is True
    assert res_ok.cues_count == 1
    assert res_ok.fallback_reason is None
    assert captured_kwargs.get("shell") is False
    assert captured_kwargs.get("stdin") == subprocess.DEVNULL
    assert captured_kwargs.get("stdout") == subprocess.DEVNULL
    assert "-nostdin" in captured_cmd
    assert "-xerror" in captured_cmd
    assert "-protocol_whitelist" in captured_cmd and "file" in captured_cmd
    assert "-c:v" in captured_cmd and "copy" in captured_cmd
    assert "-c:a" in captured_cmd and "aac" in captured_cmd
    assert "-shortest" in captured_cmd
    assert "+faststart" in captured_cmd
    assert Path(captured_cmd[-1]).name == "muxed_output.mp4"
    assert mp4_path.read_bytes() == b"MUXED_MP4_PAYLOAD_WITH_AAC_AUDIO"
    assert set(tmp_path.iterdir()) == before_entries


# ---------------------------------------------------------------------------
# AC-5: CLI Flags & HighwayPipeline Integration
# ---------------------------------------------------------------------------


def test_ac5_cli_toggles_and_pipeline_mp4_audio_muxing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parser = build_arg_parser()
    defaults = parser.parse_args(["--input", "in.mp4"])
    assert defaults.alert_overlay is True
    assert defaults.audio_alerts is True

    toggled_off = parser.parse_args(
        ["--input", "in.mp4", "--no-alert-overlay", "--no-audio-alerts"]
    )
    assert toggled_off.alert_overlay is False
    assert toggled_off.audio_alerts is False

    toggled_on = parser.parse_args(
        ["--input", "in.mp4", "--alert-overlay", "--audio-alerts"]
    )
    assert toggled_on.alert_overlay is True
    assert toggled_on.audio_alerts is True

    video_in = _create_synthetic_video(tmp_path / "hw_in.mp4", num_frames=8, width=320, height=180, fps=10.0)
    video_out_audio = tmp_path / "hw_out_audio.mp4"
    video_out_silent = tmp_path / "hw_out_silent.mp4"

    # Scripted lead car at close range (~5-6m) across all 8 frames to trigger DANGER after debounce=2
    close_frames = [[_make_lead_detection(1, bbox_height=72.0)] for _ in range(8)]
    cfg_on = PipelineConfig(
        device="cpu",
        target_width=320,
        target_height=180,
        camera=CameraConfig(focal_length_px=260.0),
        alert_thresholds=AlertThresholds(debounce_frames=2, cooldown_sec=4.0),
        enable_alert_overlay=True,
        enable_audio_alerts=True,
    )
    pipe_on = HighwayPipeline(config=cfg_on, detector=_ScriptedDetector(close_frames, device="cpu"))

    with patch(
        "src.core.pipeline.mux_audio_into_mp4",
        return_value=AudioMuxResult(
            muxed=True,
            output_path=str(video_out_audio),
            cues_count=1,
            ffmpeg_path="/usr/bin/ffmpeg",
        ),
    ) as mock_mux:
        summary_on = pipe_on.process_video(video_in, output_path=video_out_audio, display=False)
        assert mock_mux.call_count == 1
        called_cues = mock_mux.call_args.args[1]
        assert len(called_cues) >= 1
        assert any(c.alert_level == AlertLevel.DANGER for c in called_cues)
    assert summary_on.audio_cues_count >= 1
    assert summary_on.audio_muxed is True
    assert summary_on.audio_mux_note is None

    # With enable_audio_alerts=False, muxer is NEVER called
    cfg_off = PipelineConfig(
        device="cpu",
        target_width=320,
        target_height=180,
        camera=CameraConfig(focal_length_px=260.0),
        alert_thresholds=AlertThresholds(debounce_frames=2, cooldown_sec=4.0),
        enable_alert_overlay=False,
        enable_audio_alerts=False,
    )
    pipe_off = HighwayPipeline(config=cfg_off, detector=_ScriptedDetector(close_frames, device="cpu"))
    with patch("src.core.pipeline.mux_audio_into_mp4") as mock_mux_off:
        summary_off = pipe_off.process_video(video_in, output_path=video_out_silent, display=False)
        mock_mux_off.assert_not_called()
    assert summary_off.audio_cues_count == 0
    assert summary_off.audio_muxed is False

    # Relative path with '..' (legitimate CLI usage) resolves safely instead of crashing post-inference
    rel_sub = tmp_path / "rel_sub"
    rel_sub.mkdir()
    rel_out_mp4 = rel_sub / ".." / "rel_annotated.mp4"
    pipe_rel = HighwayPipeline(config=cfg_on, detector=_ScriptedDetector(close_frames, device="cpu"))
    with patch(
        "src.core.pipeline.mux_audio_into_mp4",
        return_value=AudioMuxResult(
            muxed=True,
            output_path=str(rel_out_mp4.resolve()),
            cues_count=1,
            ffmpeg_path="/usr/bin/ffmpeg",
        ),
    ) as mock_rel_mux:
        summary_rel = pipe_rel.process_video(video_in, output_path=rel_out_mp4, display=False)
        assert mock_rel_mux.call_count == 1
        assert ".." not in Path(mock_rel_mux.call_args.args[0]).parts
    assert summary_rel.audio_muxed is True

    # Non-.mp4 output path degrades gracefully without crashing post-inference
    out_avi = tmp_path / "silent_out.avi"
    pipe_avi = HighwayPipeline(config=cfg_on, detector=_ScriptedDetector(close_frames, device="cpu"))
    with patch("src.core.pipeline.mux_audio_into_mp4") as mock_avi_mux:
        summary_avi = pipe_avi.process_video(video_in, output_path=out_avi, display=False)
        mock_avi_mux.assert_not_called()
    assert summary_avi.audio_muxed is False
    assert summary_avi.audio_mux_note is not None and ".mp4" in summary_avi.audio_mux_note

    # Symlink --output is rejected upfront before VideoWriter touches the symlink target
    victim_file = tmp_path / "victim.dat"
    victim_file.write_bytes(b"DO_NOT_OVERWRITE")
    symlink_out = tmp_path / "evil_out.mp4"
    symlink_out.symlink_to(victim_file)
    with pytest.raises(VideoIOError):
        pipe_on.process_video(video_in, output_path=symlink_out, display=False)
    assert victim_file.read_bytes() == b"DO_NOT_OVERWRITE"
    assert cli_main(["--input", str(video_in), "--output", str(symlink_out), "--device", "cpu", "--no-display"]) == 1
    assert victim_file.read_bytes() == b"DO_NOT_OVERWRITE"

    # CLI propagates --no-alert-overlay and --no-audio-alerts into PipelineConfig and prints audio fields + note
    captured_cfg: list[PipelineConfig] = []

    class _FakePipe:
        def __init__(self, config: PipelineConfig) -> None:
            captured_cfg.append(config)

        def process_video(self, **kwargs: object) -> VideoRunSummary:
            return VideoRunSummary(
                input_path=str(video_in),
                output_path=str(video_out_audio),
                device_used="cpu",
                total_frames=8,
                avg_fps=25.0,
                avg_inference_ms=10.0,
                unique_track_ids=1,
                frames_with_lead_vehicle=8,
                warning_frames=1,
                danger_frames=5,
                alert_events_count=1,
                audio_cues_count=2,
                audio_muxed=False,
                audio_mux_note="ffmpeg binary not found; kept silent annotated MP4",
            )

    with patch("src.core.cli.HighwayPipeline", side_effect=_FakePipe):
        rc = cli_main(
            [
                "--input",
                str(video_in),
                "--output",
                str(video_out_audio),
                "--device",
                "cpu",
                "--no-alert-overlay",
                "--no-audio-alerts",
                "--no-display",
            ]
        )
    assert rc == 0
    assert len(captured_cfg) == 1
    assert captured_cfg[0].enable_alert_overlay is False
    assert captured_cfg[0].enable_audio_alerts is False
    stdout = capsys.readouterr().out
    assert "audio_cues=2" in stdout
    assert "audio_muxed=False" in stdout
    assert "Audio mux note:" in stdout


# ---------------------------------------------------------------------------
# AC-6: Dashboard UI Toggles, Live Audio Anti-Spam, Banner, Toast & MP4 Mux
# ---------------------------------------------------------------------------


def test_ac6_controller_and_dashboard_toggles_live_audio_banner_and_mux(tmp_path: Path) -> None:
    video_in = _create_synthetic_video(tmp_path / "dash_in.mp4", num_frames=8, width=320, height=180, fps=10.0)
    close_frames = [[_make_lead_detection(1, bbox_height=72.0)] for _ in range(8)]

    # 1) Controller run_video + iter_video MP4 audio muxing & error cleanup
    cfg = PipelineConfig(
        device="cpu",
        target_width=320,
        target_height=180,
        camera=CameraConfig(focal_length_px=260.0),
        alert_thresholds=AlertThresholds(debounce_frames=2, cooldown_sec=4.0),
        enable_alert_overlay=True,
        enable_audio_alerts=True,
    )
    with AlertEventStore(tmp_path / "ctrl.db", tmp_path / "ctrl_snaps") as store:
        runner = DashboardSessionRunner(
            config=cfg,
            store=store,
            detector=_ScriptedDetector(close_frames, device="cpu"),
        )
        out_mp4 = tmp_path / "videos" / "ctrl_mux.mp4"
        with patch(
            "src.app.controller.mux_audio_into_mp4",
            return_value=AudioMuxResult(
                muxed=False,
                output_path=str(out_mp4),
                cues_count=1,
                ffmpeg_path=None,
                fallback_reason="ffmpeg binary not found",
            ),
        ) as mock_ctrl_mux:
            res = runner.run_video(video_in, session_id="s_mux_fallback", output_video_path=out_mp4)
            assert mock_ctrl_mux.call_count == 1
        assert isinstance(res, SessionRunResult)
        assert res.audio_cues_count >= 1
        assert res.audio_muxed is False
        assert res.audio_mux_note is not None and "ffmpeg" in res.audio_mux_note.lower()
        assert out_mp4.is_file() and out_mp4.stat().st_size > 0

        # Early-closed iter_video with partial frames (> 0) and cues finalizes readable MP4 & invokes muxer
        partial_mp4 = tmp_path / "videos" / "ctrl_partial.mp4"
        with patch(
            "src.app.controller.mux_audio_into_mp4",
            return_value=AudioMuxResult(
                muxed=True,
                output_path=str(partial_mp4),
                cues_count=2,
                ffmpeg_path="/usr/bin/ffmpeg",
            ),
        ) as mock_partial_mux:
            seen_partial = 0
            with contextlib.closing(
                runner.iter_video(video_in, session_id="s_partial", output_video_path=partial_mp4)
            ) as stream:
                for _item in stream:
                    seen_partial += 1
                    if seen_partial == 4:
                        break
            assert seen_partial == 4
            assert mock_partial_mux.call_count == 1
            assert mock_partial_mux.call_args.kwargs["duration_sec"] == pytest.approx(0.4, abs=0.05)
        assert runner.last_audio_mux_result is not None and runner.last_audio_mux_result.muxed is True
        with VideoReader(partial_mp4) as vr:
            assert len(list(vr.frames())) == 4

        # Mid-stream failure cleans up partial MP4 and does NOT invoke muxer
        class _BoomDetector(_ScriptedDetector):
            def detect_and_track(self, frame_bgr: np.ndarray) -> list[TrackedVehicle]:
                if self._idx >= 2:
                    raise RuntimeError("boom")
                return super().detect_and_track(frame_bgr)

        boom_runner = DashboardSessionRunner(
            config=cfg,
            store=store,
            detector=_BoomDetector(close_frames, device="cpu"),
        )
        boom_mp4 = tmp_path / "videos" / "boom.mp4"
        with patch("src.app.controller.mux_audio_into_mp4") as mock_boom_mux:
            with pytest.raises(RuntimeError, match="boom"):
                boom_runner.run_video(video_in, session_id="s_boom", output_video_path=boom_mp4)
            mock_boom_mux.assert_not_called()
        assert not boom_mp4.exists()

    # 2) Dashboard sidebar exposes alert overlay & audio checkboxes (default True)
    fake_st_sb = _FakeStreamlitV7()
    dash_sb = _load_dashboard_with_fake_st(fake_st_sb)
    settings_default, _, _ = dash_sb._render_sidebar()
    assert fake_st_sb.checkboxes.get("Enable Alert Border & Banner") is True
    assert fake_st_sb.checkboxes.get("Enable Audio Alerts (Beep)") is True
    assert settings_default.enable_alert_overlay is True
    assert settings_default.enable_audio_alerts is True

    fake_st_sb_off = _FakeStreamlitV7()
    fake_st_sb_off.sidebar_overrides["Enable Alert Border & Banner"] = False
    fake_st_sb_off.sidebar_overrides["Enable Audio Alerts (Beep)"] = False
    dash_sb_off = _load_dashboard_with_fake_st(fake_st_sb_off)
    settings_off, _, _ = dash_sb_off._render_sidebar()
    assert settings_off.enable_alert_overlay is False
    assert settings_off.enable_audio_alerts is False

    # 3) Live tab with overlay ON + audio ON: anti-spam audio playback, banner, toast, export fallback info
    raw_bytes = video_in.read_bytes()
    videos_dir = tmp_path / "ui_videos"

    fake_st_on = _FakeStreamlitV7()
    fake_st_on.button_clicked = True
    dash_on = _load_dashboard_with_fake_st(fake_st_on)

    class _PatchedRunnerOn(DashboardSessionRunner):
        def __init__(
            self,
            config: PipelineConfig,
            store: AlertEventStore,
            detector: object = None,
            depth_estimator: object = None,
        ) -> None:
            patched_cfg = PipelineConfig(
                model_path=config.model_path,
                device="cpu",
                target_width=320,
                target_height=180,
                camera=CameraConfig(focal_length_px=260.0),
                alert_thresholds=AlertThresholds(debounce_frames=2, cooldown_sec=4.0),
                enable_alert_overlay=config.enable_alert_overlay,
                enable_audio_alerts=config.enable_audio_alerts,
            )
            super().__init__(
                config=patched_cfg,
                store=store,
                detector=_ScriptedDetector(close_frames, device="cpu"),
            )

    with AlertEventStore(tmp_path / "ui_on.db", tmp_path / "ui_on_snaps") as store_on:
        with patch.object(dash_on, "DashboardSessionRunner", _PatchedRunnerOn):
            with patch(
                "src.app.controller.mux_audio_into_mp4",
                return_value=AudioMuxResult(
                    muxed=False,
                    output_path=str(videos_dir / "x.mp4"),
                    cues_count=1,
                    ffmpeg_path=None,
                    fallback_reason="ffmpeg not found; kept silent MP4",
                ),
            ):
                dash_on._render_live_tab(
                    DashboardSettings(
                        device="cpu",
                        enable_alert_overlay=True,
                        enable_audio_alerts=True,
                        export_annotated_video=True,
                    ),
                    None,
                    _FakeUploadedFile("live_danger.mp4", raw_bytes),
                    store_on,
                    videos_dir=videos_dir,
                )

    assert len(fake_st_on.errors) == 0
    # 8 frames at 10 FPS (0.8s): SAFE -> WARNING (1 beep) -> DANGER (triple beep), then suppressed!
    assert len(fake_st_on.audios) == 2
    warn_bytes, warn_fmt, warn_autoplay = fake_st_on.audios[0]
    danger_bytes, danger_fmt, danger_autoplay = fake_st_on.audios[1]
    assert warn_bytes == synthesize_beep_wav_bytes(AlertLevel.WARNING)
    assert danger_bytes == synthesize_beep_wav_bytes(AlertLevel.DANGER)
    assert warn_fmt == "audio/wav" and danger_fmt == "audio/wav"
    assert warn_autoplay is True and danger_autoplay is True
    # Risk banner rendered and toast emitted for persisted event
    assert len(fake_st_on.markdowns) >= 1
    assert any("DANGER" in body for body, _ in fake_st_on.markdowns)
    assert len(fake_st_on.toasts) >= 1
    assert any("ffmpeg" in msg.lower() for msg in fake_st_on.infos)

    # 4) Live tab with overlay OFF + audio OFF: ZERO st.audio calls and ZERO risk banners
    fake_st_off = _FakeStreamlitV7()
    fake_st_off.button_clicked = True
    dash_off = _load_dashboard_with_fake_st(fake_st_off)
    with AlertEventStore(tmp_path / "ui_off.db", tmp_path / "ui_off_snaps") as store_off:
        with patch.object(dash_off, "DashboardSessionRunner", _PatchedRunnerOn):
            dash_off._render_live_tab(
                DashboardSettings(
                    device="cpu",
                    enable_alert_overlay=False,
                    enable_audio_alerts=False,
                    export_annotated_video=False,
                ),
                video_in,
                None,
                store_off,
                videos_dir=videos_dir,
            )

    assert len(fake_st_off.errors) == 0
    assert len(fake_st_off.audios) == 0
    assert len(fake_st_off.markdowns) == 0
    assert fake_st_off.cleared_placeholders >= 2


# ---------------------------------------------------------------------------
# AC-7: Architecture Boundaries, Packaging & Documentation Sync
# ---------------------------------------------------------------------------


def test_ac7_architecture_boundaries_pyproject_and_docs_sync() -> None:
    forbidden_core_imports = {
        "streamlit",
        "sqlite3",
        "playsound",
        "pygame",
        "simpleaudio",
        "pyaudio",
    }
    for py_file in (PROJECT_ROOT / "src" / "core").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in forbidden_core_imports, f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root_mod = node.module.split(".")[0]
                    assert root_mod not in forbidden_core_imports, f"{py_file} imports from {node.module}"
                if node.module == "typing":
                    for alias in node.names:
                        assert alias.name != "Any", f"{py_file} imports typing.Any"

    pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "imageio-ffmpeg" in pyproject_text
    assert "audio = [" in pyproject_text

    readme_text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert "--no-alert-overlay" in readme_text
    assert "--no-audio-alerts" in readme_text

    srs_text = (PROJECT_ROOT / "docs" / "SRS.md").read_text(encoding="utf-8")
    assert "FR-22" in srs_text
    assert "enable_alert_overlay" in srs_text
    assert "enable_audio_alerts" in srs_text
