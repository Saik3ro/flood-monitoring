import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Plus, Save, Search, ShieldAlert, Video } from "lucide-react";
import { FeedSetupEditor } from "@/components/floodsight/FeedSetupEditor";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { store, useStore } from "@/lib/floodsight/store";
import { mapFeedListing, mergeCameras, type FeedListing } from "@/lib/floodsight/useLiveCameras";
import { useAuth } from "@/context/AuthContext.jsx";
import type { Camera, FloodStatus } from "@/lib/floodsight/types";
import { cn } from "@/lib/utils";
import { toast } from "sonner";

const STATUS_DOT: Record<FloodStatus, string> = {
  NORMAL: "var(--color-status-normal)",
  ALERT: "var(--color-status-alert)",
  DANGER: "var(--color-status-danger)",
};

export const Route = createFileRoute("/_auth/config")({
  head: () => ({
    meta: [
      { title: "Camera Configuration · FloodSight" },
      { name: "description", content: "Configure CCTV ROI for FloodSight." },
    ],
  }),
  component: ConfigPage,
});

const blankCamera: Camera = {
  id: "draft-camera",
  location: "New Camera",
  coordinates: { lat: 8.4822, lng: 124.6433 },
  waterLevel: 0,
  floodStatus: "NORMAL",
  timestamp: new Date().toISOString(),
  snapshotUrl: "",
  roiConfig: {
    x: 100,
    y: 180,
    width: 320,
    height: 380,
    vertices: [
      { x: 100, y: 180 },
      { x: 420, y: 180 },
      { x: 420, y: 560 },
      { x: 100, y: 560 },
    ],
  },
  hsvThresholds: { h_min: 0, h_max: 30, s_min: 50, s_max: 255, v_min: 40, v_max: 255 },
  streamConfig: {
    ipAddress: "",
    rtspPort: 554,
    rtspChannel: 1,
    rtspSubtype: 0,
    username: "admin",
  },
};

function ConfigPage() {
  const { isAdmin } = useAuth();
  const cameras = useStore((s) => s.cameras);
  const navigate = useNavigate();
  const [activeId, setActiveId] = useState(cameras[0]?.id ?? "draft-camera");
  const [filter, setFilter] = useState("");
  const [feedServiceError, setFeedServiceError] = useState<string | null>(null);

  useEffect(() => {
    if (isAdmin === false) {
      navigate({ to: "/" });
      return;
    }

    let isMounted = true;

    async function refreshCameras() {
      const cameraRequest = fetch("/api/cameras").then(async (response) => {
        if (!response.ok) throw new Error(`Camera API returned ${response.status}`);
        return (await response.json()) as Camera[];
      });
      const feedRequest = fetch("/api/feeds").then(async (response) => {
        if (!response.ok) throw new Error(`Feed API returned ${response.status}`);
        const data = (await response.json()) as { feeds?: FeedListing[] };
        if (!Array.isArray(data.feeds)) throw new Error("Feed API returned an invalid feed list");
        return data.feeds.map(mapFeedListing);
      });
      const [cameraResult, feedResult] = await Promise.allSettled([cameraRequest, feedRequest]);
      if (!isMounted) return;

      const liveFeeds = feedResult.status === "fulfilled" ? feedResult.value : [];
      setFeedServiceError(
        feedResult.status === "rejected"
          ? feedResult.reason instanceof Error
            ? feedResult.reason.message
            : String(feedResult.reason)
          : null,
      );
      if (cameraResult.status === "rejected") return;

      const mergedCameras = mergeCameras(cameraResult.value, liveFeeds);
      store.syncCameras(mergedCameras);
      if (mergedCameras.length > 0 && !mergedCameras.some((camera) => camera.id === activeId)) {
        setActiveId(mergedCameras[0].id);
      }
    }

    refreshCameras();
    const refreshInterval = setInterval(refreshCameras, 5000);
    return () => {
      isMounted = false;
      clearInterval(refreshInterval);
    };
  }, [isAdmin, activeId, navigate]);

  if (isAdmin === false) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-center">
        <ShieldAlert className="mx-auto h-8 w-8 text-muted-foreground" />
        <p className="mt-2 text-sm text-muted-foreground">Admin Access Required.</p>
      </div>
    );
  }

  const active =
    cameras.find((c) => c.id === activeId) ?? (cameras.length > 0 ? cameras[0] : blankCamera);
  const hasCameras = cameras.length > 0;

  const numbered = cameras.map((c, i) => ({ ...c, displayNumber: i + 1 }));
  const filtered = filter.trim()
    ? numbered.filter((c) => c.location.toLowerCase().includes(filter.trim().toLowerCase()))
    : numbered;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Camera Configuration</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Tune the Region of Interest for Water-Marker Detection.
        </p>
      </header>
      {feedServiceError ? (
        <div
          role="alert"
          className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive"
        >
          OpenCV feed service is unavailable ({feedServiceError}). Start it with{" "}
          <code>npm run feeds</code>.
        </div>
      ) : null}

      <div className="space-y-3 rounded-2xl border border-border bg-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Cameras <span className="text-muted-foreground/70">({cameras.length})</span>
          </h2>
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
            <input
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filter Cameras…"
              className="input w-48 pl-8 text-xs"
            />
          </div>
        </div>

        {hasCameras ? (
          filtered.length > 0 ? (
            <div className="grid grid-cols-8 gap-1.5 sm:grid-cols-10 md:grid-cols-12 lg:grid-cols-[repeat(16,minmax(0,1fr))]">
              {filtered.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setActiveId(c.id)}
                  title={c.location}
                  className={cn(
                    "flex flex-col items-center gap-1 rounded-lg border px-1.5 py-2 text-xs font-medium transition-colors",
                    c.id === activeId
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-background hover:bg-accent",
                  )}
                >
                  <span
                    className="h-1.5 w-1.5 rounded-full"
                    style={{ backgroundColor: STATUS_DOT[c.floodStatus] }}
                  />
                  {c.displayNumber}
                </button>
              ))}
            </div>
          ) : (
            <p className="py-3 text-center text-xs text-muted-foreground">
              No Cameras Match “{filter}”.
            </p>
          )
        ) : (
          <div className="rounded-xl border border-dashed border-border bg-background p-3 text-center text-xs text-muted-foreground">
            No Cameras Saved Yet. Fill in the Form Below to Add Your First CCTV.
          </div>
        )}

        {hasCameras ? (
          <p className="truncate text-xs text-muted-foreground">
            Selected: <span className="font-medium text-foreground">{active.location}</span>
          </p>
        ) : null}
      </div>

      {active.feed?.sourceKind === "dahua" ? (
        <CameraEditor
          key={active.id}
          camera={active}
          feed={active.feed}
          onCreated={(created) => setActiveId(created.id)}
        />
      ) : active.feed ? (
        <FeedCameraEditor key={active.id} camera={active} />
      ) : (
        <CameraEditor
          key={active.id}
          camera={active}
          onCreated={(created) => setActiveId(created.id)}
        />
      )}
    </div>
  );
}

function CameraEditor({
  camera,
  feed,
  onCreated,
}: {
  camera: Camera;
  feed?: NonNullable<Camera["feed"]>;
  onCreated?: (camera: Camera) => void;
}) {
  const [draft, setDraft] = useState<Camera>(camera);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    setDraft((current) => (current.feed?.feedId === feed?.feedId ? current : { ...current, feed }));
  }, [feed]);

  async function save() {
    if (camera.id === "draft-camera") {
      await saveAsNew();
      return;
    }

    const cameraToSave = feed ? { ...draft, feed } : draft;
    store.updateCamera(camera.id, cameraToSave);
    setIsSaving(true);
    try {
      const response = await fetch(`/api/cameras/${encodeURIComponent(camera.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ camera: cameraToSave }),
      });

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }

      toast.success("Camera configuration saved", { description: cameraToSave.location });
    } catch (error) {
      toast.error("Camera configuration could not be synced to MongoDB", {
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function saveAsNew() {
    try {
      const cameraToCreate = feed ? { ...draft, feed: undefined } : draft;
      const response = await fetch(`/api/cameras`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ camera: cameraToCreate }),
      });

      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }

      const created: Camera = await response.json();
      store.addCamera(created);
      toast.success("New camera added", { description: created.location });
      onCreated?.(created);
    } catch (error) {
      toast.error("Could not add new camera to MongoDB", {
        description: error instanceof Error ? error.message : String(error),
      });
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="space-y-6 lg:col-span-3">
        {feed ? (
          <FeedSetupEditor feedId={feed.feedId} sourceKind={feed.sourceKind} />
        ) : (
          <div className="flex aspect-video flex-col items-center justify-center gap-2 rounded-2xl border border-border bg-card p-6 text-center">
            <Video className="h-8 w-8 text-muted-foreground" />
            <p className="text-sm font-semibold">Live CCTV feed will appear here</p>
            <p className="max-w-md text-xs text-muted-foreground">
              Save the RTSP camera details and keep the OpenCV feed service running. The camera is
              discovered automatically.
            </p>
          </div>
        )}
      </div>

      <div className="lg:col-span-2 lg:self-start space-y-5 rounded-2xl border border-border bg-card p-5">
        {feed ? (
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
            Live Dahua RTSP video and OpenCV flood/marker controls are shown on the left.
          </div>
        ) : null}
        <Field label="Location Name">
          <input
            value={draft.location}
            onChange={(e) => setDraft({ ...draft, location: e.target.value })}
            className="input"
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Latitude">
            <input
              type="number"
              step="0.0001"
              value={draft.coordinates.lat}
              onChange={(e) =>
                setDraft({ ...draft, coordinates: { ...draft.coordinates, lat: +e.target.value } })
              }
              className="input"
            />
          </Field>
          <Field label="Longitude">
            <input
              type="number"
              step="0.0001"
              value={draft.coordinates.lng}
              onChange={(e) =>
                setDraft({ ...draft, coordinates: { ...draft.coordinates, lng: +e.target.value } })
              }
              className="input"
            />
          </Field>
        </div>

        <CameraConnectionFields
          config={draft.streamConfig}
          onChange={(streamConfig) => setDraft({ ...draft, streamConfig })}
        />

        <div className="space-y-3">
          <button
            type="button"
            onClick={save}
            disabled={isSaving}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            <Save className="h-4 w-4" />
            {isSaving ? "Saving…" : "Save Configuration"}
          </button>

          <button
            type="button"
            onClick={saveAsNew}
            disabled={isSaving}
            title="Add the current settings as a brand new camera instead of overwriting this one"
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-primary/40 bg-card px-4 py-2.5 text-sm font-semibold text-primary transition-colors hover:bg-accent"
          >
            <Plus className="h-4 w-4" />
            Save As New Camera
          </button>
        </div>
      </div>

      <style>{`.input{width:100%;border-radius:.5rem;border:1px solid var(--color-border);background:var(--color-background);padding:.5rem .65rem;font-size:.875rem;outline:none}.input:focus{border-color:var(--color-primary);box-shadow:0 0 0 3px color-mix(in oklab,var(--color-primary) 25%,transparent)}`}</style>
    </div>
  );
}

/**
 * OpenCV feed: ROIs, marker and dry reference are edited on the running source; camera details
 * and live RTSP connection settings are saved to MongoDB from here.
 */
function FeedCameraEditor({ camera }: { camera: Camera }) {
  const [draft, setDraft] = useState<Camera>(camera);
  const [isSaving, setIsSaving] = useState(false);

  async function save() {
    if (!Number.isFinite(draft.coordinates.lat) || !Number.isFinite(draft.coordinates.lng)) {
      toast.error("Enter valid coordinates");
      return;
    }
    setIsSaving(true);
    store.updateCamera(camera.id, {
      location: draft.location,
      coordinates: draft.coordinates,
      streamConfig: draft.streamConfig,
    });
    try {
      const response = await fetch(`/api/cameras/${encodeURIComponent(camera.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          camera: {
            ...camera,
            location: draft.location,
            coordinates: draft.coordinates,
            streamConfig: draft.streamConfig,
          },
        }),
      });
      if (!response.ok) throw new Error(`Server returned ${response.status}`);
      toast.success("Camera details saved", { description: draft.location });
    } catch (error) {
      toast.error("Camera details could not be synced to MongoDB", {
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="lg:col-span-3">
        <FeedSetupEditor feedId={camera.feed!.feedId} sourceKind={camera.feed!.sourceKind} />
      </div>
      <div className="space-y-5 rounded-2xl border border-border bg-card p-5 lg:col-span-2 lg:self-start">
        <div className="flex items-start gap-2 rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
          <Video className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            {camera.feed!.sourceKind === "file" ? (
              <>
                Recorded demo feed <span className="font-mono">{camera.feed!.feedId}</span>,
                processed by the OpenCV feed service.
              </>
            ) : (
              <>
                Live Dahua RTSP feed, processed by the OpenCV feed service. Readings are written to
                MongoDB every second.
              </>
            )}
          </span>
        </div>
        <Field label="Location Name">
          <Input
            value={draft.location}
            onChange={(e) => setDraft({ ...draft, location: e.target.value })}
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Latitude">
            <Input
              type="number"
              step="0.0001"
              value={draft.coordinates.lat}
              onChange={(e) =>
                setDraft({ ...draft, coordinates: { ...draft.coordinates, lat: +e.target.value } })
              }
            />
          </Field>
          <Field label="Longitude">
            <Input
              type="number"
              step="0.0001"
              value={draft.coordinates.lng}
              onChange={(e) =>
                setDraft({ ...draft, coordinates: { ...draft.coordinates, lng: +e.target.value } })
              }
            />
          </Field>
        </div>
        <CameraConnectionFields
          config={draft.streamConfig}
          disabled={camera.feed!.sourceKind === "file"}
          demo={camera.feed!.sourceKind === "file"}
          onChange={(streamConfig) => setDraft({ ...draft, streamConfig })}
        />
        <Button type="button" className="w-full" onClick={save} disabled={isSaving}>
          <Save className="h-4 w-4" />
          {isSaving ? "Saving…" : "Save camera details"}
        </Button>
      </div>
    </div>
  );
}

function CameraConnectionFields({
  config,
  onChange,
  disabled = false,
  demo = false,
}: {
  config: Camera["streamConfig"];
  onChange: (config: NonNullable<Camera["streamConfig"]>) => void;
  disabled?: boolean;
  demo?: boolean;
}) {
  const values = config ?? { ipAddress: "" };
  function update(patch: Partial<NonNullable<Camera["streamConfig"]>>) {
    onChange({ ...values, ...patch });
  }

  return (
    <Section title="Camera Connection">
      {demo ? (
        <p className="mb-3 text-xs text-muted-foreground">
          Demo video feeds use local recordings, so camera connection settings are placeholders.
        </p>
      ) : null}
      <div className="space-y-3">
        <Field label="IP Address">
          <Input
            value={demo ? "" : values.ipAddress}
            placeholder={demo ? "Local demo video — no IP address" : ""}
            disabled={disabled}
            onChange={(event) => update({ ipAddress: event.target.value })}
          />
        </Field>
        <Field label="RTSP Port">
          <Input
            type="number"
            min={1}
            max={65535}
            value={demo ? "" : (values.rtspPort ?? 554)}
            placeholder={demo ? "Not applicable" : ""}
            disabled={disabled}
            onChange={(event) => update({ rtspPort: Number(event.target.value) || 554 })}
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Username">
            <Input
              value={demo ? "" : (values.username ?? "")}
              placeholder={demo ? "Not applicable" : "admin"}
              disabled={disabled}
              onChange={(event) => update({ username: event.target.value })}
            />
          </Field>
          <Field label="Password">
            <Input
              type="password"
              value={demo ? "" : (values.password ?? "")}
              placeholder={demo ? "Not applicable" : "Optional"}
              disabled={disabled}
              onChange={(event) => update({ password: event.target.value })}
            />
          </Field>
        </div>
        {!demo ? (
          <p className="text-xs text-muted-foreground">
            Dahua RTSP uses channel 1, main stream. Enter the camera IP; the RTSP address is built
            automatically.
          </p>
        ) : null}
      </div>
    </Section>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        {title}
      </h3>
      {children}
    </div>
  );
}
