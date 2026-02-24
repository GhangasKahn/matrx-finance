from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  FIRST-LAYER VISION ANALYZER :: OPTIONAL CV STACK, SAFE FALLBACKS
"""

import base64
import io
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(slots=True, frozen=True)
class FirstLayerVisionConfig:
    pixel_to_mm: float = 0.020
    target_line_width_mm: float = 0.44
    canny_low: int = 60
    canny_high: int = 150
    max_abs_z_adjust_mm: float = 0.050
    flow_adjust_limit_pct: float = 8.0
    target_coverage_ratio: float = 0.32
    target_edge_density: float = 0.11


@dataclass(slots=True, frozen=True)
class FirstLayerVisionResult:
    available: bool
    status: str
    source: str
    confidence: float
    squish_ratio: float
    inferred_line_width_mm: float
    edge_density: float
    coverage_ratio: float
    adhesion_risk: float
    suggested_z_adjust_mm: float
    suggested_flow_percent: float
    recommended_commands: tuple[str, ...]
    notes: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class FirstLayerVisionAnalyzer:
    def __init__(self, config: FirstLayerVisionConfig | None = None) -> None:
        self.config = config or FirstLayerVisionConfig()

    def analyze_path(self, image_path: str | Path) -> FirstLayerVisionResult:
        path = Path(image_path)
        if not path.exists() or not path.is_file():
            raise ValueError(f"image path not found: {path}")
        raw = path.read_bytes()
        if not raw:
            raise ValueError("image file is empty")
        return self.analyze_bytes(raw, source=f"path:{path}")

    def analyze_base64(self, image_base64: str) -> FirstLayerVisionResult:
        try:
            raw = base64.b64decode(image_base64, validate=True)
        except Exception as exc:
            raise ValueError("invalid image_base64 payload") from exc
        if not raw:
            raise ValueError("decoded image payload is empty")
        return self.analyze_bytes(raw, source="base64")

    def analyze_bytes(self, image_bytes: bytes, source: str = "bytes") -> FirstLayerVisionResult:
        cv2, np = self._load_cv_stack()
        if cv2 is not None and np is not None:
            decoded = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
            if decoded is None:
                raise ValueError("unable to decode image payload")
            return self._analyze_bgr(decoded, cv2=cv2, np=np, source=source)

        pil_image, np = self._load_pillow_stack()
        if pil_image is not None and np is not None:
            return self._analyze_pillow(image_bytes, pil_image=pil_image, np=np, source=source)

        return FirstLayerVisionResult(
            available=False,
            status="unsupported",
            source=source,
            confidence=0.0,
            squish_ratio=1.0,
            inferred_line_width_mm=0.0,
            edge_density=0.0,
            coverage_ratio=0.0,
            adhesion_risk=1.0,
            suggested_z_adjust_mm=0.0,
            suggested_flow_percent=100.0,
            recommended_commands=(),
            notes=(
                "Vision runtime unavailable. Install opencv-python or pillow with numpy on the API host.",
            ),
        )

    def _analyze_bgr(
        self,
        image_bgr: Any,
        *,
        cv2: Any,
        np: Any,
        source: str,
    ) -> FirstLayerVisionResult:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blur, int(self.config.canny_low), int(self.config.canny_high))

        _threshold, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        fg_count = int(np.count_nonzero(mask))
        px_count = int(mask.size)
        coverage_ratio = fg_count / max(px_count, 1)
        edge_density = float(np.count_nonzero(edges)) / max(int(edges.size), 1)

        if fg_count >= 32:
            dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
            width_px = float(2.0 * np.mean(dist[mask > 0]))
        else:
            width_px = 0.0

        return self._build_result_from_features(
            width_px=width_px,
            coverage_ratio=coverage_ratio,
            edge_density=edge_density,
            source=source,
        )

    def _analyze_pillow(
        self,
        image_bytes: bytes,
        *,
        pil_image: Any,
        np: Any,
        source: str,
    ) -> FirstLayerVisionResult:
        try:
            image = pil_image.open(io.BytesIO(image_bytes))
        except Exception as exc:
            raise ValueError("unable to decode image payload") from exc

        gray = np.asarray(image.convert("L"), dtype=np.float32)
        if gray.ndim != 2 or gray.size <= 0:
            raise ValueError("decoded image payload is invalid")

        grad = np.zeros_like(gray, dtype=np.float32)
        grad[:, 1:] += np.abs(gray[:, 1:] - gray[:, :-1])
        grad[1:, :] += np.abs(gray[1:, :] - gray[:-1, :])
        edge_cut = float(np.percentile(grad, 88.0))
        edges = grad >= edge_cut
        edge_density = float(np.count_nonzero(edges)) / max(int(edges.size), 1)

        mask_cut = float(np.percentile(gray, 62.0))
        mask = gray >= mask_cut
        coverage_ratio = float(np.count_nonzero(mask)) / max(int(mask.size), 1)
        width_px = self._estimate_run_width_px(mask=mask, np=np)
        return self._build_result_from_features(
            width_px=width_px,
            coverage_ratio=coverage_ratio,
            edge_density=edge_density,
            source=source,
        )

    def _build_result_from_features(
        self,
        *,
        width_px: float,
        coverage_ratio: float,
        edge_density: float,
        source: str,
    ) -> FirstLayerVisionResult:
        cfg = self.config
        inferred_line_width_mm = width_px * cfg.pixel_to_mm
        squish_ratio = inferred_line_width_mm / max(cfg.target_line_width_mm, 1e-9)
        ratio_error = squish_ratio - 1.0
        coverage_error = coverage_ratio - cfg.target_coverage_ratio
        edge_error = edge_density - cfg.target_edge_density

        adhesion_risk = _clamp(
            0.50 * abs(ratio_error) / 0.22
            + 0.30 * abs(coverage_error) / 0.25
            + 0.20 * abs(edge_error) / 0.10,
            0.0,
            1.0,
        )
        confidence = _clamp(
            1.0
            - 0.45 * abs(ratio_error)
            - 0.35 * abs(coverage_error)
            - 0.20 * abs(edge_error),
            0.05,
            0.99,
        )

        z_adjust = _clamp(
            ratio_error * 0.040 + coverage_error * 0.010,
            -cfg.max_abs_z_adjust_mm,
            cfg.max_abs_z_adjust_mm,
        )
        flow_delta_pct = _clamp(
            -(ratio_error * 6.0) - (coverage_error * 4.0),
            -cfg.flow_adjust_limit_pct,
            cfg.flow_adjust_limit_pct,
        )
        flow_percent = _clamp(100.0 + flow_delta_pct, 50.0, 200.0)

        if adhesion_risk <= 0.25:
            status = "stable"
        elif adhesion_risk <= 0.55:
            status = "watch"
        else:
            status = "critical"

        notes: list[str] = [
            f"squish_ratio={squish_ratio:.4f}",
            f"coverage_ratio={coverage_ratio:.4f}",
            f"edge_density={edge_density:.4f}",
        ]
        commands: list[str] = []
        if abs(z_adjust) >= 0.001:
            commands.append(f"SET_GCODE_OFFSET Z_ADJUST={z_adjust:+.4f} MOVE=0")
            notes.append("Applied Z correction from vision-derived squish ratio.")
        if abs(flow_percent - 100.0) >= 0.2:
            commands.append(f"M221 S{flow_percent:.2f}")
            notes.append("Applied flow correction from texture and coverage residuals.")
        if not commands:
            notes.append("No correction required from current first-layer image.")

        return FirstLayerVisionResult(
            available=True,
            status=status,
            source=source,
            confidence=round(confidence, 6),
            squish_ratio=round(squish_ratio, 6),
            inferred_line_width_mm=round(inferred_line_width_mm, 6),
            edge_density=round(edge_density, 6),
            coverage_ratio=round(coverage_ratio, 6),
            adhesion_risk=round(adhesion_risk, 6),
            suggested_z_adjust_mm=round(z_adjust, 6),
            suggested_flow_percent=round(flow_percent, 6),
            recommended_commands=tuple(commands),
            notes=tuple(notes),
        )

    def _estimate_run_width_px(self, *, mask: Any, np: Any) -> float:
        runs: list[float] = []
        for row in mask:
            padded = np.concatenate(([False], row.astype(bool), [False]))
            diff = np.diff(padded.astype(np.int8))
            starts = np.where(diff == 1)[0]
            ends = np.where(diff == -1)[0]
            lengths = ends - starts
            for length in lengths:
                value = float(length)
                if value >= 2.0:
                    runs.append(value)
        if not runs:
            return 0.0
        return float(np.median(np.asarray(runs, dtype=np.float32)))

    def _load_cv_stack(self) -> tuple[Any | None, Any | None]:
        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore
        except Exception:
            return None, None
        return cv2, np

    def _load_pillow_stack(self) -> tuple[Any | None, Any | None]:
        try:
            from PIL import Image  # type: ignore
            import numpy as np  # type: ignore
        except Exception:
            return None, None
        return Image, np
