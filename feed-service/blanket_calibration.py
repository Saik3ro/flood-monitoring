"""
Coverage-to-marker calibration for the live blue-blanket flood test.

The blanket is laid on the road inside the flood ROI while the physical marker
stays in view (green 0-0.30 m, yellow 0.30-0.50 m, red 0.50-1.00 m). At each
known marker height the operator records how much of the flood ROI the blanket
covers. Those (coverage, level) points are fitted with a monotonic curve, so the
reported depth uses the marker's real 0-1 m scale instead of a guessed formula.

The curve is saved next to the feed's setup as blanket_calibration.json. It is
invalidated automatically when the flood ROI, reference height or frame size
changes, because all of those change what a given coverage means.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from floodmon.bands import MARKER_MAX_M

LOG = logging.getLogger("feed-service")

CALIBRATION_JSON = "blanket_calibration.json"
MIN_POINTS = 2                  # two marker heights + the (0, 0) anchor make a usable curve
COVERAGE_TOLERANCE = 0.01      # re-recording within 1 % coverage replaces the older point
ROUND = 4


def _isotonic(pairs: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Pool-adjacent-violators: make level rise monotonically with coverage.

    A noisy capture can put a higher blanket at a slightly lower level than a
    previous one. Pooling those neighbours keeps the curve usable instead of
    letting the reading go backwards as the blanket advances.
    """
    blocks = [[float(x), float(y), 1] for x, y in pairs]
    merged = True
    while merged and len(blocks) > 1:
        merged = False
        for i in range(len(blocks) - 1):
            if blocks[i][1] > blocks[i + 1][1]:
                a, b = blocks[i], blocks[i + 1]
                n = a[2] + b[2]
                blocks[i:i + 2] = [[(a[0] * a[2] + b[0] * b[2]) / n,
                                    (a[1] * a[2] + b[1] * b[2]) / n, n]]
                merged = True
                break
    return [(b[0], b[1]) for b in blocks]


def _curve(points: list[dict]) -> tuple[list[float], list[float]]:
    """Turn stored points into strictly increasing coverage values and levels."""
    grouped: dict[float, list[float]] = {}
    for point in points:
        try:
            coverage = round(float(point["coverage"]), ROUND)
            level = float(point["level_m"])
        except (KeyError, TypeError, ValueError):
            continue
        if np.isfinite(coverage) and np.isfinite(level):
            grouped.setdefault(coverage, []).append(level)
    if not grouped:
        return [], []
    fitted = _isotonic([(c, float(np.mean(levels))) for c, levels in sorted(grouped.items())])
    xs = [x for x, _ in fitted]
    ys = [y for _, y in fitted]
    if xs[0] > 0.0:
        xs.insert(0, 0.0)
        ys.insert(0, 0.0)                # no blanket on the road means 0 m
    else:
        ys[0] = 0.0
    return xs, ys


@dataclass
class BlanketCalibration:
    points: list = field(default_factory=list)
    enabled: bool = False
    ref_height_m: float = MARKER_MAX_M
    frame_size: list | None = None
    flood_roi: list | None = None
    learned_at: str | None = None

    @property
    def ready(self) -> bool:
        return len(self.points) >= MIN_POINTS

    @property
    def min_coverage(self) -> float:
        """Smallest recorded blanket share: below half of it there is no usable blanket."""
        return min((float(p["coverage"]) for p in self.points), default=0.0)

    def level_for(self, coverage: float) -> float | None:
        """Depth on the marker scale; clamped to the calibrated range."""
        xs, ys = _curve(self.points)
        if not xs:
            return None
        c = float(np.clip(coverage, 0.0, 1.0))
        return float(np.interp(c, xs, ys))    # np.interp holds the end values outside the points

    def add(self, coverage: float, level_m: float) -> dict:
        c = round(float(np.clip(coverage, 0.0, 1.0)), ROUND)
        y = round(float(level_m), 4)
        self.points = [p for p in self.points
                       if abs(float(p["coverage"]) - c) > COVERAGE_TOLERANCE]
        self.points.append({"coverage": c, "level_m": y})
        self.points.sort(key=lambda p: p["coverage"])
        self.learned_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return self.points[-1]

    def clear(self):
        self.points = []
        self.learned_at = None

    def matches(self, cal, frame_size) -> bool:
        if self.frame_size is None or list(self.frame_size) != list(frame_size):
            return False
        try:
            if abs(float(cal.ref_height_m) - float(self.ref_height_m)) > 1e-6:
                return False
            a, b = np.asarray(cal.flood_roi, float), np.asarray(self.flood_roi, float)
            return a.shape == b.shape and float(np.abs(a - b).max()) <= 1.0
        except (TypeError, ValueError):
            return False

    def summary(self) -> dict:
        return {
            "enabled": self.enabled,
            "ready": self.ready,
            "points": [dict(p) for p in self.points],
            "ref_height_m": self.ref_height_m,
            "frame_size": self.frame_size,
            "flood_roi": self.flood_roi,
            "learned_at": self.learned_at,
        }

    # ---- files ------------------------------------------------------------
    def save(self, setup_dir: str):
        path = os.path.join(setup_dir, CALIBRATION_JSON)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.summary(), f, indent=2)

    @classmethod
    def load(cls, setup_dir: str) -> "BlanketCalibration | None":
        path = os.path.join(setup_dir, CALIBRATION_JSON)
        if not os.path.isfile(path):
            return None
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            return cls(points=data.get("points") or [], enabled=bool(data.get("enabled")),
                       ref_height_m=float(data.get("ref_height_m") or MARKER_MAX_M),
                       frame_size=data.get("frame_size"), flood_roi=data.get("flood_roi"),
                       learned_at=data.get("learned_at"))
        except (OSError, ValueError, TypeError) as e:
            LOG.warning("Blanket calibration %s is unreadable (%s) - ignored", path, e)
            return None
