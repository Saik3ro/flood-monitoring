"""
Virtual flood marker that measures from the FLOOD ROI, plus the road condition (DRY / WET / FLOODED).

Why this exists
---------------
floodmon's virtual marker reads the water line INSIDE the marker ROI: it compares what is behind
the (removed) marker with a dry reference taken without the physical marker. The demo clips cut
from a dry daytime scene, where the physical reference marker is composited in, to different
footage (a wet road at night or in rain, then the flood). After the cut nothing behind the marker
matches any reference, so that comparison reads the whole marker as water (about 1.0 m on a wet
road) or reads whatever happens to be behind it.

So once the marker is virtual, the level is normally measured from the flood ROI rather than the
water line inside the marker ROI. For the live blue-blanket test the physical marker stays in view:
when blue pixels are visible in the marker ROI, the blanket's top edge is read directly on the
marker's 0-1 m scale. The flood ROI still detects the blanket sheet and supplies the road condition,
and the marker ROI still supplies moving-object obstruction signals to Kalman.

  1. Flood water = pixels of the flood ROI that no longer match the dry reference and form a
     connected sheet. Demo clips require flood-water colour (CIE-Lab, the site's
     water is muddy brown or dark green):
           muddy brown       hue 15-70 deg,  chroma >= 3.5   (pale brown water included)
           olive / dk green  hue 70-170 deg, chroma >= 3.5 by day, >= 7 at night (at night a
                                                              weak yellow cast is lamp light on a
                                                              wet road, not water)
     Live Dahua feeds use changed, light-blue pixels as flood water for the blue-blanket test;
     neutral or other changed floor pixels are not flood water.
     Pixels must still be visible, not glare, black, or a moving vehicle / person, and form connected
     areas of at least 2 % of the ROI.
     Demo clips use the upper quartile of the last 15 s to suppress traffic and glare. Live Dahua
     feeds use a 1 s median so the displayed line follows rising and receding water promptly.
  2. Road condition, with hysteresis and a short confirmation:
       FLOODED  the water sheet covers >= 35 % of the flood ROI (until it drops below 15 %)
       WET      not flooded, but the road no longer matches its dry reference
                (floodmon's wet / dry coverage thresholds, 5 % / 3 %)
       DRY      otherwise
  3. Demo depth = water share x the site's FULL-COVER DEPTH, and 0 m unless FLOODED. The full-cover
     depth (feeds.json `flood_full_depth_m`) is the water depth at which the whole flood ROI is under
     water. A live Dahua blanket test first reads the blanket's edge on the physical marker (its
     homography converts the rectified row to metres). If the marker is not visible, a saved
     coverage-to-marker calibration is used: the blanket is laid at known heights on the marker
     (0.30 / 0.50 / 1.00 m) and the coverage at each height is recorded; a monotonic curve through
     those points converts coverage to depth. Only when neither is available does the live feed
     fall back to mapping coverage to `ref_height_m`, which is just a test visualization.

The Monitor pipeline is unchanged: this wraps the feed's detector instance (Monitor calls
self.det.process / self.det.note_result and never replaces it). A live feed switches to flood-ROI
level measurements when its marker is virtual or an accepted dry-reference capture establishes
the test baseline. The marker ROI continues to supply obstruction signals.
"""

from __future__ import annotations

import collections
import dataclasses
import logging

import cv2
import numpy as np

from blanket_calibration import BlanketCalibration
from floodmon.geometry import RECT_PPM

LOG = logging.getLogger("feed-service")

ROAD_CONDITIONS = ("DRY", "WET", "FLOODED")

# flood-water colour (Lab: L* 0-100, a*/b* signed, hue in degrees)
BROWN_HUE = (15.0, 70.0)
BROWN_MIN_CHROMA = 3.5
GREEN_HUE = (70.0, 170.0)
GREEN_MIN_CHROMA_DAY = 3.5
GREEN_MIN_CHROMA_NIGHT = 7.0    # lamp light gives a wet road a weak yellow cast
BLUE_HUE_HSV = (95, 112)         # OpenCV HSV range tuned to the supplied light-blue blanket sample
BLUE_MIN_SATURATION = 55
BLUE_MIN_VALUE = 150
LIVE_BLANKET_YELLOW_COVERAGE = 0.26
LIVE_BLANKET_YELLOW_LEVEL_M = 0.30
MARKER_EDGE_SMOOTH_S = 0.5          # median window for the blanket edge seen on the physical marker
MARKER_EDGE_MIN_WIDTH = 0.15        # share of the marker width that must be blue on a row
FULL_DEPTH_DEFAULT_M = 0.20     # depth at which the flood ROI is all water (curb / shoulder height)
MAX_CHROMA = 60.0
MAX_L = 80.0
MIN_L = 8.0                     # darker = no information (black bars, night shadows)
GLARE_L = 85.0                  # near a highlight this bright, a colourless pixel is glare
GLARE_MAX_CHROMA = 6.0
MIN_SHEET_FRAC = 0.02           # a water region must cover at least this share of the ROI
MIN_KNOWN_FRAC = 0.25           # judged area needed for a reliable reading
SCENE_CHANGE_OBJECTS = 0.5      # "moving objects" over half the ROI = the whole scene changed
FLOOD_ON = 0.35                 # demo clips: water share that makes the road FLOODED ...
FLOOD_OFF = 0.15                # ... and the share it must drop below to leave FLOODED
CONFIRM_S = 1.0                 # a new road condition must hold this long
SMOOTH_S = 15.0                 # rolling window of the water share: traffic, ripples and glare make
SMOOTH_PCT = 75                 # the per-frame share jump by 0.1 - 0.3 for many seconds, far above the
                                # Kalman filter's 1.5 cm measurement noise. Vehicles and glare only
                                # ever HIDE water, so the upper quartile of the window is used
LIVE_SMOOTH_S = 1.0
LIVE_SMOOTH_PCT = 50
LIVE_CONFIRM_S = 0.5
MIN_TRUST = 0.6                 # like floodmon's step method, a whole-ROI share is self-averaging
SCENE_CUT_DIFF = 20.0           # mean grey-level change (160x90) that means the clip cut to another scene


class VirtualFloodMarker:
    def __init__(self, mon, cal, full_depth_m: float | None = None, live_source: bool = False,
                 blanket: BlanketCalibration | None = None):
        self.mon, self.cal, self.det = mon, cal, mon.det
        self.full_depth_m = float(full_depth_m or FULL_DEPTH_DEFAULT_M)
        self.live_source = live_source
        self.blanket = blanket
        self._roi_level_active = live_source and (cal.marker_mode == "virtual"
                                                  or bool(blanket and blanket.enabled))
        args = mon.args
        self.wet_on = float(args.wet_coverage)
        self.wet_off = float(args.dry_coverage)
        self.flood_on = float(getattr(self.det, "flood_min_cov", FLOOD_ON)) if live_source else FLOOD_ON
        self.flood_off = min(FLOOD_OFF, self.flood_on * 0.5) if live_source else FLOOD_OFF
        self.smooth_s = LIVE_SMOOTH_S if live_source else SMOOTH_S
        self.smooth_pct = LIVE_SMOOTH_PCT if live_source else SMOOTH_PCT
        self.confirm_s = LIVE_CONFIRM_S if live_source else CONFIRM_S
        self.condition: str | None = None       # None = undecided (start, new loop): no confirmation wait
        self._cand: str | None = None
        self._cand_since = 0.0
        self._regime_t = 0.0                    # when the evidence for the current condition began
        self.flood_pct = 0.0                    # water sheet share of the flood ROI (%), before gating
        self.change_pct = 0.0                   # share of the flood ROI that no longer matches the dry reference (%)
        self.active = False                     # this frame's level came from the flood ROI
        self._marker_level = None               # blanket edge measured on the physical marker, if visible
        self._hist: collections.deque = collections.deque()     # (t, water share) of the last SMOOTH_S
        self._marker_hist: collections.deque = collections.deque()  # (t, marker edge level)
        self._obj_all = None
        self._k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        self._k9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        self._install()

    # ---- wiring -----------------------------------------------------------
    def _install(self):
        det = self.det
        objects, process, note_result = det._objects, det.process, det.note_result

        def objects_kept(crop):
            out = objects(crop)
            self._obj_all = out[0]                  # every moving object (work-crop coordinates)
            return out

        def process_flood_roi(frame, t):
            self._guard_capture(frame)
            frame_used, meas, q = process(frame, t)
            if meas is not None:
                self._apply(meas, q, t)
            return frame_used, meas, q

        def note_result_on_change(t, meas, level, anomaly):
            # floodmon's dry / wet bookkeeping (automatic references, slow daylight adaptation of the
            # reference) must keep seeing how much of the road CHANGED: a wet road without flood
            # water is not dry, and must never be blended into the dry reference
            if meas is not None and hasattr(meas, "change_coverage"):
                meas = dataclasses.replace(meas, flood_coverage=meas.change_coverage)
            return note_result(t, meas, level, anomaly)

        det._objects, det.process, det.note_result = objects_kept, process_flood_roi, note_result_on_change

    def _guard_capture(self, frame):
        """A dry reference averages several frames. In the demo clips the dry scene is short (3.7 s
        at Masterson's), so a capture can run into the cut to the next scene and blend both into
        one reference. Such a capture is cancelled: pause on the dry scene and capture again."""
        cap = self.det.capture
        if cap is None:
            return
        small = cv2.cvtColor(cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA),
                             cv2.COLOR_BGR2GRAY).astype(np.float32)
        first = cap.setdefault("_scene", small)
        if float(np.abs(small - first).mean()) > SCENE_CUT_DIFF:
            self.det.capture = None
            if getattr(self.mon.vmark, "state", None) == "capturing":     # virtual marker step 2/2
                self.mon.vmark.state = "awaiting_removal"
            LOG.warning("[%s] dry reference capture CANCELLED: the video cut to another scene during the "
                        "capture - pause on the dry scene and capture again", self.cal.camera_id)

    def reset(self):
        """New loop of the clip (or setup change): decide the road condition afresh."""
        self.condition, self._cand = None, None
        self._cand_since = self._regime_t = 0.0
        self.flood_pct = self.change_pct = 0.0
        self.active = False
        self._marker_level = None
        self._hist.clear()
        self._marker_hist.clear()

    def begin_reference_capture(self):
        """Use the live flood ROI as the level source after the dry baseline is requested."""
        if self.live_source:
            self._roi_level_active = True
        self.reset()

    def set_blanket_mode(self, enabled: bool):
        """Turn the live blue-blanket depth test on or off."""
        self._roi_level_active = self.live_source and (bool(enabled) or self.cal.marker_mode == "virtual")
        self.reset()

    def set_calibration(self, blanket: BlanketCalibration | None):
        """Use a newly recorded coverage-to-marker curve on the next frame."""
        self.blanket = blanket

    def check_meas(self, meas):
        """The measurement as floodmon's reference-capture / conversion checks expect it:
        flood_coverage = share of the road that changed from the dry reference."""
        if meas is not None and hasattr(meas, "change_coverage"):
            return dataclasses.replace(meas, flood_coverage=meas.change_coverage)
        return meas

    # ---- per frame ----------------------------------------------------------
    def _apply(self, meas, q, t):
        det, cal = self.det, self.cal
        meas.change_coverage = float(meas.flood_coverage)
        self.change_pct = round(meas.flood_coverage * 100, 1)
        self.active = False
        g = det.geom
        if g is None or det.avg is None or meas.water_mask is None:     # hard failure: no image to judge
            return
        if det.capture is not None:
            self.condition, self._cand = "DRY", None
            self._cand_since = self._regime_t = 0.0
            self._hist.clear()
            self._marker_hist.clear()
            self.flood_pct = self.change_pct = 0.0
            meas.change_coverage = meas.flood_coverage = 0.0
            meas.flood_detected = False
            meas.water_mask = np.zeros_like(meas.water_mask)
            if self._uses_flood_roi_level():
                self.active = True
                meas.raw_level_m = 0.0
                meas.scan_level_m = meas.step_level_m = None
                meas.method = "flood_roi"
                if det.mg is not None:
                    meas.resolution_cm_per_px = det.mg.cm_per_px_at(0.0)
            return
        water, cov_now, known_frac = self._flood_water(g, q)
        self._hist.append((t, cov_now))
        while self._hist and t - self._hist[0][0] > self.smooth_s:
            self._hist.popleft()
        cov = self._smoothed()
        before = self.condition
        condition = self._update_condition(cov, meas.change_coverage, t)
        if before is not None and condition != before and "FLOODED" in (before, condition):
            # a flood started or ended: the samples from before belong to the other state
            while len(self._hist) > 1 and self._hist[0][0] < self._regime_t:
                self._hist.popleft()
            cov = self._smoothed()
        self.flood_pct = round(cov * 100, 1)
        if not self._uses_flood_roi_level():
            return                                   # physical marker in view: floodmon reads it
        self.active = True
        flooded = condition == "FLOODED"
        marker_level = self._marker_blanket_level(t)
        self._marker_level = marker_level
        if marker_level is not None and marker_level > 0.0:
            # the blanket is visibly on the ruler: that IS the test flood's depth
            flooded = True
        elif self.blanket is not None and self.blanket.ready:
            # a calibrated shallow blanket can cover less than the generic 10 % flood gate:
            # half of the lowest recorded height is still a real, measured depth
            flooded = flooded or cov >= 0.5 * self.blanket.min_coverage
        # depth = how far the water has climbed the ROI's relief (see the module docstring)
        level = marker_level if marker_level is not None else (
            self._level_from_coverage(cov) if flooded else 0.0)
        meas.raw_level_m = level
        meas.scan_level_m = meas.step_level_m = None
        meas.method = "flood_roi"
        meas.flood_coverage = cov if flooded else 0.0
        meas.flood_detected = flooded
        meas.water_mask = water if flooded else np.zeros_like(water)
        if det.mg is not None:
            meas.resolution_cm_per_px = det.mg.cm_per_px_at(level)
        meas.trust = max(q.score, MIN_TRUST)
        meas.confidence = float(known_frac * max(q.score, 0.2) ** 0.5)
        # floodmon's "too dark / too noisy" verdict compares the picture with the dry reference's
        # texture, which says nothing once the clip shows other footage; the flood ROI's own
        # visibility (not black, not glare) is checked instead
        if q.reason in det.HARD_FAILURES:
            meas.reliable, meas.unreliable_reason = False, q.reason
        elif known_frac < MIN_KNOWN_FRAC:
            meas.reliable, meas.unreliable_reason = False, "flood ROI not visible (glare or darkness)"
        else:
            meas.reliable, meas.unreliable_reason = True, None

    def _uses_flood_roi_level(self) -> bool:
        return self._roi_level_active or (self.cal.marker_mode == "virtual" and self.det.mg is not None)

    def _level_scale_m(self) -> float:
        if self.live_source and self._roi_level_active:
            ref_height = getattr(self.cal, "ref_height_m", None)
            if ref_height is not None and float(ref_height) > 0.0:
                return float(ref_height)
        return self.full_depth_m

    def _marker_blanket_level(self, t: float) -> float | None:
        """Depth of the blue blanket's top edge measured on the physical marker itself.

        Flood-ROI coverage is an area share: because of perspective, 31 % coverage can be
        only 0.20 m up the ruler, so the old fallback curve over-reads it as 0.35 m. When the
        marker is still in view its homography gives the true 0-1 m height directly.
        """
        det = self.det
        g, mg = getattr(det, "geom", None), getattr(det, "mg", None)
        if not self.live_source or g is None or mg is None or det.avg is None:
            return None
        M = g.get("M") if isinstance(g, dict) else None
        rows, width = getattr(mg, "rows", None), getattr(mg, "w", None)
        if M is None or rows is None or width is None:
            return None
        rows, width = int(rows), int(width)
        bgr = np.clip(det.avg, 0, 255).astype(np.uint8)
        rect = cv2.warpPerspective(bgr, M, (width, rows), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        hsv = cv2.cvtColor(rect, cv2.COLOR_BGR2HSV)
        blue = ((hsv[..., 0] >= BLUE_HUE_HSV[0]) & (hsv[..., 0] <= BLUE_HUE_HSV[1])
                & (hsv[..., 1] >= BLUE_MIN_SATURATION) & (hsv[..., 2] >= BLUE_MIN_VALUE))
        valid = g.get("valid") if isinstance(g, dict) else None
        marker_width = width
        if valid is not None and valid.shape == blue.shape:
            blue &= valid > 0
            marker_width = max(1, int((valid > 0).sum(axis=1).max()))
        row_counts = blue.sum(axis=1)
        need = max(2, int(MARKER_EDGE_MIN_WIDTH * marker_width))
        candidates = np.flatnonzero(row_counts >= need)
        if candidates.size == 0:
            return None
        # rectified row 0 is above the marker; row `rows` is the road (0 m)
        level = (rows - int(candidates.min())) / RECT_PPM
        ref = float(getattr(self.cal, "ref_height_m", 1.0) or 1.0)
        level = float(np.clip(level, 0.0, ref))
        self._marker_hist.append((t, level))
        while self._marker_hist and t - self._marker_hist[0][0] > MARKER_EDGE_SMOOTH_S:
            self._marker_hist.popleft()
        return float(np.median([lv for _, lv in self._marker_hist]))

    def _level_from_coverage(self, coverage: float) -> float:
        coverage = float(np.clip(coverage, 0.0, 1.0))
        if self.blanket is not None and self.blanket.ready:
            return self.blanket.level_for(coverage)
        scale = self._level_scale_m()
        if not (self.live_source and self._roi_level_active) or scale <= LIVE_BLANKET_YELLOW_LEVEL_M:
            return coverage * scale

        yellow_coverage = LIVE_BLANKET_YELLOW_COVERAGE
        yellow_level = LIVE_BLANKET_YELLOW_LEVEL_M
        if coverage <= yellow_coverage:
            return coverage * yellow_level / yellow_coverage
        return yellow_level + (coverage - yellow_coverage) * (scale - yellow_level) / (1.0 - yellow_coverage)

    def _flood_water(self, g, q):
        """Water sheet mask (work-crop coordinates, uint8 0/255), its share of the judged flood ROI,
        and the judged share of the ROI."""
        det = self.det
        bgr = np.clip(det.avg, 0, 255).astype(np.uint8)            # temporally averaged crop (low noise)
        lab = cv2.cvtColor(cv2.GaussianBlur(bgr, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
        L = lab[..., 0] * (100.0 / 255.0)
        a, b = lab[..., 1] - 128.0, lab[..., 2] - 128.0
        C = np.hypot(a, b)
        H = np.degrees(np.arctan2(b, a)) % 360.0
        roi = g["flood_mask"] > 0
        glare = (cv2.dilate(L, self._k9) >= GLARE_L) & (C < GLARE_MAX_CHROMA)
        known = roi & (L >= MIN_L) & ~glare
        obj = self._obj_all
        if obj is not None and obj.shape == roi.shape:
            moving = (obj > 0) & roi
            if moving.sum() < SCENE_CHANGE_OBJECTS * max(1, int(roi.sum())):   # vehicles, people
                known &= ~moving
        green_min = GREEN_MIN_CHROMA_DAY if q.lighting == "day" else GREEN_MIN_CHROMA_NIGHT
        colour = (((H >= BROWN_HUE[0]) & (H < BROWN_HUE[1]) & (C >= BROWN_MIN_CHROMA))
                  | ((H >= GREEN_HUE[0]) & (H <= GREEN_HUE[1]) & (C >= green_min)))
        colour &= (C <= MAX_CHROMA) & (L <= MAX_L)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        blue = ((hsv[..., 0] >= BLUE_HUE_HSV[0]) & (hsv[..., 0] <= BLUE_HUE_HSV[1])
                & (hsv[..., 1] >= BLUE_MIN_SATURATION) & (hsv[..., 2] >= BLUE_MIN_VALUE) & roi)
        changed = det.prob >= 0.5 if (det.uses_reference and det.prob is not None) else True
        if self.live_source:
            candidate = blue & changed & known
        else:
            candidate = colour & changed & known
        w = candidate.astype(np.uint8) * 255
        w = cv2.morphologyEx(cv2.morphologyEx(w, cv2.MORPH_OPEN, self._k5), cv2.MORPH_CLOSE, self._k9)
        n_known = int(known.sum())
        n, labels, stats, _ = cv2.connectedComponentsWithStats(w, connectivity=8)
        sheets = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= MIN_SHEET_FRAC * max(n_known, 1)]
        water = np.isin(labels, sheets) & known
        cov = float(water.sum() / n_known) if n_known > 0 else 0.0
        known_frac = n_known / max(1, int(roi.sum()))
        return water.astype(np.uint8) * 255, cov, known_frac

    def _smoothed(self) -> float:
        return float(np.percentile([c for _, c in self._hist], self.smooth_pct))

    def _update_condition(self, cov, change, t) -> str:
        cur = self.condition
        if cov >= (self.flood_off if cur == "FLOODED" else self.flood_on):
            cand = "FLOODED"
        else:
            cand = "WET" if change >= (self.wet_off if cur in ("WET", "FLOODED") else self.wet_on) else "DRY"
        if cur is None:
            self.condition, self._cand = cand, None
        elif cand == cur:
            self._cand = None
        elif cand != self._cand:
            self._cand, self._cand_since = cand, t
        elif t - self._cand_since >= self.confirm_s:
            LOG.info("[%s] road condition %s -> %s (flood water %.0f%%, road changed %.0f%%)",
                     self.cal.camera_id, cur, cand, cov * 100, change * 100)
            self.condition, self._cand, self._regime_t = cand, None, self._cand_since
            if "FLOODED" in (cur, cand) and self.cal.marker_mode == "virtual":
                # outside FLOODED the level is 0 by classification, not a measured depth, so the
                # step into / out of a flood is not a spike: the Kalman filter starts afresh on it
                # (as on a new loop of the clip) instead of holding the old level for persist_s
                self.mon.kalman.reset()
        return self.condition

    # ---- output -------------------------------------------------------------
    def payload_fields(self) -> dict:
        return {
            "road_condition": self.condition,
            "level_source": "flood_roi" if self.active else "marker",
            "flood_water_pct": self.flood_pct,
            "road_change_pct": self.change_pct,
            "full_cover_depth_m": self._level_scale_m(),
            "blanket_calibrated": bool(self.blanket is not None and self.blanket.ready),
            "blanket_marker_level_m": self._marker_level,
        }


def install(mon, cal, blanket: BlanketCalibration | None = None) -> VirtualFloodMarker:
    return VirtualFloodMarker(mon, cal, blanket=blanket)
