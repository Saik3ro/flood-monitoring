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
water line inside the marker ROI. The live blue-blanket test instead simulates water climbing the
marker: the blanket is held up against the marker from the road, and its top edge is read on the
marker's 0-1 m scale (raising the blanket raises the level, lowering it lowers the level). The
flood ROI still detects the blanket on the floor and supplies the road condition, and the marker
ROI still supplies moving-object obstruction signals to Kalman.

  1. Flood water = pixels of the flood ROI that no longer match the dry reference and form a
     connected sheet. Demo clips require flood-water colour (CIE-Lab, the site's
     water is muddy brown or dark green):
           muddy brown       hue 15-70 deg,  chroma >= 3.5   (pale brown water included)
           olive / dk green  hue 70-170 deg, chroma >= 3.5 by day, >= 7 at night (at night a
                                                              weak yellow cast is lamp light on a
                                                              wet road, not water)
     Live Dahua feeds use changed, blue-blanket pixels as flood water for the blue-blanket test
     (OpenCV HSV hue 95-112, either light blue: S >= 55, V >= 150, or the darker woven blanket:
     S >= 80, V >= 60); neutral or other changed floor pixels are not flood water.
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
     water. Live Dahua depth = the blanket's top edge on the marker (the marker homography converts
     the rectified row to metres), and 0 m when the blanket is not on the marker: a blanket lying
     flat on the floor floods the road but has no height. A blanket on the marker also makes the
     road FLOODED, even where it covers little of the flood ROI.

The Monitor pipeline is unchanged: this wraps the feed's detector instance (Monitor calls
self.det.process / self.det.note_result and never replaces it). A live feed switches to the
blanket measurement when its marker is virtual, the blanket test is switched on, or an accepted
dry-reference capture establishes the test baseline. The marker ROI continues to supply
obstruction signals.
"""

from __future__ import annotations

import collections
import dataclasses
import logging

import cv2
import numpy as np

from floodmon.geometry import RECT_PPM

LOG = logging.getLogger("feed-service")

ROAD_CONDITIONS = ("DRY", "WET", "FLOODED")

# flood-water colour (Lab: L* 0-100, a*/b* signed, hue in degrees)
BROWN_HUE = (15.0, 70.0)
BROWN_MIN_CHROMA = 3.5
GREEN_HUE = (70.0, 170.0)
GREEN_MIN_CHROMA_DAY = 3.5
GREEN_MIN_CHROMA_NIGHT = 7.0    # lamp light gives a wet road a weak yellow cast
BLUE_HUE_HSV = (95, 112)         # OpenCV HSV hue range shared by both test blankets
BLUE_MIN_SATURATION = 55         # light-blue blanket: bright but only moderately saturated
BLUE_MIN_VALUE = 150
# Darker, woven blue blanket (CCTV crop: H 105-111, S 77-243 with 1st pct 86, V 63-192 with
# median 150). Half of it is darker than BLUE_MIN_VALUE, so it gets its own band. The light
# blue-grey floor tiles at the test site share the hue but are mostly S 42-63; a shadow on
# them is dark too, so the dark band demands the higher saturation the blanket has.
DARK_BLUE_MIN_SATURATION = 80
DARK_BLUE_MIN_VALUE = 60
MARKER_EDGE_SMOOTH_S = 0.5          # median window for the blanket edge seen on the physical marker
MARKER_EDGE_MIN_WIDTH = 0.15        # share of the marker width that must be blue on a row
MARKER_EDGE_MAX_GAP_M = 0.05        # a fold, shadow or hand this tall does not split the blanket
MARKER_EDGE_MIN_RUN_M = 0.03        # shorter blue runs on the marker are noise, not the blanket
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


def blue_blanket_mask(hsv: np.ndarray) -> np.ndarray:
    """Pixels (OpenCV HSV) coloured like either test blanket: the light-blue one or the darker blue one."""
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    hue = (h >= BLUE_HUE_HSV[0]) & (h <= BLUE_HUE_HSV[1])
    light = (s >= BLUE_MIN_SATURATION) & (v >= BLUE_MIN_VALUE)
    dark = (s >= DARK_BLUE_MIN_SATURATION) & (v >= DARK_BLUE_MIN_VALUE)
    return hue & (light | dark)


def lowest_run_top(on: np.ndarray, max_gap: int, min_run: int) -> int | None:
    """Top index of the lowest run of True rows (index 0 = top, last = bottom).

    Runs separated by at most `max_gap` False rows are joined; runs spanning fewer than `min_run`
    rows are skipped. The blanket rises from the road, so its run is the lowest one: blue higher
    up that is not joined to it (a blue shirt above the hands holding the blanket) is ignored.
    """
    idx = np.flatnonzero(on)
    if idx.size == 0:
        return None
    top = bottom = int(idx[-1])
    for r in idx[-2::-1]:
        r = int(r)
        if top - r - 1 > max_gap:               # a real gap: the run below is complete
            if bottom - top + 1 >= min_run:
                return top
            bottom = r
        top = r
    return top if bottom - top + 1 >= min_run else None


class VirtualFloodMarker:
    def __init__(self, mon, cal, full_depth_m: float | None = None, live_source: bool = False,
                 blanket_test: bool = False):
        self.mon, self.cal, self.det = mon, cal, mon.det
        self.full_depth_m = float(full_depth_m or FULL_DEPTH_DEFAULT_M)
        self.live_source = live_source
        self.blanket_test = bool(blanket_test)
        self._roi_level_active = live_source and (cal.marker_mode == "virtual" or self.blanket_test)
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
        self._marker_level = None               # blanket edge on the marker (m); None = not measured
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
        self.blanket_test = bool(enabled)
        self._roi_level_active = self.live_source and (self.blanket_test or self.cal.marker_mode == "virtual")
        self.reset()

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
        # live blanket test: the blanket's top edge on the marker is the water level
        marker_level = (self._marker_blanket_level(t)
                        if self.live_source and self._uses_flood_roi_level() else None)
        self._marker_level = marker_level
        on_marker = bool(marker_level)
        before = self.condition
        # water standing on the marker floods the road even where the floor ROI shows little of it
        condition = self._update_condition(max(cov, self.flood_on) if on_marker else cov,
                                           meas.change_coverage, t)
        if before is not None and condition != before and "FLOODED" in (before, condition):
            # a flood started or ended: the samples from before belong to the other state
            while len(self._hist) > 1 and self._hist[0][0] < self._regime_t:
                self._hist.popleft()
            cov = self._smoothed()
        self.flood_pct = round(cov * 100, 1)
        if not self._uses_flood_roi_level():
            return                                   # physical marker in view: floodmon reads it
        self.active = True
        flooded = condition == "FLOODED" or on_marker
        if self.live_source:
            # only the blanket's height counts: lying flat on the floor it floods the road at 0 m
            level = marker_level or 0.0
        else:
            # depth = how far the water has climbed the ROI's relief (see the module docstring)
            level = self._level_from_coverage(cov) if flooded else 0.0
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

    def _marker_blanket_level(self, t: float) -> float | None:
        """Height (m) of the blue blanket's top edge on the marker: 0.0 when no blanket is on it,
        None when the marker geometry is not available.

        The marker's homography gives the true 0-1 m height of the edge directly, whatever the
        perspective. A short median keeps a single missed frame from dropping the level to 0 m.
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
        blue = blue_blanket_mask(cv2.cvtColor(rect, cv2.COLOR_BGR2HSV))
        valid = g.get("valid") if isinstance(g, dict) else None
        marker_width = width
        if valid is not None and valid.shape == blue.shape:
            blue &= valid > 0
            marker_width = max(1, int((valid > 0).sum(axis=1).max()))
        need = max(2, int(MARKER_EDGE_MIN_WIDTH * marker_width))
        top = lowest_run_top(blue.sum(axis=1) >= need,
                             max_gap=int(MARKER_EDGE_MAX_GAP_M * RECT_PPM),
                             min_run=int(MARKER_EDGE_MIN_RUN_M * RECT_PPM))
        level = 0.0
        if top is not None:
            # rectified row 0 is above the marker; row `rows` is the road (0 m)
            ref = float(getattr(self.cal, "ref_height_m", 1.0) or 1.0)
            level = float(np.clip((rows - top) / RECT_PPM, 0.0, ref))
        self._marker_hist.append((t, level))
        while self._marker_hist and t - self._marker_hist[0][0] > MARKER_EDGE_SMOOTH_S:
            self._marker_hist.popleft()
        return float(np.median([lv for _, lv in self._marker_hist]))

    def _level_from_coverage(self, coverage: float) -> float:
        """Demo clips: water share x the site's full-cover depth."""
        return float(np.clip(coverage, 0.0, 1.0)) * self.full_depth_m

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
        blue = blue_blanket_mask(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)) & roi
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
            # live feeds measure the blanket on the marker: no full-cover depth is involved
            "full_cover_depth_m": None if self.live_source else self.full_depth_m,
            "blanket_marker_level_m": self._marker_level,
        }


def install(mon, cal, blanket_test: bool = False) -> VirtualFloodMarker:
    return VirtualFloodMarker(mon, cal, blanket_test=blanket_test)
