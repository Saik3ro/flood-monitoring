# FloodSight — Complete System Overview

> **Document purpose.** This is the exhaustive root-level reference for the FloodSight repository as it exists on 27 November 2026. It covers the product, architecture, source tree, runtime topology, web frontend, server/API, MongoDB contract, OpenCV engine, Python feed service, algorithms, payloads, automated tests, browser UAT, `test results overall.docx` measurement evidence, defects, known issues, and recommendations.
>
> **Evidence basis.** Everything below was derived from files in this workspace and fresh verification runs. No external system documentation was assumed. Where a source is stale, contradictory, or only partially reproduced, the contradiction is stated explicitly rather than hidden.
>
> **Repository state.** This document was added without committing or overwriting user work. At the time of writing, the only tracked modification is `feed-service/setups/mastersons/flood_config.json`, where `virtual_marker` was changed from `true` to `false`; the test/UAT/doc artifacts named in this overview are untracked local artifacts. No git commit was made.

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [Scope, sources, and evidence quality](#2-scope-sources-and-evidence-quality)
3. [Product definition](#3-product-definition)
4. [Repository and module map](#4-repository-and-module-map)
5. [Runtime topology and end-to-end data flow](#5-runtime-topology-and-end-to-end-data-flow)
6. [Frontend application](#6-frontend-application)
7. [Server API and MongoDB contract](#7-server-api-and-mongodb-contract)
8. [Python OpenCV feed service](#8-python-opencv-feed-service)
9. [Canonical `floodmon` computer-vision engine](#9-canonical-floodmon-computer-vision-engine)
10. [Payloads, schemas, and status semantics](#10-payloads-schemas-and-status-semantics)
11. [Fresh automated verification](#11-fresh-automated-verification)
12. [User acceptance testing — complete results](#12-user-acceptance-testing--complete-results)
13. [`test results overall.docx` — measurement and routing evidence](#13-test-results-overalldocx--measurement-and-routing-evidence)
14. [Defects and known issues](#14-defects-and-known-issues)
15. [Recommendations](#15-recommendations)
16. [Appendices](#16-appendices)

---

## 1. Executive summary

FloodSight is a responsive, browser-based flood-monitoring dashboard for Cagayan de Oro City. It combines:

- a React 19 + TypeScript + Vite + TanStack Router frontend,
- Firebase Google sign-in with client-side role resolution,
- a same-origin Node/H3 API layer backed by MongoDB,
- a local Python HTTP service that streams clean and OpenCV-annotated video,
- a modular OpenCV measurement engine (`floodmon`) that estimates flood depth from CCTV footage,
- Leaflet map pins, notifications, live metrics, a ten-minute trend chart, camera configuration, and user administration.

The running system is a **research/prototype deployment**, not a hardened production service. Two static demo feeds (`mastersons`, `kauswagan`) replay edited CDRRMO clips in a loop and are measured live. Other cameras can be discovered dynamically from MongoDB and processed from Dahua RTSP streams. The dashboard itself still uses local/dev session fallbacks and a client-side store for several prototype behaviors.

### 1.1 Verified system state

| Area | Verified outcome |
|---|---|
| Frontend build | `npm run build` passed; Vite transformed **2,633 modules**. |
| Feed-service tests | `npm run test:feeds`: **46 tests, 75.712 s, OK**. |
| OpenCV engine tests | `OpenCV-FloodMonitoring-main/tests/test_core.py`: **25 tests, 35.656 s, OK**. |
| Live servers | `http://localhost:8080/` returned **200**; `GET http://127.0.0.1:8765/feeds` returned **200**, `db=connected`, with 3 feeds. |
| Executed UAT workbook | **49 cases**: 39 Pass, 5 Fail, 4 Blocked, 1 N/A. Workbook Progress = **80.12820512820512 %** (unweighted module mean). Case-weighted pass = **39/49 = 79.59 %**. |
| Raw browser JSON | **53 records**: 43 Pass, 5 Fail, 4 Blocked, 1 N/A; 4 JSON-only supplementary cases. |
| UAT defects | **DEF-001, DEF-004, DEF-007, DEF-008, DEF-009**. |
| Lint | Full `npm run lint` fails: **8,195 Prettier CRLF errors + 11 warnings**; non-format ESLint passes with 0 errors. |
| TypeScript | `npx tsc --noEmit` exits 2 with **13 errors**, mostly missing `.jsx` declarations plus two `Buffer`/`BodyInit` errors. |
| Security | Admin is enforced in the UI only; feed setup/actions and camera `PATCH` have no server-side role check. |
| Measurement caveat | `pixel_detection_accuracy` is self-referenced and structurally `1.0`; `classification_accuracy` is not ground-truth accuracy. |
| Image-quality caveat | Kauswagan POOR-quality frames can report high coverage but stay NORMAL/SAFE. |
| Live camera caveat | A real Dahua host (`192.168.254.200:554`) was unreachable during verification, so live RTSP was not revalidated. |

### 1.2 Critical findings at a glance

1. **Security gap (DEF-004).** Any caller can reach `/api/feeds/*/setup`, `/api/feeds/*/actions`, and `/api/cameras/:id` `PATCH` without an admin check.
2. **Missing UX fallbacks (DEF-007, DEF-008, DEF-009).** Broken snapshots show broken images, offline feeds look normal, and cameras with null coordinates still receive default map pins.
3. **Authentication not fully verified.** Real Google sign-in and rejection of an unregistered account are Blocked; UAT used a dev-session fallback.
4. **POOR-quality hold.** `test results overall.docx` records Kauswagan at 97.6 % flood coverage with `image_quality.mode = POOR`, confidence `0.289`, and status NORMAL.
5. **Documentation drift.** `RUN_PROJECT_MANUAL.md` still says 25 feed-service tests; `LOGS.md` records 13 → 17 → 18 historical counts. Current count is 46.
6. **Evidence quality caveats.** Two attempted screenshots never materialized, two screenshot pairs are byte-identical, ACL scenario labels are swapped between JSON and workbook, and the ISO workbook is an unrelated template.

---

## 2. Scope, sources, and evidence quality

### 2.1 Primary source artifacts

| Path | Role |
|---|---|
| `package.json` | Canonical npm scripts and dependency inventory. |
| `SPEC.md` | Product requirements, users, data model, acceptance criteria, out-of-scope items. |
| `RULES.md` | Naming, formatting, and implementation conventions. |
| `LOGS.md` | Chronological implementation history, failures, defects, and historical test counts. |
| `RUN_PROJECT_MANUAL.md` | Operating instructions; contains stale feed-test count. |
| `src/` | React/TanStack frontend, server API, DB helper, hooks, components, legacy Python files. |
| `feed-service/` | Local Python HTTP service, worker, metrics, Mongo sink, blanket/marker logic, tests. |
| `OpenCV-FloodMonitoring-main/` | Canonical modular `floodmon` package, CLI, tools, and 25-test suite. |
| `Internal_UAT_FloodSight_Executed.xlsx` | Executed 49-case FloodSight UAT workbook. |
| `uat_run_results.json` | Raw browser UAT results: 53 records plus 2 console errors. |
| `uat_evidence/` | 30 screenshot PNGs referenced by UAT. |
| `test results overall.docx` | 64,622,340-byte OpenCV measurement/routing evidence scrapbook with 62 embedded images. |
| `_scan_xlsx_dump.txt` | Full text dump of both UAT workbooks. |
| `_scan_docx_dump.txt` | Extracted text of `test results overall.docx` (1,177 non-empty lines). |
| `_uat_browser_run.mjs`, `_uat_fix.mjs`, `_uat_fix2.mjs`, `_uat_final_cases.mjs` | Playwright runners that produced/curated the UAT JSON. |
| `_build_uat_sample.py` | Builds the executed workbook from the ISO template and JSON. |
| `chapter4_uat_tables.tex`, `use_cases_full_with_additions.tex` | Thesis Chapter 4 tables and UC-01–UC-13 catalog. |
| `paper_results/`, `camera_evaluation_outputs/` | Earlier camera-evaluation JSON/CSV and processed images. |
| `PROMPTS/` | Historical implementation prompts used during development. |

### 2.2 Fresh verification logs

Exact logs were written to:

- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_feed_tests_full.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_cv_tests_full.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_build_full.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_lint.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_lint_nonformat.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_tsc.txt`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_lint_full.json`
- `C:\Users\PC\AppData\Local\Temp\opencode\floodsight_artifact_stats.txt`

### 2.3 Evidence-quality rules used in this document

1. The **executed workbook** is authoritative for the 49-case UAT count; the JSON is authoritative for the two console errors and four supplementary cases.
2. `Internal_UAT_ISO-29119-1.xlsx` is **not FloodSight evidence**. It is a style template for an unrelated police/officer-monitoring system.
3. `test results overall.docx` is **not part of the 25 November browser UAT**. Its captures are dated 23 November; it supports accuracy/measurement and routing-metrics discussion.
4. Controlled browser injection, aborted requests, direct API calls, and dev-session fallback are reported as such. They are not claimed as production end-to-end verification.
5. Raw long-running `summary.csv` aggregates contain obviously shifted values (for example `confidence` maxima of 98.5 and `pixel_detection_accuracy` maxima above 1,500). They are treated as diagnostic only; the curated compilations and DOCX payloads are used for reported metrics.

---

## 3. Product definition

### 3.1 Purpose and users

FloodSight lets authorized users monitor flood conditions from CCTV sources, view status and water level by location, inspect snapshots and live video, navigate from notifications to a map, and manage cameras/users when authorized.

| Role | Intended capability |
|---|---|
| Viewer | Sign in, view dashboard/map/notifications/detail panels. |
| Authority | View monitoring data and act on alerts. |
| Admin | Configure cameras, manage users, control access-related settings. |

### 3.2 Functional requirements from `SPEC.md`

- Google sign-in through Firebase Authentication.
- Protected routes redirect unauthenticated users to `/login`.
- Admin pages restricted to admins in the UI.
- Dashboard with branding, navigation, camera counts, and NORMAL/ALERT/DANGER summaries.
- Horizontally scrollable camera carousel with location, status, water level, and timestamps.
- Camera selection updates a detail panel.
- Map overview with color-coded pins.
- Automatic timed refresh.
- Live OpenCV feed with clean/annotated stream and overlay toggle that affects display only.
- Live metrics: level, status, coverage, confidence, rate, resolution, image quality, marker mode, processing speed.
- Ten-minute trend from MongoDB.
- One camera document update plus reading/metric writes per second/event as implemented.
- Camera Configuration supports flood ROI polygon, marker ROI, reference height, dry reference, virtual marker lock/convert/unlock, save, restart, pause/play, and the blue-blanket depth test switch.
- User Access supports add/update/remove with roles `admin`, `authority`, `viewer`.

### 3.3 Use-case catalog

`use_cases_full_with_additions.tex` defines UC-01 to UC-13. UC-01 and UC-03–UC-07 come from the thesis paper; UC-02 was revised to use drag-selected ROI and camera location with threshold configuration removed; UC-08–UC-13 are implementation additions marked with `% ADDED`.

| ID | Use case | UAT prefixes |
|---|---|---|
| UC-01 | Log in to the system | LOG |
| UC-02 | Configure camera set ups | CAM |
| UC-03 | View processed CCTV snapshots | SNA |
| UC-04 | Access dashboard with multiple CCTV data | DSL |
| UC-05 | Monitor near real-time flood updates | LIV |
| UC-06 | View map-based CCTV overview | MAP |
| UC-07 | Manage user access | USR |
| UC-08 | View account profile and sign out | PRF |
| UC-09 | Enforce role-based access control | ACL |
| UC-10 | View live OpenCV feed, metrics, and trend | FED |
| UC-11 | Respond to a flood notification | NOT |
| UC-12 | Calibrate an OpenCV feed camera | CAL |
| UC-13 | Use the dashboard on a mobile viewport | MOB |

### 3.4 Explicitly out of scope

From `SPEC.md`: real CCTV/API production integration, physical sensor ingestion, full production backend, payment/reporting/citizen portal features, and multi-language support. The OpenCV feeds replay recorded CDRRMO clips to simulate live feeds.

---

## 4. Repository and module map

### 4.1 Root directories

| Directory | Contents |
|---|---|
| `src/` | Frontend, route modules, server API, MongoDB helper, frontend components, hooks, local store, legacy Python CV files, per-video setup folders. |
| `feed-service/` | Python HTTP server, worker, CV wrapper, Mongo sink, metrics capture, marker memory, blanket test, tests, local videos/setups/captures. |
| `OpenCV-FloodMonitoring-main/` | Canonical `floodmon` package, CLI entry point, tools, tests, saved older backup. |
| `uat_evidence/` | 30 UAT PNG screenshots. |
| `paper_results/` | Earlier paper-evaluation JSON, CSV, and images. |
| `camera_evaluation_outputs/` | Processed PNG frames from camera evaluation. |
| `PROMPTS/` | Development prompt history. |
| `dist/`, `.tanstack/`, `.lovable/`, `node_modules/`, `.venv/` | Build/runtime/dependency artifacts. |
| `$tmp/` | Local temporary workspace artifacts. |

### 4.2 Frontend source map

Important files:

- `src/main`/router entry: `src/router.tsx`, `src/routeTree.gen.ts`, `src/start.ts`, `src/routes/__root.tsx`.
- Server entry: `src/server.ts`.
- Auth: `src/context/AuthContext.jsx`, `src/components/auth/Login.jsx`, `src/components/auth/PrivateRoute.jsx`, `src/services/firebase.ts`, `src/services/firebase.js`.
- Routes: `login.tsx`, `profile.tsx`, `_auth.tsx`, `_auth.index.tsx`, `_auth.config.tsx`, `_auth.map-view.tsx`, `_auth.users.tsx`.
- FloodSight components: `AppShell.tsx`, `StatusBadge.tsx`, `DangerLegend.tsx`, `CameraMap.tsx`, `NotificationSidebar.tsx`, `WaterLevelTrend.tsx`, `LiveFeedPlayer.tsx`, `FeedMetrics.tsx`, `FeedSetupEditor.tsx`.
- Hooks/state: `src/hooks/use-feed-data.ts`, `src/hooks/use-mobile.tsx`, `src/lib/floodsight/useLiveCameras.ts`, `src/lib/floodsight/store.ts`, `src/lib/floodsight/types.ts`.
- Server helpers: `src/lib/db.server.ts`, `src/lib/feed-service.server.ts`, `src/lib/camera-stream.server.ts`, `src/lib/config.server.ts`, `src/lib/error-capture.ts`, `src/lib/error-page.ts`.
- UI primitives: 48 shadcn/Radix-style files under `src/components/ui/`.

### 4.3 Python source map

`feed-service/`:

| File | Responsibility |
|---|---|
| `server.py` | HTTP endpoints, feed discovery, exclusive port bind, setup validation, action dispatch. |
| `worker.py` | Per-feed worker thread, looping clip/live source, measurement, MJPEG/JPEG publication, commands. |
| `virtual_flood_marker.py` | Feed-specific flood-ROI/blue-blanket wrapper around a `floodmon` detector instance. |
| `marker_memory.py` | Physical marker GREEN/YELLOW/RED band learning and status mapping. |
| `mongo_sink.py` | Camera updates, readings, event tracking, status mapping. |
| `metrics_capture.py` | Local captures and `camera_metrics` documents with PA/CA and latency. |
| `tests/test_feed_service.py` | 46 unittest cases. |

`OpenCV-FloodMonitoring-main/floodmon/`:

`app.py`, `pipeline.py`, `detector.py`, `quality.py`, `kalman.py`, `bands.py`, `geometry.py`, `calibration.py`, `modes.py`, `video.py`, `lens.py`, `tags.py`, `recorder.py`, `feed.py`, `evaluation.py`, `synthetic.py`, `ui.py`, `config.py`, `__init__.py`.

Entry point: `OpenCV-FloodMonitoring-main/FloodMonitoring.py`. Tools: `tools/make_synthetic_video.py`, `tools/evaluate.py`, `tools/calibrate_lens.py`, `tools/make_aruco_tags.py`.

### 4.4 Legacy and parallel implementations

These remain in the repository but are **not** the canonical web pipeline:

- `src/FloodMonitoring2.py` — 2,533-line monolithic predecessor with `CAMERA_MODE = "dahua"` and an embedded password; includes older `CameraPose`, `PoleWatch`, and payload fields.
- `src/FloodDetection_Video.py` — 713-line video-session wrapper that imports `FloodMonitoring2 as fm`.
- `OpenCV-FloodMonitoring-main/FloodMonitoring_overwritten_backup.py.txt` — 1,472-line `.txt` backup, not importable.
- Root `flood_config.json`, `src/flood_config.json`, and `src/video_setups/*/flood_config.json` use older schemas (`pole_roi`, `camera_pose`, etc.).
- `cameraTest.py` and `CameraTest_v0.4.py` are paper/evaluation scripts; `CameraTest_v0.4.py` takes the camera password from `CAMERA_PASSWORD`.

### 4.5 Documentation and thesis artifacts

- `SPEC.md`, `RULES.md`, `LOGS.md`, `RUN_PROJECT_MANUAL.md` exist at root.
- There is **no root `README.md`**, no `.github/`, no dedicated test plan/report file, and no npm UAT script. The only README files are under `OpenCV-FloodMonitoring-main/`, `feed-service/`, `feed-service/videos/`, and `src/routes/`.
- `OpenCV-FloodMonitoring-main/notes.txt` exists but is empty; `OpenCV-FloodMonitoring-main/NOTES.md` contains the substantive implementation notes.
- `chapter4_uat_tables.tex` contains two tables: use-case realization and UAT result summary.
- `chapter4_uat_tables.pdf` predates the final `.tex` modification, so the PDF may not include final edits.
- `use_cases_full_with_additions.tex`/PDF catalog UC-01–UC-13.

---

## 5. Runtime topology and end-to-end data flow

### 5.1 Topology

```text
Browser (desktop 1440x900 / mobile 390x844)
  |
  | HTTPS/HTTP same-origin routes
  v
Vite / TanStack Start server  http://localhost:8080
  |-- /api/cameras, /api/cameras/:id/readings, snapshot proxy  -> MongoDB
  |-- /api/feeds/*                                            -> feed-service proxy
  `-- React routes / SSR fallback
        |
        v
Python feed service  http://127.0.0.1:8765
  |-- GET /feeds, /reading, /setup, /frame.jpg, MJPEG /stream
  |-- PUT /setup, POST /actions
  `-- worker threads -> floodmon Monitor
                         |
                         v
                     OpenCV measurement
                         |
                         v
MongoDB: cameras / flood_readings / camera_metrics
```

### 5.2 Environment variables

From `.env.example`:

| Variable | Purpose |
|---|---|
| `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID` | Firebase Google sign-in. |
| `MONGODB_URI` | MongoDB Atlas connection string. Required by `src/lib/db.server.ts`. |
| `MONGODB_DB` | Database, default `floodsight` in code; example uses `CCTVs`. |
| `MONGODB_COLLECTION` | Camera collection, example `cctv data`. |
| `MONGODB_READINGS_COLLECTION` | Default `flood_readings`. |
| `MONGODB_METRICS_COLLECTION` | Default `camera_metrics`. |
| `FEED_SERVICE_URL` | Default `http://127.0.0.1:8765`. |
| `FEED_SERVICE_PORT` | Default `8765`. |

### 5.3 npm scripts

| Script | Command |
|---|---|
| `dev` | `vite dev` |
| `feeds` | `.venv\Scripts\python.exe feed-service/server.py` |
| `test:feeds` | `.venv\Scripts\python.exe -m unittest discover -s feed-service/tests -v` |
| `build` | `vite build` |
| `build:dev` | `vite build --mode development` |
| `preview` | `vite preview` |
| `lint` | `eslint .` |
| `format` | `prettier --write .` |

Startup order for a full local run: configure `.env`, ensure MongoDB is reachable, run `npm run feeds`, then run `npm run dev`. The feed service binds port 8765 exclusively on Windows so a duplicate instance fails with `WinError 10048` instead of silently sharing the port.

### 5.4 Fresh live smoke checks

- `npm run feeds` was started in the background.
- `GET http://127.0.0.1:8765/feeds` returned **200**:
  - `mastersons: running`
  - `kauswagan: running`
  - `cctv-6b0459e61c05487bcf635507: starting`
  - `db=connected`
- `GET http://localhost:8080/` returned **200**.
- A duplicate feed-service start failed correctly with `[WinError 10048]`.
- RTSP verification against `192.168.254.200:554` was unavailable because the host was unreachable.

### 5.5 End-to-end measurement flow

1. `VideoSource` or `LoopingClip`/`LiveCameraClip` delivers a resized BGR frame.
2. Optional lens undistortion and optional ArUco similarity alignment.
3. Quality assessment classifies lighting and estimates noise, shake, movement, haze, and photometric gain/offset.
4. Water evidence is built from dry-reference Lab + texture comparison, or HSV flood colour fallback.
5. MOG2 removes moving objects; objects intersecting the marker ROI become obstruction signals.
6. Flood ROI coverage and marker-ROI waterline scanning/step fitting produce a raw level.
7. The feed wrapper may replace the level source with virtual flood-ROI depth or a live blue-blanket edge reading.
8. Kalman gating/hold/relock or direct live measurement smooths the level.
9. Status uses 0.30/0.50 m thresholds with 2 cm downward hysteresis, or remembered physical marker bands.
10. `build_payload()` plus feed extras produces the reading.
11. Outputs: terminal/JSON, CSV, MJPEG, local JPEG/JSON captures, MongoDB camera/reading/metric documents.
12. Frontend polls readings and history, displays streams/metrics/trends, and sends setup/action commands.

---

## 6. Frontend application

### 6.1 Stack

React 19, TypeScript 5.8, Vite 7, TanStack Router/Start/Query, Tailwind CSS 4, shadcn/Radix UI primitives, Firebase 12, Leaflet 1.9, Recharts, Sonner, Embla carousel, React Hook Form/Zod, Lucide icons, MongoDB Node driver 7, Playwright (dev dependency).

### 6.2 Routes and screens

| Route | File | Purpose |
|---|---|---|
| `/login` | `src/routes/login.tsx` | Google sign-in screen. |
| `/` | `src/routes/_auth.index.tsx` | Dashboard: header, summary counts, camera carousel, detail panel, notification sidebar. |
| `/map-view` | `src/routes/_auth.map-view.tsx` | Leaflet map with status pins and `?camera=<id>` deep-link focus. |
| `/config` | `src/routes/_auth.config.tsx` | Camera configuration: picker/filter, camera fields, snapshot/ROI editor, feed setup editor. |
| `/users` | `src/routes/_auth.users.tsx` | User add/update/remove table. |
| `/profile` | `src/routes/profile.tsx` | Account info and sign out. |
| `_auth.tsx` | `src/routes/_auth.tsx` | Protected layout; uses `PrivateRoute` and `AuthContext`. |
| `__root.tsx` | `src/routes/__root.tsx` | Root layout/error boundary. |

### 6.3 Authentication and role resolution

`src/context/AuthContext.jsx`:

- `ADMIN_EMAILS` contains `langgamen.carlsyker@gmail.com` and `barillo.juliusvincent@gmail.com`.
- `normalizeRole()` accepts `admin`, `authority`, `viewer`; anything else becomes `viewer`.
- `resolveRoleForUser()` prefers hard-coded admin email, Firebase custom claims (`role`, `authority`, `authorities`, `roleName`), then stored user role, then `viewer`.
- In dev, a `localStorage.floodsight-state-v1` `currentUserId` creates a fallback user `<id>@dev.local` named `Dev User`; this is what UAT used.
- `onAuthStateChanged` maps Firebase users, upserts them into the local store, refreshes ID-token claims, and sets `user`, `isAdmin`, `role`, `loading`.
- `setAdminMode()` is legacy and persists `floodsight_admin_mode`.
- `logout()` calls Firebase `signOut` and resets client state.

**Security limitation:** all of this is client-side. No server API route verifies the Firebase token or role.

### 6.4 Dashboard data flow

`src/lib/floodsight/useLiveCameras.ts`:

- Fetches `/api/feeds`, maps feed listings to dashboard `Camera` objects.
- Fetches `/api/cameras`, merges DB cameras with live feeds by camera ID.
- Sets `dbStatus` to `connected`/`error` and `feedError` on feed failure.
- Refreshes every **7 seconds**.
- `mapFeedListing()` maps OpenCV `SAFE`/`NORMAL` to dashboard `NORMAL`, `DANGER`, `ALERT`, or falls back to `statusFromLevel()`.
- Feed camera IDs are `feed.camera_id ?? "feed-" + feed.id`; coordinates default to `8.4822, 124.6433` when missing. This defaulting is the cause of DEF-009.
- Snapshot URL becomes `/api/feeds/<id>/frame.jpg?overlay=0`; stream path `/api/feeds/<id>/stream`.

`src/hooks/use-feed-data.ts`:

- `useFeedReading(feedId)` polls `/api/feeds/<id>/reading` every **1 second**.
- `useFeedHistory(cameraId, minutes = 10)` polls `/api/cameras/<id>/readings?minutes=10` every **5 seconds**.

### 6.5 Components

| Component | Behavior |
|---|---|
| `AppShell.tsx` | Branding, desktop/mobile navigation, active-route highlighting, profile avatar/sign-out affordance. |
| `StatusBadge.tsx` | NORMAL/ALERT/DANGER badge with colour semantics. |
| `DangerLegend.tsx` | Shared legend extracted in 08/13/2026. |
| `CameraMap.tsx` | Leaflet map, pins, popups, `focusId` prop to fly to a camera from notifications. A known cleanup warning references `markersRef.current`. |
| `NotificationSidebar.tsx` | Severity-sorted notifications; desktop persistent column, mobile bell-triggered `Sheet`. |
| `WaterLevelTrend.tsx` | Recharts trend from `flood_readings`. |
| `LiveFeedPlayer.tsx` | Displays `/api/feeds/<id>/stream?overlay=0|1`. |
| `FeedMetrics.tsx` | Shows water level, coverage, confidence, fps, quality, validity, marker mode; maps `SAFE` to NORMAL and `NOT_CALIBRATED` to `SETUP NEEDED`. |
| `FeedSetupEditor.tsx` | Flood ROI drag editor, marker editor, reference height, dry reference, pause/play, restart, virtual marker, blanket test switch, save, and direct `/setup`/`/actions` calls. |

### 6.6 Frontend known behaviors

- Camera Config filter/numbered picker was introduced to replace 21 wrapping pills.
- HSV threshold editing was removed from Camera Config in 08/13/2026.
- UAT's ACL scenario labels are mismatched between workbook and JSON; see §12.9.
- `PRF-UAT-04` sign-out evidence exists only in JSON, not in the workbook.

---

## 7. Server API and MongoDB contract

### 7.1 `src/server.ts` custom API routes

| Method and path | Behavior | Error handling |
|---|---|---|
| `GET /api/feeds[...]` | Proxies any `/api/feeds` sub-path to `proxyFeedRequest`. | Upstream offline → `503` with “OpenCV feed service is offline. Start it with `npm run feeds`.” |
| `GET /api/cameras` | Returns normalized camera documents from MongoDB. | Errors fall through to SSR/500 handler. |
| `POST /api/cameras` | Creates a camera from `{ camera: {...} }`; returns 201. | 400 invalid payload; 500 create failure. |
| `GET /api/cameras/:id/readings?minutes=N` | Reads `flood_readings` for the last N minutes; validates `0 < N <= 1440`; max 600 points, reversed to chronological order. | 400 invalid minutes; 500 read failure. |
| `POST /api/cameras/:id/snapshot/test` | Fetches a test snapshot from a supplied `streamConfig`. | 401 auth, 502 unreachable/response, 504 timeout, 500 other. |
| `GET /api/cameras/:id/snapshot` | Fetches persisted camera snapshot using stored `streamConfig`. | 404 not configured; same snapshot error mapping. |
| `PATCH /api/cameras/:id` | Updates a camera document via `updateCameraFeed`. | 400 invalid payload; 500 update failure. |
| All other paths | Delegates to TanStack Start server entry. | Catastrophic h3 `unhandled HTTPError` 500s are converted to an HTML error page. |

**No role check exists on any of these routes.** `POST`/`PATCH` camera routes and all feed proxy methods are accessible without Firebase verification.

### 7.2 Feed proxy

`src/lib/feed-service.server.ts`:

- Defaults `FEED_SERVICE_URL` to `http://127.0.0.1:8765`.
- Allows `GET`, `PUT`, `POST`.
- Validates the sub-path.
- Streams upstream responses unchanged, including MJPEG.
- Returns `503` when the Python feed service is unreachable.

### 7.3 MongoDB mapping

`src/lib/db.server.ts`:

- Requires `MONGODB_URI`; uses a global cached `MongoClient`.
- Defaults: DB `floodsight`, camera collection `cameras`, readings `flood_readings`, max 600 readings.
- If the configured camera collection is empty, searches all collections for documents with `water_level`, `status`, or GeoJSON `location.type: "Point"`.
- `mapCamera()` handles GeoJSON `[lng, lat]`, string locations, generated `CCTV n · lat, lng` labels, ROI defaults, HSV defaults, and feed sub-documents.
- Feed cameras do not have their live `water_level`, `status`, or `timestamp` overwritten by frontend saves.
- `buildCameraSetPayload()` writes GeoJSON `location`, `location_label`, `roi_config`, `hsv_thresholds`, and optional `stream_config`.
- `getFeedReadings()` projects `_id` away and returns `{ timestamp, waterLevel, status, floodCoveragePct }` in chronological order.

### 7.4 Snapshot proxy

`src/lib/camera-stream.server.ts` supports digest/basic camera authentication and image validation. Errors are classified as `CameraAuthError`, `CameraTimeoutError`, `CameraUnreachableError`, `CameraResponseError`.

### 7.5 Collections

| Collection | Writer | Content |
|---|---|---|
| Camera collection (`cctv data` in `.env.example`) | Node API + `mongo_sink.py` | Camera identity, location/label, `water_level`, `status`, `timestamp`, `stream_config`, `roi_config`, `hsv_thresholds`, `feed` sub-document. |
| `flood_readings` | `mongo_sink.py` | One document per second plus event writes per feed: camera ID, timestamp, video time, loop index, levels, status, road condition, coverage, confidence, validity, anomaly, quality, FPS, event, latency. |
| `camera_metrics` | `metrics_capture.py` | Event/10-second captures: levels, status, OpenCV metrics, PA/CA and inputs, latency breakdown, local snapshot filenames. Image bytes are not stored here. |

---

## 8. Python OpenCV feed service

### 8.1 HTTP endpoints

From `feed-service/server.py`:

| Method | Path | Purpose |
|---|---|---|
| GET | `/feeds` | All feed snapshots plus DB status. |
| GET | `/feeds/<id>` | One feed snapshot. |
| GET | `/feeds/<id>/reading` | Latest payload and setup. |
| GET | `/feeds/<id>/stream?overlay=1|0` | MJPEG stream, clean or annotated. |
| GET | `/feeds/<id>/frame.jpg?overlay=0|1` | One JPEG frame. |
| GET | `/feeds/<id>/setup` | Setup snapshot. |
| PUT | `/feeds/<id>/setup` | Apply ROI/reference-height patch; validates and returns 400 with `problems`. |
| POST | `/feeds/<id>/actions` | Run a worker action; returns 200 with `ok`/`needs_confirm`, 400/409 on invalid/conflicting input. |

### 8.2 Feed configuration

`feed-service/feeds.json` defines:

| Feed | Location | Source | `max_width` | `flood_full_depth_m` |
|---|---|---|---:|---:|
| `mastersons` | Masterson's Avenue | `videos/mastersons.mp4` | 960 | 0.20 |
| `kauswagan` | Kauswagan Highway | `videos/kauswagan.mp4` | 960 | 0.20 |

The current static setup files are not identical: `feed-service/setups/mastersons/flood_config.json` is 960×540 with `ref_height_m = 1.0`, `marker_locked = false`, `virtual_marker = false` (the uncommitted local change; the committed value was `true`), a day reference, and a 6-point flood ROI. `feed-service/setups/kauswagan/flood_config.json` is 960×540 with `ref_height_m = 1.0`, `marker_locked = true`, `virtual_marker = true`, a day reference, and an 11-point flood ROI.

`load_feeds()` accepts `file` and `dahua` source kinds, resolves video/setup paths relative to `feeds.json`, applies `max_width`, `stream_fps`, and `jpeg_quality`, validates `flood_full_depth_m` in `0.02..2.0`, and requires unique feed IDs. The server binds port 8765 before starting workers and Mongo discovery, so a duplicate instance fails rather than sharing an already-bound port.

Dynamic Dahua cameras are discovered from MongoDB every 5 seconds when `stream_config.ipAddress` exists. Feed IDs are `cctv-<sanitized camera _id>`. RTSP URL format:

```text
rtsp://{username}:{password}@{ip}:{rtspPort}/cam/realmonitor?channel={rtspChannel}&subtype={rtspSubtype}
```

Defaults: port 554, channel 1, subtype 0, username `admin`. Worker installation/replacement/removal uses a SHA-256 fingerprint of URL/location/coordinates.

A discovered live-camera setup at `feed-service/setups/cctv-6b0459e61c05487bcf635507/flood_config.json` uses the current modular schema: 960×540, a 7-point flood ROI, a 4-point marker ROI, `ref_height_m = 1.0`, `marker_locked = false`, `virtual_marker = true`, a day virtual reference, and a physical-marker day reference.

### 8.3 Worker behavior

`worker.py`:

- One daemon thread per feed.
- HTTP threads never touch `Monitor` or `Calibration`; commands are queued and applied between frames.
- `LoopingClip` loops files forever using monotonic time, skips at most 1 second behind, and supports pause/step/resume.
- `LiveCameraClip` adapts `floodmon.VideoSource` for RTSP.
- `FeedConfig` holds feed ID, location, source, setup directory, source kind, Mongo document ID, coordinates, width, stream rate, JPEG quality, and full-cover depth.
- `install_stage_timers()` wraps only this feed instance's `det.process` and `kalman.step`, recording `thsv_classification_ms` and `tkalman_ms` without modifying `floodmon`.
- Startup calls `floodmon.config.parse_args()` with `--no-display`, feed setup path, camera ID, and max width; it then loads/scales `Calibration`, creates default ROIs if needed, creates `Monitor`, installs `VirtualFloodMarker`, loads dry references and activates lighting, loads the blanket test switch and remembered marker, and applies `ReferenceGuard`, `CaptureScheduler`, and marker memory.
- Per frame: read/resize, reset frozen detection when deliberately paused, `mon.process(frame, t, measuring=True)`, add virtual-marker fields, add remembered marker colour, FPS/feed/loop/video time/paused/processing/skipped fields, encode clean and annotated JPEGs, publish, and submit Mongo/capture jobs.
- Setup snapshots report frame size, ROIs, reference height, marker mode/lock/virtual flags, references, calibrated state, source kind, capturing state, conversion hint, paused state, marker memory, and blanket test state.
- Loop wrap resets Kalman, status, and virtual marker state and increments `loop_index`.

Actions: `capture_reference`, `virtual_marker`, `virtual_unlock`, `remember_marker`, `save`, `restart`, `pause`, `resume`, `blanket_test`.

Setup validation requires:

- flood ROI at least 3 points,
- marker ROI exactly 4 corners,
- `ref_height_m` in `0.05..5.0`,
- all points inside the frame with ±1 px tolerance,
- no marker/height edits while locked.

### 8.4 Virtual marker and road condition

`virtual_flood_marker.py` exists because the demo clips cut from a dry daytime scene with a composited physical marker to wet/night/rain footage and then flood footage. Canonical `floodmon`'s virtual marker would compare the wet road against the dry reference and read almost the whole gauge as water.

Decision now in force:

- **Live depth is the blanket's top edge on the marker.** The blanket is held up against the ruler from the road; its top edge is converted to metres with the marker homography, so raising it raises the level and lowering it lowers the level.
- **A flat blanket has no depth.** Lying on the floor it makes the road FLOODED at 0.00 m; a blanket on the marker also makes the road FLOODED. Live feeds have no coverage-to-depth fallback.
- **Demo clips keep depth = flood-water share x full-cover depth.**
- Physical marker GREEN/YELLOW/RED band memory remains authoritative for status reporting.
- Live blue-blanket detection is limited to Dahua/live sources; demo clips use flood-colour evidence and a 15-second upper-quartile window.

Key implementation details:

- The wrapper monkey-patches this feed's detector instance (`_objects`, `process`, `note_result`) and preserves marker obstruction signals for Kalman.
- Brown flood hue 15–70°, chroma ≥ 3.5; olive/dark-green 70–170°, chroma ≥ 3.5 by day and ≥ 7 at night.
- Blue blanket HSV H 95–112 with either S ≥ 55, V ≥ 150 (light-blue blanket) or S ≥ 80, V ≥ 60 (darker woven blanket).
- Blanket on the marker: rows where ≥ 15 % of the rectified marker width is blue; gaps ≤ 5 cm are bridged, runs < 3 cm ignored, and the top of the lowest run is the level (0.5 s median).
- Minimum connected sheet: 2 % of ROI.
- Demo flood on/off 35 %/15 %, confirmation 1 s, smoothing 15 s, upper-quartile share.
- Live flood uses `flood_min_coverage` (default 10 %), confirmation 0.5 s, 1 s median smoothing.
- Demo road-condition changes can lag cuts by 2–7 s.
- Marker ROI scales documented in `feed-service/README.md`: `mastersons` 24 px/m (4.2 cm/px), `kauswagan` 36 px/m (2.8 cm/px).
- `level_source` is `flood_roi` or `marker`; `method` may be overridden to `flood_roi` to activate Kalman direct measurement.

### 8.5 Marker memory and blanket test switch

`marker_memory.py`:

- Saves `marker_memory.json` and `marker_memory.png`.
- Learns GREEN/YELLOW/RED boundaries, mean band colours, photo, ROI, reference height, px/m, cm/px, source, timestamp.
- `FLIP_UPSIDE_DOWN = True`; upside-down composited markers are remembered as seen but measured right way up.
- `RememberedStatus` replaces fixed 0.30/0.50 m bands with learned physical bands while keeping 2 cm hysteresis.
- Memory invalidates when marker ROI or reference height changes.

`worker.py` keeps the live blanket test switch in `setups/<id>/blanket_test.json` (`{"enabled": true|false}`); a missing or unreadable file means off.

### 8.6 Mongo sink and metrics capture

`mongo_sink.py`:

- Background thread; one camera update plus one reading per second and immediate extra event writes.
- Static feed IDs are `feed-<id>`; dynamic Dahua feeds update existing camera documents and never recreate deleted documents.
- `EventTracker` detects status changes, obstruction, held data, lighting changes, and road-condition changes.
- `SAFE` is mapped to dashboard `NORMAL`.

`metrics_capture.py`:

- Captures on events and every 10 video seconds by default, only while calibrated and measuring.
- Writes clean JPG, processed JPG, JSON, and `summary.csv` under `feed-service/captures/<feed id>/`.
- Writes `camera_metrics` documents with local filenames, not image bytes.
- Latency keys: `tcapture_ms`, `tprocessing_ms`, `thsv_classification_ms`, `tkalman_ms`, `tsnapshot_ms`, `tdb_write_ms`, `tsync_ms`, `troute_ms`, `Tresponse_ms`.
- Accuracy follows `cameraTest.py`: `max(0, 1 - |measured - truth|)`. With no ground truth, the self-referenced PA is always 1.0; CA compares level fraction to coverage and is intentionally low for flood-ROI depth.

Example generated captures demonstrate both level sources:

- Physical-marker capture `feed-service/captures/mastersons/mastersons_20261127T025016212112Z.json`: `level_source = marker`, `road_condition = FLOODED`, `water_level_m = 0.645`, `status = DANGER`, `flood_coverage_pct = 84.5`, `flood_water_pct = 54.9`, `resolution_cm_per_px = 4.17`, `fps = 6.9`.
- Virtual/live capture `feed-service/captures/web test/cctv-6b0459e61c05487bcf635507_20261123T200826163974Z.json`: `marker_mode = virtual`, `level_source = flood_roi`, `water_level_m = 0.65`, `status = DANGER`, `flood_coverage_pct = 27.9`, `road_change_pct = 76.4`, `resolution_cm_per_px = 0.61`.

`feed-service/captures/mastersons/summary.csv` columns cover camera/time/event fields, level/status/coverage/confidence/validity, all latency fields, PA/CA, snapshot file, processed image path, and `db_written`.

---

## 9. Canonical `floodmon` computer-vision engine

### 9.1 Package

`OpenCV-FloodMonitoring-main/floodmon` version 2.0.0. Requirements pin `opencv-python==4.13.0.92` and `numpy==2.5.0`; OpenCV ≥ 4.7 is needed for `cv2.aruco.ArucoDetector`. The README reports testing with Python 3.14, OpenCV 4.13, NumPy 2.5. `SPEC.md` mentions Python 3.13, which is a documentation discrepancy.

`FloodMonitoring.py` defaults to `CAMERA_MODE = "laptop"`, laptop index 0, Iriun index 1, Dahua host `192.168.1.108`, port 554, channel 1, subtype 0, HFOV 70°, and an empty password that can be supplied through `DAHUA_PASSWORD`. The canonical README describes `--json` output as “the future website format.” `OpenCV-FloodMonitoring-main/NOTES.md` reports that the modular split produced identical readings over **2,700 synthetic frames**.

### 9.2 Module responsibilities

| Module | Responsibility |
|---|---|
| `config.py` | All CLI defaults: detection thresholds, Kalman parameters, timing, reference adaptation, output settings. |
| `bands.py` | SAFE/ALERT/DANGER bands, `StatusTracker` with 2 cm downward hysteresis, above-range margin. |
| `geometry.py` | Homography-based marker geometry; `RECT_PPM = 400`, `RECT_W = 48`, 1 row = 2.5 mm, `cm_per_px_at()` reports honest image precision instead of overstating field accuracy. |
| `calibration.py` | ROIs, reference height, dry references, virtual/lock flags, lens/tag config, setup validation and scaling. `order_quad()` returns `[bottom-left, bottom-right, top-right, top-left]`. |
| `quality.py` | Lighting classification, robust photometric mapping, shake/noise/haze detection, temporal averaging, `GOOD/FAIR/POOR`; `enhance_for_display()` affects display only. |
| `detector.py` | Water evidence, MOG2 object removal, coverage, scan/step waterline estimation, confidence and reliability. |
| `kalman.py` | 1-D constant-velocity filter with gating, hold, adaptive process noise, relock, rate clamp. |
| `pipeline.py` | `Monitor.process()` order: lens, tags, detection, Kalman, status, payload. |
| `modes.py` | Virtual marker lock/convert/unlock. `ReferenceGuard` refuses dry-reference capture when quality has a reason, flood coverage ≥ 0.05, raw level ≥ 0.02 m, or motion occurred in the last 2 s; a second `b` within 5 s overrides. |
| `video.py` | Camera settings, Dahua RTSP URL, password masking, recording-derived time, live reconnect/backoff. Live sources use a background reader with newest-frame selection; files are read sequentially. `build_source()` precedence is `--device`, `--source`, `--dahua-ip`, `--camera`, then `cam.mode`. |
| `lens.py` | Checkerboard lens calibration and undistortion remaps with `alpha=0`; requires at least 5 views, recommends 15–25. |
| `tags.py` | ArUco detection with `CORNER_REFINE_SUBPIX`, plane-to-image homography, smoothed similarity alignment (`max_err_px 1.5`, `min_move_px 0.5`, `smooth 5`); warns when visible tags span less than `0.3 × ref_height_m`. |
| `recorder.py` | 10-minute MP4 segments plus `.mp4.json` and `.frames.csv`; raw frames saved after downscaling but before lens correction. |
| `feed.py` | Canonical reading/offline payload, terminal feed, CSV columns, settings sidecar with git commit and Python/OpenCV/NumPy versions. |
| `app.py` | CLI parsing, setup interaction, overlays, keyboard controls. |
| `ui.py` | `SetupEditor`, label collision handling, virtual marker drawing, overlay drawing. |
| `synthetic.py` | Synthetic pinhole flood scene: wall top 2.4 m, road slope 0.02, presets `physical`/`virtual`/`tags`/`quick`, optional gauge, tags, car, shake, lighting drift, and noise. |
| `evaluation.py` | MAE/RMSE/bias/P95, status accuracy, confusion matrix, warning delay, valid-data share. |

### 9.3 Bands

| Level | Status (OpenCV) | Dashboard status | Colour |
|---|---|---|---|
| 0.00–0.30 m | SAFE | NORMAL | GREEN |
| 0.30–0.50 m | ALERT | ALERT | YELLOW |
| 0.50–1.00 m | DANGER | DANGER | RED |

`classify_level()` uses `< 0.30` and `< 0.50`; `is_above_range()` uses a 5 mm margin. `StatusTracker` applies hysteresis only on downward transitions.

### 9.4 Detection pipeline

1. Assess quality and stabilize. `QualityMonitor` phase-correlates edge maps on static scenes to detect shake/movement, estimates noise over up to 45 frames, and uses robust photometric mapping (`current ≈ gain × reference + offset`) with a gain search of `0.25..4.0`, up to 57 samples, and default tolerance `6`. `GOOD`, `FAIR`, and `POOR` modes feed confidence and Kalman reliability.
2. Temporally average the crop; noisy scenes use more frames (clamped 1–12).
3. Build per-pixel water evidence:
   - CIE-Lab distance to dry reference after robust photometric mapping,
   - local normalized cross-correlation texture evidence,
   - HSV murky/brown fallback when no reference exists,
   - colour evidence down-weighted in IR, haze, smoke, or with mismatched references.
4. Smooth evidence temporally.
5. MOG2 removes moving objects (`history=300`, `varThreshold=32`, no shadows); first 10 frames ignored.
6. Flood coverage uses probability ≥ 0.5, morphology, invalid/moving-pixel removal. `flood_detected` when coverage ≥ `flood_min_cov` or raw level ≥ 0.03 m.
7. Marker ROI is rectified and scanned upward (`_scan_level`) or step-fitted against the dry reference (`_step_level`).
8. Confidence, obstruction, reliability, and perspective info are computed.

Hard failures:

- `no video signal or lens covered`
- `video is frozen (camera / network problem)`
- `camera moved - re-check the ROIs`
- `image over-exposed (no detail)`
- `dense smoke / fog (no detail)`

These make measurements unreliable and cause Kalman holds.

### 9.5 Kalman filtering

State is `[water_level, rise_rate]`. Measurement noise `r = meas_std²`; process noise `q = accel_std²`. With defaults `meas_std 0.015`, `accel_std 0.002`, `gate_sigma 3`, `min_jump 0.06`, `motion_thresh 0.25`, `hold_s 120`, `persist_s 10`, the filter:

- holds on unreliable measurements,
- adapts process noise for consistently biased residuals,
- rejects motion obstruction and innovation spikes,
- relocks on consistent changes,
- clamps output to `0..1.1 × 1.0 m`.

`direct_measurement=True` bypasses long relock behavior and directly tracks flood-ROI levels with a clamped rate. The canonical detector sets `Measurement.method` to `"scan"` or `"step"`, not `"flood_roi"`. `pipeline.py` enables the direct path only when `source_kind == "dahua"` and `meas.method == "flood_roi"`; the feed wrapper deliberately injects `method = "flood_roi"` for that live path. Static demo clips therefore do not use this Kalman direct-measurement branch.

### 9.6 Key defaults

| Area | Defaults |
|---|---|
| Source | `offline-s 5.0`; optional `--device`, `--source`, `--loop`, `--fast`, `--file-start`. |
| Calibration | `--tag-max-err 1.5` px. |
| Detection | `method auto`, `diff-thresh 22.0`, `row-fraction 0.55`, `gap-m 0.06`, `mask-smooth 0.5`, `min-object-area 0.003`, `flood-min-coverage 0.10`. |
| Water colour | HSV low `[5,40,40]`, high `[35,255,230]`. |
| Water-line | `step-strength 6.0`, `step-min-rows-m 0.03`, `unknown-row-frac 0.3`. |
| Quality | `night-brightness 55`, `frozen-s 2`, `moved-frac 0.05`, `moved-s 3`, `shake-px 1.5`. |
| References | `capture-frames 15`, `wet-level 0.02`, `wet-coverage 0.05`, `dry-coverage 0.03`, `trusted-dry-s 120`, `ref-adapt 0.002`, `ref-adapt-every 15`. |
| Kalman | `meas-std 0.015`, `accel-std 0.002`, `gate-sigma 3`, `min-jump 0.06`, `motion-thresh 0.25`, `hold-s 120`, `persist-s 10`, `max-rate 0.05`, `relock-support 0.05`, `hold-extrapolate-s 10`. |
| Output | `print-interval 1 s`, `csv-flush-s 1 s`, `record-minutes 10`, `max-width 960`. |

### 9.7 Interactive controls

`f`: flood ROI; `m`: marker ROI; `g`: ArUco fit; `x`/`Shift+X`: virtual marker lock/unlock; `[`/`]` and `,`/`.`: reference height; drag handles/regions; right-click flood edge/vertex; `b`: dry reference with 5 s override; `e`: enhancement; `w`: water overlay; `v`: mask debug; `s`: save; `p`: pause; `q`/`ESC`: quit.

### 9.8 Synthetic/evaluation tooling

`floodmon/synthetic.py` projects wall/road planes with presets `physical`, `virtual`, `tags`, `quick`, optional painted gauge, ArUco tags, passing car, camera shake, lighting drift, and noise. Synthetic accuracy is explicitly not field accuracy.

`floodmon/evaluation.py` aligns CSV readings to ground truth by `t_s`, interpolates tape measurements, and reports MAE, RMSE, bias, P95, max, per-band stats, status accuracy, confusion matrix, warning delay for `0.30`/`0.50 m` crossings, valid-data share, and car/shake errors. `tools/make_synthetic_video.py` writes `scene.mp4`, `ground_truth.csv`, `reference_dry_day.png`, `flood_config.json`, and `scene.json`; `tools/calibrate_lens.py`, `tools/make_aruco_tags.py`, and `tools/evaluate.py` cover lens calibration, tag/layout generation, and evaluation reports.

---

## 10. Payloads, schemas, and status semantics

### 10.1 Frontend `Camera` object

```ts
{
  id: string;
  location: string;
  coordinates: { lat: number; lng: number };
  waterLevel: number;
  floodStatus: "NORMAL" | "ALERT" | "DANGER";
  timestamp: string;
  snapshotUrl: string;
  roiConfig: {
    x: number; y: number; width: number; height: number;
    vertices?: { x: number; y: number }[];
  };
  hsvThresholds: { h_min; h_max; s_min; s_max; v_min; v_max };
  streamConfig?: StreamConfig;
  feed?: FeedInfo;
}
```

### 10.2 Frontend `User` object

```ts
{
  id: string;
  name: string;
  email: string;
  role: "admin" | "authority" | "viewer";
  avatarUrl?: string;
  addedAt: string;
}
```

### 10.3 Canonical OpenCV reading payload

Core fields from `floodmon/feed.py`:

- Identity/time: `camera_id`, `timestamp`, `t_s`, `source`, `fps`.
- Setup: `calibrated`, `marker_mode`, `virtual_marker`, `marker_locked`, `ref_height_m`.
- Quality: `image_quality` with score, mode, lighting, conditions, problem, noise, frames averaged, active reference, mismatch.
- Measurement: `data_valid`, `data_held_s`, `water_level_m`, `raw_level_m`, `rate_m_per_min`, `status`, `status_color`, `status_hex`, `above_range`, `range_max_m`, `resolution_cm_per_px`, `flood_detected`, `flood_coverage_pct`, `anomaly`, `anomaly_reason`, `obstruction_at_marker`, `motion_ratio`, `confidence`, `method`, `perspective`.
- `extra` is merged last and carries feed-service fields.

Offline payload: `status = CAMERA_OFFLINE`, `data_valid = False`, `offline_s`, `last_water_level_m`, `anomaly = True`, `anomaly_reason = "no video from the camera for N s"`.

### 10.4 Feed-service payload additions

`road_condition`, `level_source`, `flood_water_pct`, `road_change_pct`, `full_cover_depth_m`, `blanket_marker_level_m`, `marker_color`, `feed_id`, `loop_index`, `video_t_s`, `paused`, `processing_ms`, `frames_skipped`.

Current `/feeds` and reading payloads include `blanket_marker_level_m` (the blanket's top edge on the marker, 0 when it is not on the marker); `full_cover_depth_m` is null on live feeds.

### 10.5 Status mapping

| Source status | Frontend/mongo display |
|---|---|
| SAFE | NORMAL |
| NORMAL | NORMAL |
| ALERT | ALERT |
| DANGER | DANGER |
| NOT_CALIBRATED | `SETUP NEEDED` in `FeedMetrics` |
| CAMERA_OFFLINE | currently no explicit card-level warning — DEF-008 |

OpenCV `StatusTracker` uses 2 cm downward hysteresis; dashboard `statusFromLevel()` uses 0.30/0.50 m thresholds when a trusted status is not present.

---

## 11. Fresh automated verification

### 11.1 Feed-service suite

Command:

```powershell
npm run test:feeds
```

Result:

```text
Ran 46 tests in 75.712s
OK
```

Coverage includes:

- setup validation and locked marker edits,
- live virtual flood and road-condition behavior,
- blue-blanket detection only on live feeds,
- blanket height read on the marker (raising/lowering, folds, stray blue above the hands, one-frame dropouts),
- a flat blanket reads 0 m whatever its floor area, blanket test switch persistence,
- Dahua RTSP construction and open/first-frame timeout handling,
- reference capture hold and reset behavior,
- obstruction preservation for Kalman,
- marker learning including upside-down markers,
- Mongo document mapping, event handling, status mapping, and upsert semantics,
- worker measuring/streaming/loops/pause/restart/missing video/commands,
- metrics accuracy formula, scheduler, recorder, event/interval triggers,
- HTTP endpoints (including expected 400/409 paths).

The only warning shown in the suite is a Python `ResourceWarning` from temporary files during expected HTTP 400/409 tests.

### 11.2 OpenCV core suite

Command (from `OpenCV-FloodMonitoring-main`):

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Result:

```text
Ran 25 tests in 35.656s
OK
```

Covered tests include bands/hysteresis, geometry/resolution, setup validation/roundtrip/scaling, Kalman rise/spike/parked-car/fast-rise/hold, robust photometric mapping with 45 % flooded pixels, ArUco fit/realignment, lens calibration, evaluation metrics, CSV flushing, synthetic end-to-end pipeline, distorted-lens pipeline, offline payload, Dahua URL construction, and password masking.

### 11.3 Build

`npm run build` exited 0. Vite transformed **2,633 modules** and produced client/server assets under `dist/`.

### 11.4 Lint

Full `npm run lint` exited 1.

| Metric | Count |
|---|---:|
| Files with messages | 88 |
| Errors | 8,195 |
| Warnings | 11 |
| `prettier/prettier` errors | 8,195 |
| `react-refresh/only-export-components` warnings | 6 |
| `react-hooks/exhaustive-deps` warnings | 1 |
| Unused eslint-disable directives | 4 |

The errors are dominated by `Delete ␍` CRLF formatting differences; they are not semantic code errors. A non-format ESLint run on changed TypeScript/TSX files exited 0 with 11 warnings only:

- `CameraMap.tsx:57` — ref cleanup warning for `markersRef.current`.
- Six UI files (`badge`, `button`, `form`, `navigation-menu`, `sidebar`, `toggle`) — fast-refresh export warnings.
- `db.server.ts:25,27` — unused eslint-disable directives.
- `firebase.js:27,32` — unused eslint-disable directives.

### 11.5 TypeScript

`npx tsc --noEmit` exited 2 with 13 errors:

- 11 errors are TS7016/TS7006 from `.jsx` modules without declarations or implicit `any` (`AuthContext.jsx`, `Login.jsx`, `PrivateRoute.jsx`, `ProfilePage.jsx`, `AppShell.tsx` parameter `p`).
- 2 errors are TS2345 at `src/server.ts:142` and `:175`: `Buffer<ArrayBufferLike>` is not assignable to `BodyInit | null | undefined`.

### 11.6 Documentation/test-count drift

| Source | Stated feed-test count | Current truth |
|---|---:|---:|
| `LOGS.md` 11/10/2026 | 13 | historical |
| `LOGS.md` 11/16/2026 | 17 | historical |
| `LOGS.md` 11/17/2026 | 18 | historical |
| `RUN_PROJECT_MANUAL.md` | 25 | stale |
| Fresh run | 46 | current |

---

## 12. User acceptance testing — complete results

### 12.1 UAT environment and method

| Item | Detail |
|---|---|
| Web app | Vite dev server at `http://localhost:8080`. |
| Feed service | `http://127.0.0.1:8765`: `/feeds`, `/reading`, `/setup`, `/actions`, MJPEG, `/frame.jpg*`. |
| Database | Live MongoDB; ten-minute history endpoint verified. |
| Browser | Playwright Chrome headless, desktop **1440×900**, mobile **390×844** with touch. |
| Auth method | No real Google sign-in. Dev state seeded via `localStorage.setItem("floodsight-state-v1", …)` with `dev-admin`/`dev-viewer` users. |
| Edge method | Controlled `page.route` injection, aborted requests, direct API requests. |
| Status semantics | Pass = expected observed; Fail = deviation with defect ID; Blocked = not executable; N/A = not applicable. |
| Scripts | `_uat_browser_run.mjs` (base), `_uat_fix.mjs`, `_uat_fix2.mjs`, `_uat_final_cases.mjs` (final overrides). |
| Workbook builder | `_build_uat_sample.py`; date hard-coded to 2026-11-25. |

### 12.2 Headline counts

| Artifact | Total | Pass | Fail | Blocked | N/A | Rate |
|---|---:|---:|---:|---:|---:|---|
| Executed workbook | 49 | 39 | 5 | 4 | 1 | 80.12820512820512 % Progress (unweighted module mean); 79.59 % case-weighted; 81.25 % excluding N/A. |
| Raw JSON | 53 | 43 | 5 | 4 | 1 | 81.13 %; excluding N/A 82.69 %. |
| Chapter 4 LaTeX | 49 | 39 | 5 | 4 | 1 | Matches workbook. |

The workbook Progress formula is `=AVERAGE(F3:F15) * 100`, i.e. the unweighted mean of the 13 module pass percentages. Report 80.13 % only with that explanation.

### 12.3 Module summary

| Module | Total | Pass | Fail | Blocked | Pass % (workbook) |
|---|---:|---:|---:|---:|---:|
| UC-01 Log in to the system | 4 | 1 | 1 | 2 | 25.00 % |
| UC-02 Configure camera set ups | 3 | 3 | 0 | 0 | 100.00 % |
| UC-03 View processed CCTV snapshots | 4 | 3 | 1 | 0 | 75.00 % |
| UC-04 Access dashboard — multiple CCTV data | 3 | 2 | 1 | 0 | 66.67 % |
| UC-05 Monitor near real-time flood updates | 3 | 3 | 0 | 0 | 100.00 % |
| UC-06 View map-based CCTV overview | 3 | 2 | 1 | 0 | 66.67 % |
| UC-07 Manage user access | 4 | 3 | 0 | 0 | 75.00 % (plus 1 N/A) |
| UC-08 View account profile and sign out | 3 | 3 | 0 | 0 | 100.00 % |
| UC-09 Enforce role-based access control | 4 | 2 | 1 | 1 | 50.00 % |
| UC-10 View live OpenCV feed, metrics and trend | 6 | 5 | 0 | 1 | 83.33 % |
| UC-11 Respond to a flood notification | 4 | 4 | 0 | 0 | 100.00 % |
| UC-12 Calibrate an OpenCV feed camera | 5 | 5 | 0 | 0 | 100.00 % |
| UC-13 Use the dashboard on a mobile viewport | 3 | 3 | 0 | 0 | 100.00 % |
| **Total** | **49** | **39** | **5** | **4** | **80.1282 %** |

### 12.4 Executed workbook cases — all 49

Evidence paths below are relative to the repository root. “—” means no screenshot was recorded.

#### UC-01 — Login

| ID | Scenario | Status | Observed | Defect | Evidence |
|---|---|---|---|---|---|
| LOG-UAT-01 | Real Google sign-in with a valid test account | Blocked | No test Google credentials; authenticated screens used dev-session fallback. | — | — |
| LOG-UAT-02 | Unregistered Google account rejected | Blocked | No second live Google account available. | — | — |
| LOG-UAT-03 | Unauthenticated user redirected from protected URL | Pass | Opening `/` resolved to `/login`; Google sign-in button visible. | — | `uat_evidence/01_login_redirect.png` |
| LOG-UAT-04 | Sign-in popup closed without account selection | Fail | Popup opened, but button stayed “Signing in…” for more than 7 s with no user-facing error. | DEF-001 | `uat_evidence/03_login_error_message.png` |

#### UC-02 — Camera configuration

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| CAM-UAT-01 | Admin saves a camera configuration update | Pass | Config page rendered at `/config`; location/ROI controls present. | `uat_evidence/15_camera_config.png` |
| CAM-UAT-02 | ROI values generated by drag selection | Pass | Filter narrowed cameras; numbered picker and ROI drag editor present. | `uat_evidence/16_config_filter_roi.png` |
| CAM-UAT-03 | Out-of-range ROI rejected | Pass | `PUT` returned HTTP 400: `flood_roi: every point must lie inside the 960x540 frame`. | — |

#### UC-03 — Processed snapshots

| ID | Scenario | Status | Observed | Defect | Evidence |
|---|---|---|---|---|---|
| SNA-UAT-01 | Latest processed snapshot metadata renders | Pass | 6 image cards; summary `CAMERAS 6 NORMAL 2 ALERT 0 DANGER 4`; OpenCV card `NORMAL OPENCV 14 cm Masterson's Avenue`. | — | `uat_evidence/05_dashboard_cards.png` |
| SNA-UAT-02 | Enlarged detail metadata | Pass | Detail panel opened; water level and timestamp visible; location keyword false in captured text. | — | `uat_evidence/07_detail_panel.png` |
| SNA-UAT-03 | Missing snapshot handled gracefully | Fail | 3 broken images after snapshot requests blocked; no placeholder text. | DEF-007 | `uat_evidence/30_snapshot_missing.png` |
| SNA-UAT-04 | Snapshot timestamp advances | Pass | Live cards refreshed from MongoDB and timestamps advanced. | — | — |

#### UC-04 — Multi-camera dashboard

| ID | Scenario | Status | Observed | Defect | Evidence |
|---|---|---|---|---|---|
| DSL-UAT-01 | All active feeds in one view | Pass | 6 camera cards in scrollable carousel. | — | `uat_evidence/06_camera_carousel.png` |
| DSL-UAT-02 | Summary counts agree with cards | Pass | `NORMAL 2 ALERT 0 DANGER 4` matched card statuses. | — | — |
| DSL-UAT-03 | Offline camera warning | Fail | Injected offline feed still rendered as a normal card; no connectivity warning. | DEF-008 | `uat_evidence/31_offline_camera.png` |

#### UC-05 — Near real-time updates

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| LIV-UAT-01 | Dashboard refreshes without reload | Pass | `GET /api/cameras` returned 200/5,087 bytes; polling consumed it. | — |
| LIV-UAT-02 | NORMAL → ALERT → DANGER transitions | Pass | Controlled injection produced ALERT/DANGER badges and notification text `Masterson's Avenue DANGER 68 cm`. | `uat_evidence/28_status_transitions.png` |
| LIV-UAT-03 | MongoDB connection loss reported | Pass | After blocking `/api/cameras`, dashboard showed “MongoDB connection failed” while old cards remained visible. | `uat_evidence/27_mongodb_error.png` |

#### UC-06 — Map overview

| ID | Scenario | Status | Observed | Defect | Evidence |
|---|---|---|---|---|---|
| MAP-UAT-01 | Colour-coded pins | Pass | 6 Leaflet pins rendered. | — | `uat_evidence/13_map_view.png` |
| MAP-UAT-02 | Pin popup details | Pass | Popup showed `NORMAL · 0 cm 4:31:19 PM` and Leaflet attribution. | — | `uat_evidence/14_map_pin_popup.png` |
| MAP-UAT-03 | Cameras without coordinates excluded | Fail | 6 pins still rendered after coordinates set to null; defaults were applied. | DEF-009 | `uat_evidence/32_map_missing_coordinates.png` |

#### UC-07 — User access

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| USR-UAT-01 | Admin adds user | Pass | `uat731766@dev.local` added and row visible. | `uat_evidence/17_user_access_add.png` |
| USR-UAT-02 | Admin updates role | Pass | `uatrole903359@dev.local` changed to Authority; row text present. | — |
| USR-UAT-03 | Self-removal prevented | N/A | Seeded dev admin has no remove control. | — |
| USR-UAT-04 | Admin removes another user | Pass | `uatrole903359@dev.local` removed; row absent. | — |

#### UC-08 — Profile

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| PRF-UAT-01 | Reviews account information | Pass | Dashboard header rendered; admin navigation and identity visible. Remark: dev-session fallback; Google photo unavailable. | `uat_evidence/04_dashboard_admin.png` |
| PRF-UAT-02 | Signs out | Pass | Profile page showed `DU Dev User dev-admin@dev.local Admin Back to dashboard Sign out`. | `uat_evidence/19_profile.png` |
| PRF-UAT-03 | Displayed role matches stored role | Pass | Profile displayed `ADMIN`; viewer session showed no admin navigation. | `uat_evidence/19_profile_role.png` |

#### UC-09 — Access control

| ID | Scenario | Status | Observed | Defect | Evidence |
|---|---|---|---|---|---|
| ACL-UAT-01 | Non-admin denied `/config` and `/users` | Blocked | Direct `/config` resolved to `/config` but stayed blank; login and admin form not rendered in headless context. | — | — |
| ACL-UAT-02 | Dedicated admin email resolves to Admin role | Pass | Observed viewer dashboard with admin navigation hidden; **scenario label mismatch**. | — | `uat_evidence/21_viewer_dashboard.png` |
| ACL-UAT-03 | Role change takes effect | Pass | Viewer direct `/config` resolved to `/`; **scenario label mismatch**. | — | `uat_evidence/22_viewer_config_denied.png` |
| ACL-UAT-04 | Backend rejects non-admin API changes | Fail | Feed setup PUT/POST and camera PATCH reachable without server-side role check. | DEF-004 | — |

#### UC-10 — Live OpenCV feed

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| FED-UAT-01 | Feed card and live stream | Pass | `/feeds` returned 200 with `mastersons`, `kauswagan`, `cctv-6b0459e61c05487bcf635507`; MJPEG played in detail panel. | `uat_evidence/07_detail_panel.png` |
| FED-UAT-02 | Overlay toggle changes display only | Pass | `aria-checked` true → false; measuring continued. | `uat_evidence/08_overlay_toggle.png` |
| FED-UAT-03 | Live metrics | Pass | `OPENCV METRICS`, `WATER LEVEL 11 cm`, coordinates, coverage/confidence/fps/quality visible. | `uat_evidence/09_feed_metrics.png` |
| FED-UAT-04 | Ten-minute trend | Pass | Trend rendered from MongoDB; readings API returned 59 KB history. | `uat_evidence/10_water_level_trend.png` |
| FED-UAT-05 | Missing clip placeholder | Pass | `/reading` returned 200, state `running`, level `n/a`; verified by feed state rather than removing a clip. | — |
| FED-UAT-06 | POOR-quality flood hold | Blocked | Not reproduced in short run; issue documented in `LOGS.md` 11/16/2026. | — |

#### UC-11 — Notifications

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| NOT-UAT-01 | Sidebar lists by severity | Pass | 12 notification rows rendered. | `uat_evidence/11_notification_sidebar.png` |
| NOT-UAT-02 | Notification locates camera on map | Pass | Navigated to `/map-view?camera=6ac1d7b4b91b22d73603b1e3`; popup/details visible. | `uat_evidence/12_notification_to_map.png` |
| NOT-UAT-03 | Sidebar collapses on narrow screen | Pass | Mobile bell opened notification sheet. | `uat_evidence/23_mobile_dashboard.png` |
| NOT-UAT-04 | New status event creates/updates notification | Pass | Injected ALERT and DANGER groups appeared. | `uat_evidence/29_notification_status_change.png` |

#### UC-12 — Feed calibration

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| CAL-UAT-01 | Flood ROI polygon applied | Pass | `GET setup` 200; flood ROI 6 points, marker ROI 4, ref height 1. | — |
| CAL-UAT-02 | Dry reference on paused frame | Pass | `POST pause`/`resume` 200; controls present. Dry capture not re-executed to avoid changing setup. | — |
| CAL-UAT-03 | Virtual marker lock/convert/unlock | Pass | `POST virtual_marker` and `virtual_unlock` 200 on `mastersons`. | — |
| CAL-UAT-04 | Setup persists after restart/reload | Pass | `POST save`/`restart` 200; feed state after restart 200. | — |
| CAL-UAT-05 | Invalid setup rejected | Pass | `PUT ref_height_m=-5` → 400 with `must be a number between 0.05 and 5 m`. | — |

#### UC-13 — Mobile

| ID | Scenario | Status | Observed | Evidence |
|---|---|---|---|---|
| MOB-UAT-01 | Dashboard/notification sidebar usable on mobile | Pass | Bell opened sheet; camera rows visible. | `uat_evidence/23_mobile_dashboard.png` |
| MOB-UAT-02 | Map View usable on mobile | Pass | 6 pins rendered at mobile viewport. | `uat_evidence/24_mobile_map.png` |
| MOB-UAT-03 | Camera picker readable on small phone | Pass | Config rendered at 390 px; picker/editor reachable. | `uat_evidence/25_mobile_config.png` |

### 12.5 JSON-only supplementary cases

These 4 exist in `uat_run_results.json` but not in the 49-case workbook. They are Pass and explain the 43 vs 39 difference.

| ID | Observed | Evidence |
|---|---|---|
| `FED-UAT-04b` | `/readings?minutes=10` returned 59,491 bytes. | — |
| `CAM-UAT-04` | Viewer session had no admin config form. | — |
| `ACL-UAT-04b` | Stored role was `authority` after change. | — |
| `PRF-UAT-04` | Sign-out redirected to `/login`. | `uat_evidence/20_after_signout.png` |

### 12.6 Defects

| Defect | Case | Severity effect | Observed | Required fix |
|---|---|---|---|---|
| DEF-001 | LOG-UAT-04 | Login UX | Popup close left button in “Signing in…” state >7 s, no error message. | Handle popup-closed/auth errors and show user-facing fallback. |
| DEF-004 | ACL-UAT-04 | Security | No server-side role check on feed setup/actions or camera `PATCH`. | Verify Firebase ID token and role on every mutating API route. |
| DEF-007 | SNA-UAT-03 | UX | Broken image icons instead of placeholder. | Add explicit snapshot fallback/placeholder. |
| DEF-008 | DSL-UAT-03 | UX | Offline feed rendered as normal. | Show card/detail warning when feed reports offline/unreachable. |
| DEF-009 | MAP-UAT-03 | Data correctness | Null coordinates defaulted to CDO centre instead of excluding camera. | Skip cameras with missing/invalid coordinates. |

Template-only defects from `_build_uat_sample.py` — DEF-002 (out-of-range ROI accepted), DEF-003 (no sync-error banner), DEF-005 (POOR image-quality hold), DEF-006 (cramped mobile picker) — are **not** executed Fail results. DEF-002/003/006 were overwritten by Pass results; DEF-005 survives only as a documented known issue and FED-UAT-06 is Blocked.

### 12.7 Blocked and N/A follow-ups

| ID | Status | Reason | Follow-up |
|---|---|---|---|
| LOG-UAT-01 | Blocked | No real Google test account. | Manually test in target Firebase project. |
| LOG-UAT-02 | Blocked | No second live Google account. | Manually test unregistered account rejection. |
| ACL-UAT-01 | Blocked | Direct deep link blank in headless context. | Retest in fresh browser session. |
| FED-UAT-06 | Blocked | POOR-quality flood hold not reproduced in short run. | Re-run with flood segment and POOR-quality frames; `test results overall.docx` already documents issue. |
| USR-UAT-03 | N/A | Seeded dev admin has no self-remove control. | Re-run with an account that has the control. |

### 12.8 Console errors

`uat_run_results.json` records exactly two console errors, both identical:

```text
guest: Failed to load resource: the server responded with a status of 404 ()
guest: Failed to load resource: the server responded with a status of 404 ()
```

No admin/viewer console errors are in the final JSON. `LOGS.md` separately records a historical `auth/popup-closed-by-user` error in the VS Code webview.

### 12.9 JSON ↔ workbook reconciliation

- All 49 workbook IDs exist in JSON.
- Statuses agree for all 49 shared IDs.
- Scenario mismatches:
  - `ACL-UAT-02`: workbook says dedicated admin email resolves to Admin; JSON says non-admin denied config/users.
  - `ACL-UAT-03`: workbook says role change takes effect; JSON says dedicated admin email resolves to Admin.
  - `ACL-UAT-01`: workbook scenario is non-admin denial, but actual result describes an unauthenticated guest deep link.
- Many JSON records use their own ID as scenario text; the workbook supplies descriptive labels.
- Some final JSON `actual` strings are more specific than the scripts’ literal templates, indicating manual curation.
- Script lineage: base runner initially blocked several cases; `_uat_final_cases.mjs` converted LIV-02/03, SNA-03, DSL-03, MAP-03, NOT-04, CAL-03/04; `_uat_fix2.mjs` converted USR-02/04 and ACL-04b. FED-UAT-06 was deliberately kept Blocked.

### 12.10 Screenshot evidence inventory

All 30 PNGs in `uat_evidence/` are referenced at least once. Timestamps are 25 November 2026.

| File | Time | Mapped case(s) |
|---|---|---|
| `01_login_redirect.png` | 4:28:59 pm | LOG-UAT-03 |
| `03_login_error_message.png` | 4:34:19 pm | LOG-UAT-04 / DEF-001 |
| `04_dashboard_admin.png` | 4:31:12 pm | PRF-UAT-01 |
| `05_dashboard_cards.png` | 4:31:12 pm | SNA-UAT-01 |
| `06_camera_carousel.png` | 4:31:12 pm | DSL-UAT-01 |
| `07_detail_panel.png` | 4:31:14 pm | SNA-UAT-02 and FED-UAT-01 |
| `08_overlay_toggle.png` | 4:35:13 pm | FED-UAT-02 |
| `09_feed_metrics.png` | 4:35:13 pm | FED-UAT-03 |
| `10_water_level_trend.png` | 4:35:13 pm | FED-UAT-04 |
| `11_notification_sidebar.png` | 4:31:15 pm | NOT-UAT-01 |
| `12_notification_to_map.png` | 4:35:17 pm | NOT-UAT-02 |
| `13_map_view.png` | 4:31:23 pm | MAP-UAT-01 |
| `14_map_pin_popup.png` | 4:31:25 pm | MAP-UAT-02 |
| `15_camera_config.png` | 4:35:26 pm | CAM-UAT-01 |
| `16_config_filter_roi.png` | 4:35:27 pm | CAM-UAT-02 |
| `17_user_access_add.png` | 4:35:33 pm | USR-UAT-01 |
| `19_profile.png` | 4:51:05 pm | PRF-UAT-02 |
| `19_profile_role.png` | 4:51:05 pm | PRF-UAT-03 |
| `20_after_signout.png` | 4:51:09 pm | JSON-only PRF-UAT-04 |
| `21_viewer_dashboard.png` | 4:31:41 pm | ACL-UAT-02 |
| `22_viewer_config_denied.png` | 4:31:45 pm | ACL-UAT-03 |
| `23_mobile_dashboard.png` | 4:31:51 pm | MOB-UAT-01 and NOT-UAT-03 |
| `24_mobile_map.png` | 4:31:55 pm | MOB-UAT-02 |
| `25_mobile_config.png` | 4:31:59 pm | MOB-UAT-03 |
| `27_mongodb_error.png` | 4:51:24 pm | LIV-UAT-03 |
| `28_status_transitions.png` | 4:51:47 pm | LIV-UAT-02 |
| `29_notification_status_change.png` | 4:51:47 pm | NOT-UAT-04 |
| `30_snapshot_missing.png` | 4:51:55 pm | SNA-UAT-03 / DEF-007 |
| `31_offline_camera.png` | 4:52:05 pm | DSL-UAT-03 / DEF-008 |
| `32_map_missing_coordinates.png` | 4:52:12 pm | MAP-UAT-03 / DEF-009 |

Evidence caveats:

- `02_guest_config_redirect.png` and `18_self_remove_warning.png` were attempted by scripts but are absent.
- `19_profile.png` and `19_profile_role.png` are byte-identical.
- `01_login_redirect.png` and `20_after_signout.png` are byte-identical.
- The workbook has 31 screenshot mentions (two reused files); JSON has 32 (adds PRF-UAT-04).

### 12.11 UAT dates and unrelated ISO workbook

| Artifact | Date evidence |
|---|---|
| Executed workbook `Date Tested` | 2026-11-25, hard-coded by `_build_uat_sample.py`. |
| UAT screenshots | 25 Nov 2026, 4:28:59–4:52:12 pm. |
| Final `uat_run_results.json` write | 25 Nov 2026, 4:57:52 pm. |
| Executed workbook write | 25 Nov 2026, 5:14:48 pm. |
| `chapter4_uat_tables.tex` | 26 Nov 2026, 3:50:52 am — newer than its PDF. |
| `test results overall.docx` | Modified 27 Nov 2026, 10:36:57 am; captures dated 23 Nov 2026. |
| `Internal_UAT_ISO-29119-1.xlsx` | Internal `Date Tested` 12 Jan 2026; file modified 25 Nov 2026. |

`Internal_UAT_ISO-29119-1.xlsx` is an unrelated police/officer-monitoring template with 12 sheets and 52 actual rows but summary counts claiming 54. Its modules are Authentication 15, User Management 7, Heatmap 5, Route Suggestion 4, Live Map 5, Attendance 4, Geofencing 4, Crime Record 2, Emergency Alert 2, Facial Recognition 3, Profile Management 3. It reports 84.37229437 % progress and mentions COCPO. It was used only for styling; **its 84.37 % must never be reported as FloodSight UAT**.

---

## 13. `test results overall.docx` — measurement and routing evidence

### 13.1 Artifact profile

- Size: **64,622,340 bytes**.
- Modified: 27 November 2026, 10:36:57 am.
- ZIP entries: 74.
- Embedded media: **62** (`word/media/image1.jpg` … `image62.png`).
- Word tables: 0.
- Non-empty paragraphs: 1,177.
- Contains **no literal PASS/FAIL words** in the body; verdicts are encoded as boolean `checks` in three mobile routing JSON objects.
- Its captures are dated 23 November 2026, two days before the browser UAT. It is a separate measurement scrapbook, not part of the 49-case UAT.

### 13.2 Document structure

1. Lighting-condition images: `Heavy` (8 images), `Medium` (8), stray `\` group (7), `Light` (1).
2. Four OpenCV physical/virtual measurement tests with 12 images:
   - `1st test 5.5cm/0.55m` — internally inconsistent because 5.5 cm = 0.055 m.
   - `2nd test 10cm/0.10m`.
   - `3rd test 12.5/0.125m`.
   - `4th test 15.5cm/0.155m`.
3. `Web opencv test` and `0.00 m` with two images and a full camera-metrics JSON.
4. `Normal Classification and web response` with one JSON object.
5. `Mobile response` with three Android routing JSON objects, interleaved with camera metrics and 13 images.
6. `Actual test` → `Kauswagan in 2min video` with `physical`, `Virtual and dry`, `Flooded vtual` and 5 JSON objects/5 JPEGs.
7. `Masterson` with `physical`, `Virtual dry or no flood` and 6 JSON objects/6 JPEGs.

### 13.3 Web OpenCV camera metrics

All three records are feed `cctv-6b0459e61c05487bcf635507`, location “New Camera”, 23 November 2026, `calibrated: true`, `marker_mode: virtual`, `level_source: flood_roi`, `db_written: true`, `db_collection: camera_metrics`, snapshot 960×540 JPEG, PA 1.0.

| Capture | Time UTC | Status | Level | Coverage | Confidence | Quality | FPS | CA | Response |
|---|---|---|---:|---:|---:|---|---:|---:|---:|
| `...200726341914Z` | 20:07:26 | NORMAL | 0.193 m | 30.9 % | 0.953 | GOOD 0.999, CAMERA-SHAKE | 20.3 | 0.884 | 122.652 ms |
| `...200805421657Z` | 20:08:05 | ALERT | 0.378 m | 32.0 % | 0.955 | GOOD 0.999, CAMERA-SHAKE | 19.2 | 0.942 | 141.767 ms |
| `...200826163974Z` | 20:08:26 | DANGER | 0.650 m | 27.9 % | 0.948 | GOOD 0.998, CAMERA-SHAKE | 17.7 | 0.629 | 119.618 ms |

The third record has event `OBSTRUCTION CLEARED`. Common fields include `flood_detected: true`, `data_valid: true`, road change 73.4–76.4 %, and accuracy method `cameraTest.py compute_accuracy (self-referenced, no ground truth)`.

### 13.4 Kauswagan 2-minute video

Five records, all status NORMAL and `db_written: true`:

| Capture | Event | Level | Raw | Coverage | Confidence | Quality | FPS | CA |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `...162023150876Z` | ROAD DRY | 0.000 m | 0.000 | 0.0 % | 0.690 | GOOD 0.823 | 8.1 | 1.000 |
| `...162049050731Z` | ROAD WET | 0.000 m | 0.000 | 0.0 % | 0.749 | FAIR 0.576, HAZE/SMOKE | 9.3 | 1.000 |
| `...162117603429Z` | ROAD FLOODED | 0.195 m | 0.195 | **97.6 %** | **0.289** | **POOR 0.0, CAMERA-SHAKE / LOW-CONTRAST / GLARE** | 8.7 | 0.219 |
| `...162127665603Z` | interval | 0.192 m | 0.193 | 96.4 % | 0.307 | POOR 0.0, LOW-CONTRAST / GLARE | 8.5 | 0.228 |
| `...162248342237Z` | interval | 0.171 m | 0.171 | 85.4 % | 0.374 | POOR 0.0, LOW-CONTRAST / GLARE | 7.8 | 0.317 |

This is direct documentary evidence of the known Kauswagan POOR-quality issue: a genuinely flooded frame with ~97 % coverage is still classified NORMAL because quality is POOR and confidence is very low. The DOCX does not reproduce the ~1.0 m raw level mentioned in `LOGS.md`, so it is partial evidence only.

Curated `kauswagan results compilation` (19 rows) shows level 0.000–0.195 m, coverage 0–97.6 %, confidence 0.289–0.749, response 136.662–210.616 ms, and status NORMAL in all 19 rows.

### 13.5 Masterson's Avenue

Six records, all status NORMAL:

| Capture | Event | Level | Raw | Coverage | Confidence | Quality | FPS | CA |
|---|---|---:|---:|---:|---:|---|---:|---:|
| `...161630539772Z` | OBSTRUCTION CLEARED, DRY | 0.000 m | 0.000 | 0.0 % | 0.702 | GOOD 0.850, IR-NIGHT / REF-MISMATCH | 18.2 | 1.000 |
| `...161645380682Z` | WET | 0.000 m | 0.000 | 0.0 % | 0.679 | GOOD 0.995, OVEREXPOSED | 9.0 | 1.000 |
| `...161714849648Z` | ROAD FLOODED | 0.094 m | 0.094 | 47.2 % | 0.579 | GOOD 0.626, HAZE/SMOKE | 7.6 | 0.622 |
| `...161724866758Z` | interval | 0.116 m | 0.112 | 55.9 % | 0.696 | GOOD 0.603, HAZE/SMOKE | 7.7 | 0.557 |
| `...161825057090Z` | interval | 0.145 m | 0.151 | 75.3 % | 0.660 | GOOD 0.632, HAZE/SMOKE | 9.6 | 0.392 |
| `...161835189450Z` | interval | 0.153 m | 0.151 | 75.3 % | 0.691 | GOOD 0.608, HAZE/SMOKE | 7.1 | 0.400 |

Curated `masterson results compilation` (18 rows) shows level 0.000–0.153 m, coverage 0–75.3 %, confidence 0.000–0.986, response 138.402–239.724 ms, and status NORMAL in all 18 rows.

### 13.6 Mobile routing responses

Three Android records from `floodsight-backend`, all with:

- `platform: android`, `routeFound: true`, `isReroute: true`,
- destination `8.51251289162964, 124.62283800118956`,
- `illegalDetours: 0`, `nodeSequence: []`, `alertPreferenceCases: 0`, `alertPreferenceSuccesses: 0`,
- `dangerFreeRoute: true`, `alertPreferenceApplicable: false`, `normalChosenWhenBothExist: true`, `allSegmentsLegal: true`,
- all four metric scores 100,
- 9 boolean `checks` per record.

| Mongo `_id` | Time UTC | Origin | Route | Reroute latency | Session totals |
|---|---|---|---|---|---|
| `6b049cff233574576ef17c86` | 20:07:25.832158Z | 8.4602599, 124.6406662 | 7.756 km / 37 min | 4,486 ms; 0.329 ms/feed | 214 requests, 213 reroutes |
| `6b049d25233574576ef17c8d` | 20:08:03.702311Z | 8.4602264, 124.6406537 | 8.685 km / 41 min | 7,356 ms; 0.899 ms/feed | 221 requests, 220 reroutes |
| `6b049d39233574576ef17c8f` | 20:08:23.963676Z | 8.4602359, 124.6406427 | 8.684 km / 41 min | 7,617 ms; 0.750 ms/feed | 223 requests, 222 reroutes |

Timing breakdowns include `dbFetch`, `overpassFetch`, `osrmFetch`, `detourSearch`, `valhallaFetch`, `graphConstruction`, `dijkstra`, `pathGeneration`, `unaccounted`. `pathGeneration` dominates: 4,335.961 ms, 7,231.216 ms, and 7,493.343 ms respectively.

Checks in all three records: **7 true / 2 false**.

- True: `graphConstructionPass`, `dangerAvoidancePass`, `alertPreferencePass`, `legalCompliancePass`, `illegalDetourPass`, `rerouteAccuracyPass`, `multiFeedOverheadPass`.
- False: `pathGenerationPass`, `rerouteLatencyPass`.

These are the only explicit pass/fail-style verdicts in the DOCX.

### 13.7 Raw capture-summary diagnostics

Raw `summary.csv` files under `feed-service/captures/` contain:

| Feed | Rows | Status counts | Notable values |
|---|---:|---|---|
| `cctv-6b0459e61c05487bcf635507` | 480 | 305 NORMAL, 53 ALERT, 122 DANGER | level 0–1.0 m; events include 137 status changes, obstruction and road-condition changes. |
| `kauswagan` | 7,196 | 7,196 NORMAL | level 0–0.197 m; coverage up to 98.5 %; 283 ROAD FLOODED events. |
| `mastersons` | 8,094 | 7,668 NORMAL, 426 DANGER | level 0–1.1 m; 349 ROAD FLOODED, 26 STATUS CHANGED, 24 held-data episodes. |

As noted in §2.3, some aggregate columns in these raw files are corrupted by schema/unit drift, so the curated tables above should be used for reporting.

---

## 14. Defects and known issues

### 14.1 Security and access control

1. **DEF-004 — no server-side admin enforcement.** `/api/feeds/*/setup`, `/api/feeds/*/actions`, and `/api/cameras/:id` `PATCH` are reachable without a token/role check. Admin is UI-only.
2. **Dev-session fallback in `AuthContext.jsx`.** In dev, `floodsight-state-v1` can synthesize an authenticated user. This is documented as a testing aid but must be removed or disabled for deployment.
3. **Hard-coded admin emails.** Two Gmail addresses are privileged in client code; role changes are not authoritative.
4. **Google popup failure in VS Code webview.** `auth/popup-closed-by-user` was observed historically due to COOP/COEP/origin isolation; external browsers worked. DEF-001 remains open because popup-close UX was not fixed.

### 14.2 Detection and measurement

5. **Kauswagan POOR-quality hold.** High coverage can remain NORMAL with confidence 0.289 and POOR quality; documented in both `LOGS.md` and the DOCX.
6. **PA is structurally 1.0.** No ground truth exists; `pixel_detection_accuracy` is self-referenced and must not be presented as field accuracy.
7. **CA is self-referential.** It compares level fraction with coverage, so flood-ROI depth yields low CA even when depth is plausible.
8. **Held data can remain valid after camera movement.** `OpenCV-FloodMonitoring-main/NOTES.md` records that with `--hold-s 120`, a held level may keep `data_valid = true` when the camera moved and no ArUco tags detect it.
9. **The blanket depth needs the blanket on the marker ROI.** A blanket held beside the marker or lying flat reads 0 m. One held in front of the ruler instead of against it reads low, because the camera looks down at the wall.
10. **Live blue-blanket detection is limited to Dahua/live sources.** Demo feeds use different flood-colour evidence and smoothing.
11. **Demo road condition lags cuts by 2–7 s** because of the 15 s upper-quartile window.
12. **Full-cover depth 0.20 m is an estimate** from CDRRMO footage; real cameras need on-site curb/shoulder measurement.

### 14.3 Frontend/UX

13. **DEF-007 — missing snapshot placeholder.**
14. **DEF-008 — no offline-camera warning.**
15. **DEF-009 — default coordinates create pins for cameras without coordinates.**
16. **ACL-UAT-01 deep link blank** in headless browser; needs fresh-session retest.
17. **User Access self-removal control** is absent in the seeded dev admin, making USR-UAT-03 N/A.
18. **Duplicate screenshot evidence** and missing attempted screenshots reduce audit strength.
19. **ACL scenario labels swapped** in JSON vs workbook.
20. **Two console 404s** remain in guest context.

### 14.4 Engineering hygiene

21. **Full lint fails** with 8,195 CRLF-format errors.
22. **`tsc --noEmit` fails** with 13 errors.
23. **`CameraMap.tsx` ref cleanup warning.**
24. **Stale docs/test counts** in `RUN_PROJECT_MANUAL.md` and `LOGS.md`.
25. **No root README, no `.github`, no npm UAT script**, no dedicated test plan/report.
26. **`chapter4_uat_tables.pdf` older than its `.tex`.**
27. **Uncommitted tracked config change** in `feed-service/setups/mastersons/flood_config.json` (`virtual_marker` true → false); must be acknowledged before any commit.
28. **Live RTSP not revalidated** because `192.168.254.200:554` was unreachable.

---

## 15. Recommendations

### P0 — before any deployment

1. **Add server-side authorization.** Verify Firebase ID tokens and roles on every mutating route: `POST/PATCH /api/cameras`, all `PUT/POST /api/feeds/*`, and any future user-management route. Return 401/403 before touching MongoDB or the feed service.
2. **Remove dev auth fallback from production builds.** Gate `floodsight-state-v1` to a test-only build flag and delete or rotate hard-coded admin emails.
3. **Fix DEF-001.** Add explicit handling for `auth/popup-closed-by-user`, network failures, and canceled popups; reset the button state and show an actionable message or redirect fallback.
4. **Fix DEF-007/008/009.** Add snapshot placeholder UI, offline/unreachable card badge, and exclude cameras with invalid/missing coordinates from map pins (or show an “unlocated” list).
5. **Do not report self-referenced accuracy as ground truth.** Label PA/CA clearly in the thesis and UI; collect real tape measurements if accuracy claims are required.

### P1 — verification and reliability

6. **Retest blocked cases manually.** Real Google sign-in, unregistered-account rejection, fresh-session `/config` deep link, self-removal control, and POOR-quality flood hold.
7. **Re-run Kauswagan POOR-quality case** with the exact flood segment and capture a fresh screenshot/JSON; confirm whether fixing quality gating is appropriate.
8. **Add server-side integration tests** for 401/403 on every mutating route; extend the 46-test suite with authorization cases.
9. **Add frontend component tests** for broken snapshot, offline feed, and null-coordinate map behavior; these are currently only browser-injection UAT.
10. **Revalidate one live Dahua camera** when the network host is available; record RTSP URL with masked password, first frame, reading, and latency.

### P2 — engineering hygiene

11. **Normalize line endings and run `npm run format`.** This should clear the 8,195 Prettier CRLF errors; verify no semantic diffs.
12. **Fix the 13 TypeScript errors.** Add `.d.ts` declarations for `.jsx` modules and type the `AppShell` parameter; convert `Buffer` response bodies to `Uint8Array` or appropriate `BodyInit`.
13. **Resolve the `CameraMap.tsx` ref cleanup warning** by copying `markersRef.current` into a local variable inside the effect.
14. **Update stale documentation.** Change `RUN_PROJECT_MANUAL.md` from 25 to 46 feed tests; append the current 25 OpenCV and 46 feed results to `LOGS.md`.
15. **Add a root `README.md`** pointing to this overview, with startup commands and environment setup.

### P3 — evidence and thesis quality

16. **Regenerate `chapter4_uat_tables.pdf`** from the final `.tex`.
17. **Archive UAT evidence with checksums** and replace/flag the two missing and two duplicate screenshots.
18. **Reconcile ACL scenario labels** in `uat_run_results.json` and `Internal_UAT_FloodSight_Executed.xlsx`.
19. **Separate `test results overall.docx` from UAT evidence** in the thesis narrative; cite it as measurement/routing evidence only.
20. **Add a UAT report file** that documents injection/fallback limitations alongside the workbook.

---

## 16. Appendices

### Appendix A — command reference

```powershell
npm install
npm run feeds
npm run dev
npm run test:feeds
npm run build
npm run lint
npx tsc --noEmit
```

OpenCV core suite:

```powershell
cd OpenCV-FloodMonitoring-main
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Appendix B — important URLs

| URL | Purpose |
|---|---|
| `http://localhost:8080/` | Web app. |
| `http://localhost:8080/login`, `/map-view`, `/config`, `/users`, `/profile` | Main routes. |
| `http://127.0.0.1:8765/feeds` | Feed-service status. |
| `/api/feeds`, `/api/feeds/<id>/reading`, `/api/feeds/<id>/setup`, `/api/feeds/<id>/actions` | Proxied feed APIs. |
| `/api/feeds/<id>/stream?overlay=0|1` | MJPEG stream. |
| `/api/feeds/<id>/frame.jpg?overlay=0|1` | Single frame/snapshot. |
| `/api/cameras` and `/api/cameras/:id/readings?minutes=10` | MongoDB-backed camera/history APIs. |

### Appendix C — glossary

| Term | Meaning |
|---|---|
| ROI | Region of interest; flood ROI for water evidence, marker ROI for gauge reading. |
| PA | `pixel_detection_accuracy`; self-referenced in this implementation. |
| CA | `classification_accuracy`; self-referenced comparison of level and coverage. |
| `RECT_PPM` | Rectified marker rows per metre; 400 rows/m, 2.5 mm per row. |
| Blanket test | Blue sheet held up against the marker on a live feed; its top edge on the marker is the simulated water level. |
| Marker memory | Learned physical GREEN/YELLOW/RED band colours and edges used for status. |
| Direct marker edge | The live blanket reading: the blanket's top edge on the marker, converted with the marker homography. |
| Held data | Kalman output retained while measurement is unreliable. |
| `db_written` | Indicates a capture document was written to `camera_metrics`. |
| `Tresponse_ms` | End-to-end capture-to-response latency in the paper-style metrics. |

### Appendix D — final verification checklist for this overview

- [x] Root/system architecture inventoried.
- [x] Frontend routes, components, hooks, auth, and API consumption documented.
- [x] Server endpoints and MongoDB collections documented.
- [x] Feed-service endpoints, worker, setup validation, marker/blanket logic documented.
- [x] `floodmon` modules, algorithms, defaults, bands, and tests documented.
- [x] Fresh feed tests, OpenCV tests, build, lint, TypeScript, and live smoke checks recorded.
- [x] 49 workbook UAT cases and 4 JSON-only cases documented.
- [x] 5 UAT defects and 4 Blocked/1 N/A cases documented.
- [x] 30 screenshot evidence files mapped.
- [x] `test results overall.docx` measurements and routing checks documented.
- [x] Unrelated ISO workbook explicitly excluded from FloodSight results.
- [x] Known issues and prioritized recommendations included.
- [x] No commit made; user changes preserved.
