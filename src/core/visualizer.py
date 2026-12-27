"""Frame annotation utilities using Roboflow supervision and OpenCV."""

from __future__ import annotations

import math
from typing import Sequence

import cv2
import numpy as np
import supervision as sv

from src.core.config import ConfigValidationError, validate_region_split_ratios
from src.core.models import (
    COCO_VEHICLE_CLASSES,
    AlertLevel,
    FrameAnalysisResult,
    TrackedVehicle,
    VehicleClass,
)
from src.core.video_io import VideoIOError, validate_bgr_frame

_COLOR_OUTSIDE_ROI = sv.Color.from_hex("#38BDF8")  # Sky blue
_COLOR_IN_ROI = sv.Color.from_hex("#22C55E")       # Emerald green
_COLOR_LEAD_SAFE = sv.Color.from_hex("#06B6D4")    # Vibrant cyan/teal (non-red for SAFE)
_COLOR_LEAD_WARNING = sv.Color.from_hex("#F59E0B") # Amber/orange for WARNING
_COLOR_LEAD_DANGER = sv.Color.from_hex("#EF4444")  # Bright red for DANGER

_COLOR_ROI_LINE_SAFE = sv.Color.from_hex("#FACC15")     # Subtle yellow
_COLOR_ROI_LINE_WARNING = sv.Color.from_hex("#F59E0B")  # Amber/orange
_COLOR_ROI_LINE_DANGER = sv.Color.from_hex("#EF4444")   # Bright red

_COLOR_ROI_FILL_SAFE_BGR = (0, 200, 255)
_COLOR_ROI_FILL_WARNING_BGR = (11, 158, 245)
_COLOR_ROI_FILL_DANGER_BGR = (68, 68, 239)

_BORDER_WARNING_BGR = (11, 158, 245)
_BORDER_DANGER_HI_BGR = (50, 50, 245)
_BORDER_DANGER_LO_BGR = (28, 28, 150)

_BANNER_WARNING_BG_BGR = (11, 130, 215)
_BANNER_DANGER_BG_BGR = (40, 36, 210)

_VEHICLE_TO_CLASS_ID: dict[VehicleClass, int] = {
    v_cls: cls_id for cls_id, v_cls in COCO_VEHICLE_CLASSES.items()
}


def _vehicles_to_detections(vehicles: Sequence[TrackedVehicle]) -> sv.Detections:
    if not vehicles:
        return sv.Detections.empty()
    xyxy = np.array(
        [[v.bbox.x1, v.bbox.y1, v.bbox.x2, v.bbox.y2] for v in vehicles],
        dtype=np.float32,
    )
    class_ids = np.array([_VEHICLE_TO_CLASS_ID[v.vehicle_class] for v in vehicles], dtype=int)
    tracker_ids = np.array([v.track_id for v in vehicles], dtype=np.int64)
    confidences = np.array([v.confidence for v in vehicles], dtype=np.float32)
    return sv.Detections(
        xyxy=xyxy,
        class_id=class_ids,
        tracker_id=tracker_ids,
        confidence=confidences,
    )


class FrameVisualizer:
    """Renders ROI overlay, vehicle boxes, lead highlight, alert border/banner, and FPS HUD."""

    def __init__(
        self,
        roi_polygon: np.ndarray,
        region_split_ratios: Sequence[float],
        *,
        enable_alert_overlay: bool = True,
    ) -> None:
        raw_polygon = np.asarray(roi_polygon)
        if raw_polygon.ndim != 2 or raw_polygon.shape[0] < 3 or raw_polygon.shape[1] != 2:
            raise ConfigValidationError(
                f"roi_polygon must have shape (N>=3, 2), got {raw_polygon.shape}."
            )
        if raw_polygon.dtype == np.bool_ or not np.issubdtype(raw_polygon.dtype, np.integer):
            raise ConfigValidationError(
                f"roi_polygon must contain integer pixel coordinates, got dtype {raw_polygon.dtype}."
            )
        polygon_arr = raw_polygon.astype(np.int32, copy=True)
        if cv2.contourArea(polygon_arr) <= 0.0:
            raise ConfigValidationError("roi_polygon must define a polygon with positive pixel area.")
        if not isinstance(enable_alert_overlay, bool):
            raise ConfigValidationError(
                f"enable_alert_overlay must be a bool, got {enable_alert_overlay!r}."
            )
        self._roi_polygon = polygon_arr
        self._left_split, self._right_split = validate_region_split_ratios(region_split_ratios)
        self._enable_alert_overlay = enable_alert_overlay

        self._outside_box_annotator = sv.BoxAnnotator(
            color=_COLOR_OUTSIDE_ROI,
            thickness=2,
            color_lookup=sv.ColorLookup.INDEX,
        )
        self._in_roi_box_annotator = sv.BoxAnnotator(
            color=_COLOR_IN_ROI,
            thickness=2,
            color_lookup=sv.ColorLookup.INDEX,
        )
        self._lead_box_annotators: dict[AlertLevel, sv.BoxAnnotator] = {
            AlertLevel.SAFE: sv.BoxAnnotator(
                color=_COLOR_LEAD_SAFE,
                thickness=3,
                color_lookup=sv.ColorLookup.INDEX,
            ),
            AlertLevel.WARNING: sv.BoxAnnotator(
                color=_COLOR_LEAD_WARNING,
                thickness=3,
                color_lookup=sv.ColorLookup.INDEX,
            ),
            AlertLevel.DANGER: sv.BoxAnnotator(
                color=_COLOR_LEAD_DANGER,
                thickness=4,
                color_lookup=sv.ColorLookup.INDEX,
            ),
        }

        self._outside_label_annotator = sv.LabelAnnotator(
            color=_COLOR_OUTSIDE_ROI,
            text_color=sv.Color.BLACK,
            text_scale=0.45,
            text_padding=4,
            color_lookup=sv.ColorLookup.INDEX,
        )
        self._in_roi_label_annotator = sv.LabelAnnotator(
            color=_COLOR_IN_ROI,
            text_color=sv.Color.BLACK,
            text_scale=0.45,
            text_padding=4,
            color_lookup=sv.ColorLookup.INDEX,
        )
        self._lead_label_annotators: dict[AlertLevel, sv.LabelAnnotator] = {
            AlertLevel.SAFE: sv.LabelAnnotator(
                color=_COLOR_LEAD_SAFE,
                text_color=sv.Color.BLACK,
                text_scale=0.5,
                text_thickness=2,
                text_padding=5,
                color_lookup=sv.ColorLookup.INDEX,
            ),
            AlertLevel.WARNING: sv.LabelAnnotator(
                color=_COLOR_LEAD_WARNING,
                text_color=sv.Color.BLACK,
                text_scale=0.5,
                text_thickness=2,
                text_padding=5,
                color_lookup=sv.ColorLookup.INDEX,
            ),
            AlertLevel.DANGER: sv.LabelAnnotator(
                color=_COLOR_LEAD_DANGER,
                text_color=sv.Color.WHITE,
                text_scale=0.52,
                text_thickness=2,
                text_padding=5,
                color_lookup=sv.ColorLookup.INDEX,
            ),
        }

    @property
    def enable_alert_overlay(self) -> bool:
        return self._enable_alert_overlay

    def _effective_visual_level(self, result: FrameAnalysisResult) -> AlertLevel:
        if not self._enable_alert_overlay or result.lead_kinematics is None:
            return AlertLevel.SAFE
        return result.lead_kinematics.alert_level

    def _draw_roi_and_guides(self, canvas: np.ndarray, visual_level: AlertLevel) -> None:
        height, width = canvas.shape[:2]
        if visual_level == AlertLevel.DANGER:
            fill_bgr = _COLOR_ROI_FILL_DANGER_BGR
            fill_alpha = 0.24
            line_color = _COLOR_ROI_LINE_DANGER
            line_thickness = 3
        elif visual_level == AlertLevel.WARNING:
            fill_bgr = _COLOR_ROI_FILL_WARNING_BGR
            fill_alpha = 0.20
            line_color = _COLOR_ROI_LINE_WARNING
            line_thickness = 2
        else:
            fill_bgr = _COLOR_ROI_FILL_SAFE_BGR
            fill_alpha = 0.14
            line_color = _COLOR_ROI_LINE_SAFE
            line_thickness = 2

        rx, ry, rw, rh = cv2.boundingRect(self._roi_polygon)
        x1 = max(0, rx)
        y1 = max(0, ry)
        x2 = min(width, rx + rw)
        y2 = min(height, ry + rh)
        if x2 > x1 and y2 > y1:
            roi_crop = canvas[y1:y2, x1:x2]
            overlay = roi_crop.copy()
            shifted_poly = self._roi_polygon - np.array([[x1, y1]], dtype=np.int32)
            cv2.fillPoly(overlay, [shifted_poly], fill_bgr)
            cv2.addWeighted(overlay, fill_alpha, roi_crop, 1.0 - fill_alpha, 0.0, dst=roi_crop)

        sv.draw_polygon(
            scene=canvas,
            polygon=self._roi_polygon,
            color=line_color,
            thickness=line_thickness,
        )

        # Subtle vertical dividers at the bottom edge for Left | Center | Right zones
        y_top = max(0, height - 35)
        for split_ratio in (self._left_split, self._right_split):
            x_px = min(max(int(round(split_ratio * width)), 0), width - 1)
            cv2.line(canvas, (x_px, y_top), (x_px, height - 1), (180, 180, 180), 1)

    def _draw_vehicle_group(
        self,
        canvas: np.ndarray,
        vehicles: Sequence[TrackedVehicle],
        box_annotator: sv.BoxAnnotator,
        label_annotator: sv.LabelAnnotator,
        prefix: str = "",
    ) -> np.ndarray:
        if not vehicles:
            return canvas
        detections = _vehicles_to_detections(vehicles)
        labels = [
            (
                f"{prefix}#{v.track_id} {v.vehicle_class.value} {v.confidence:.2f}"
                + (f" {v.distance_m:.1f}m" if v.distance_m is not None else "")
            ).strip()
            for v in vehicles
        ]
        annotated = box_annotator.annotate(scene=canvas, detections=detections)
        annotated = label_annotator.annotate(
            scene=annotated,
            detections=detections,
            labels=labels,
        )
        return np.asarray(annotated)

    def _draw_hud(self, canvas: np.ndarray, result: FrameAnalysisResult) -> tuple[int, int]:
        """Draw top-left telemetry HUD and return its (right_x, bottom_y) bounds."""
        height, width = canvas.shape[:2]
        if width < 60 or height < 45:
            return (0, 0)

        if result.lead_kinematics is not None:
            kin = result.lead_kinematics
            ttc_str = f"{kin.ttc_sec:.1f}s" if kin.ttc_sec is not None else "INF"
            kin_line = (
                f"Lead #{kin.track_id} {kin.alert_level.value} | d={kin.smoothed_distance_m:.1f}m "
                f"v={kin.relative_velocity_mps:+.1f}m/s TTC={ttc_str}"
            )
            if kin.alert_level == AlertLevel.DANGER:
                status_color = (68, 68, 239)   # Red in BGR
            elif kin.alert_level == AlertLevel.WARNING:
                status_color = (21, 204, 250)  # Amber in BGR
            else:
                status_color = (94, 197, 34)   # Green in BGR
        else:
            lead_text = (
                f"#{result.lead_vehicle.track_id} {result.lead_vehicle.vehicle_class.value}"
                if result.lead_vehicle is not None
                else "None"
            )
            kin_line = f"Lead Target: {lead_text} | Status: SAFE"
            status_color = (94, 197, 34)

        lines = (
            f"FPS: {result.fps:.1f}  |  Infer: {result.inference_ms:.1f} ms",
            f"Traffic: {result.density.total}  (L:{result.density.left}  C:{result.density.center}  R:{result.density.right})",
            kin_line,
        )

        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.56 if width >= 480 else 0.42
        line_gap = 25 if width >= 480 else 18
        pad_x = 12
        pad_y = 12

        text_widths = [
            cv2.getTextSize(line, font, font_scale, 2 if idx == 0 else 1)[0][0]
            for idx, line in enumerate(lines)
        ]
        inset = 18 if (self._enable_alert_overlay and result.lead_kinematics is not None and result.lead_kinematics.alert_level != AlertLevel.SAFE and width >= 320) else 12
        box_x1 = min(inset, max(0, width - 20))
        box_y1 = min(inset, max(0, height - 20))
        box_x2 = min(width, box_x1 + max(text_widths) + pad_x * 2)
        box_y2 = min(height, box_y1 + pad_y * 2 + line_gap * (len(lines) - 1) + 16)

        if box_x2 <= box_x1 or box_y2 <= box_y1:
            return (0, 0)

        hud_crop = canvas[box_y1:box_y2, box_x1:box_x2]
        overlay = np.full_like(hud_crop, (15, 23, 42))
        cv2.addWeighted(overlay, 0.72, hud_crop, 0.28, 0.0, dst=hud_crop)

        for idx, line in enumerate(lines):
            y_pos = box_y1 + pad_y + 14 + idx * line_gap
            if y_pos >= box_y2 - 2:
                break
            color = status_color if idx == 2 else (255, 255, 255)
            cv2.putText(
                canvas,
                line,
                (box_x1 + pad_x, y_pos),
                font,
                font_scale,
                color,
                2 if idx == 0 else 1,
                cv2.LINE_AA,
            )
        return (box_x2, box_y2)

    def _draw_alert_overlay(
        self,
        canvas: np.ndarray,
        result: FrameAnalysisResult,
        visual_level: AlertLevel,
        hud_bounds: tuple[int, int],
    ) -> None:
        """Render frame alert border and compact alert banner using crop-only ops (<1ms)."""
        if visual_level == AlertLevel.SAFE:
            return

        height, width = canvas.shape[:2]
        min_dim = min(height, width)
        if min_dim < 12:
            return

        hud_right_x, hud_bottom_y = hud_bounds
        if visual_level == AlertLevel.DANGER:
            base_thickness = 14
            safe_ts = result.timestamp_sec if math.isfinite(result.timestamp_sec) else 0.0
            pulse_phase = int(math.floor(max(safe_ts, 0.0) * 4.0)) % 2
            border_bgr = _BORDER_DANGER_HI_BGR if pulse_phase == 0 else _BORDER_DANGER_LO_BGR
            banner_bg_bgr = _BANNER_DANGER_BG_BGR
            text_bgr = (255, 255, 255)
        else:
            base_thickness = 8
            border_bgr = _BORDER_WARNING_BGR
            banner_bg_bgr = _BANNER_WARNING_BG_BGR
            text_bgr = (15, 23, 42)

        t = max(2, min(base_thickness, min_dim // 16))
        # Draw 4 fast OpenCV filled strips (~0.13ms at 720p, zero full-frame copy)
        cv2.rectangle(canvas, (0, 0), (width - 1, t - 1), border_bgr, cv2.FILLED)
        cv2.rectangle(canvas, (0, height - t), (width - 1, height - 1), border_bgr, cv2.FILLED)
        cv2.rectangle(canvas, (0, t), (t - 1, height - t - 1), border_bgr, cv2.FILLED)
        cv2.rectangle(canvas, (width - t, t), (width - 1, height - t - 1), border_bgr, cv2.FILLED)

        if width < 240 or height < 120:
            return

        kin = result.lead_kinematics
        dist_str = f"{kin.smoothed_distance_m:.1f}m" if kin is not None else "--"
        ttc_str = f"{kin.ttc_sec:.1f}s" if (kin is not None and kin.ttc_sec is not None) else "INF"

        font = cv2.FONT_HERSHEY_SIMPLEX
        max_left = t + 6
        max_right = width - t - 6
        max_avail_w = max_right - max_left
        if max_avail_w < 60:
            return

        if visual_level == AlertLevel.DANGER:
            candidates = (
                f"DANGER | COLLISION RISK! | d={dist_str} | TTC={ttc_str}",
                f"DANGER! d={dist_str} TTC={ttc_str}",
                f"DANGER! {dist_str}",
            )
        else:
            candidates = (
                f"WARNING | KEEP SAFE DISTANCE | d={dist_str} | TTC={ttc_str}",
                f"WARNING d={dist_str} TTC={ttc_str}",
                f"WARNING {dist_str}",
            )

        base_scale = 0.65 if width >= 800 else (0.50 if width >= 480 else 0.42)
        thickness = 2 if width >= 480 else 1
        pad_x = 14 if width >= 640 else 8
        pad_y = 8 if width >= 640 else 4

        banner_text = candidates[-1]
        font_scale = base_scale
        text_w, text_h, baseline = 0, 0, 0
        banner_w, banner_h = 0, 0

        # Pick the richest banner candidate that fits cleanly within available frame width
        for cand in candidates if width >= 640 else candidates[1:]:
            (tw, th), bl = cv2.getTextSize(cand, font, base_scale, thickness)
            if tw + pad_x * 2 <= max_avail_w:
                banner_text = cand
                font_scale = base_scale
                text_w, text_h, baseline = tw, th, bl
                banner_w = tw + pad_x * 2
                banner_h = th + bl + pad_y * 2
                break
        else:
            # Dynamically shrink font_scale so text never overflows right banner border
            banner_text = candidates[-1]
            (tw, th), bl = cv2.getTextSize(banner_text, font, base_scale, thickness)
            scale_factor = max(0.32, (max_avail_w - pad_x * 2) / max(tw, 1))
            font_scale = min(base_scale, base_scale * scale_factor)
            (text_w, text_h), baseline = cv2.getTextSize(banner_text, font, font_scale, thickness)
            banner_w = min(max_avail_w, text_w + pad_x * 2)
            banner_h = text_h + baseline + pad_y * 2

        ideal_x1 = (width - banner_w) // 2
        if ideal_x1 > hud_right_x + 10 and (ideal_x1 + banner_w) <= max_right:
            bx1 = ideal_x1
            by1 = t + 6
        elif (hud_right_x + 10 + banner_w) <= max_right:
            bx1 = hud_right_x + 10
            by1 = t + 6
        elif (hud_bottom_y + 6 + banner_h) <= (height - t - 4):
            # Place cleanly below top-left HUD when frame is too narrow for side-by-side placement
            bx1 = max(max_left, min(ideal_x1, max_right - banner_w))
            by1 = hud_bottom_y + 6
        else:
            return

        bx2 = min(max_right, bx1 + banner_w)
        by2 = min(height - t - 4, by1 + banner_h)
        if bx2 <= bx1 + 10 or by2 <= by1 + 10:
            return

        cv2.rectangle(canvas, (bx1, by1), (bx2 - 1, by2 - 1), banner_bg_bgr, cv2.FILLED)
        cv2.rectangle(canvas, (bx1, by1), (bx2 - 1, by2 - 1), border_bgr, 2)

        text_x = bx1 + max(2, (bx2 - bx1 - text_w) // 2)
        text_y = by1 + pad_y + text_h
        if text_y < by2 - 2:
            cv2.putText(
                canvas,
                banner_text,
                (text_x, text_y),
                font,
                font_scale,
                text_bgr,
                thickness,
                cv2.LINE_8,
            )

    def annotate(self, frame_bgr: np.ndarray, result: FrameAnalysisResult) -> np.ndarray:
        """Render ROI, tracked vehicles, lead highlight, alert overlay, and telemetry HUD."""
        validated = validate_bgr_frame(frame_bgr)
        height, width = validated.shape[:2]
        if width != result.frame_width or height != result.frame_height:
            raise VideoIOError(
                f"Frame resolution {width}x{height} does not match result resolution "
                f"{result.frame_width}x{result.frame_height}."
            )

        visual_level = self._effective_visual_level(result)
        canvas = validated.copy()
        self._draw_roi_and_guides(canvas, visual_level)

        lead_group = [v for v in result.vehicles if v.is_lead]
        in_roi_non_lead = [v for v in result.vehicles if v.in_roi and not v.is_lead]
        outside_roi = [v for v in result.vehicles if not v.in_roi and not v.is_lead]

        canvas = self._draw_vehicle_group(
            canvas,
            outside_roi,
            self._outside_box_annotator,
            self._outside_label_annotator,
        )
        canvas = self._draw_vehicle_group(
            canvas,
            in_roi_non_lead,
            self._in_roi_box_annotator,
            self._in_roi_label_annotator,
        )
        canvas = self._draw_vehicle_group(
            canvas,
            lead_group,
            self._lead_box_annotators[visual_level],
            self._lead_label_annotators[visual_level],
            prefix="[LEAD] ",
        )

        hud_bounds = self._draw_hud(canvas, result)
        self._draw_alert_overlay(canvas, result, visual_level, hud_bounds)
        return canvas
