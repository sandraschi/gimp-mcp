import { Check, Loader2, Minus, X } from "lucide-react";
import { useState } from "react";
import { type GimpSystemStatus, useStore } from "../store";

const GUIDE_URL = "https://github.com/sandraschi/gimp-mcp/blob/master/docs/ONBOARDING.md";
const CUE_CLASS =
  "inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-lg bg-red-600 px-6 py-3.5 text-base font-semibold text-white hover:bg-red-500 disabled:opacity-60 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-400";

// The transparency grid of an image editor, fading out towards the text
const GRID_STYLE = {
  backgroundImage: "repeating-conic-gradient(rgb(255 255 255 / 0.05) 0% 25%, transparent 0% 50%)",
  backgroundSize: "28px 28px",
  maskImage: "linear-gradient(to left, black, transparent 65%)",
};

type RowState = "ok" | "waiting" | "missing";

const ROW_ICON = {
  ok: { Icon: Check, className: "bg-emerald-500 text-black" },
  waiting: { Icon: Minus, className: "bg-sky-400 text-black" },
  missing: { Icon: X, className: "bg-red-500 text-white" },
};

function describe(status: GimpSystemStatus | null) {
  if (!status) {
    return { title: "Checking your setup", text: "Looking for the server, GIMP and the bridge." };
  }
  if (status.status !== "healthy") {
    return {
      title: "The server is not running",
      text: "Start it with start.ps1 or just serve. This page reconnects by itself.",
    };
  }
  const gimp = status.bridge?.gimp_version ? `GIMP\u00a0${status.bridge.gimp_version}` : "GIMP";
  if (status.bridge?.next_step === "install_gimp") {
    return { title: "Install GIMP\u00a03 to get started", text: "It is free. Come back here when it is installed." };
  }
  if (status.live_mode?.mode === "live") {
    return {
      title: `Working live in ${gimp}`,
      text: "Agents can see the canvas and edit the images you have open.",
    };
  }
  if (status.bridge?.next_step === "install_plugin") {
    return {
      title: `Connect ${gimp} to finish setup`,
      text: "The bridge plug-in lets agents work in your open GIMP window. Editing files already works without it.",
    };
  }
  return {
    title: "Ready to edit files",
    text: `Open ${gimp} to work on its canvas too. The bridge starts with it.`,
  };
}

function rows(status: GimpSystemStatus | null): { name: string; value: string; state: RowState }[] {
  const healthy = status?.status === "healthy";
  const bridge = healthy ? status?.bridge : undefined;
  const pending = status ? "Unknown" : "Checking";
  return [
    {
      name: "Server",
      value: healthy ? "Running" : status ? "Not reachable" : pending,
      state: healthy ? "ok" : status ? "missing" : "waiting",
    },
    {
      name: "GIMP",
      value: !bridge ? pending : bridge.next_step === "install_gimp" ? "Not found" : bridge.gimp_version || "Installed",
      state: !bridge ? "waiting" : bridge.next_step === "install_gimp" ? "missing" : "ok",
    },
    {
      name: "Bridge",
      value: !bridge
        ? pending
        : bridge.connected
          ? bridge.next_step === "install_plugin"
            ? "Connected, outdated"
            : "Connected"
          : bridge.up_to_date
            ? "Waiting for GIMP"
            : bridge.installed
              ? "Outdated"
              : "Not installed",
      state: !bridge ? "waiting" : bridge.connected ? "ok" : bridge.up_to_date ? "waiting" : "missing",
    },
  ];
}

export default function DashboardHero() {
  const status = useStore((s) => s.systemStatus);
  const setSystemStatus = useStore((s) => s.setSystemStatus);
  const addToast = useStore((s) => s.addToast);
  const [installing, setInstalling] = useState(false);

  const installBridge = async () => {
    setInstalling(true);
    try {
      const resp = await fetch("/api/v1/tool", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tool: "gimp_bridge_tool", params: { operation: "install" } }),
      });
      const result = await resp.json();
      addToast(result.success ? result.data.message : result.error, result.success ? "success" : "error");
      const fresh = await fetch("/api/status");
      if (fresh.ok) setSystemStatus(await fresh.json());
    } catch (e) {
      addToast(`Could not install the bridge plug-in: ${e}`, "error");
    } finally {
      setInstalling(false);
    }
  };

  const { title, text } = describe(status);
  const offline = status !== null && status.status !== "healthy";
  const nextStep = offline ? undefined : status?.bridge?.next_step;

  return (
    <section
      data-testid="dashboard-hero"
      className="relative overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-primary/25 via-card to-card"
    >
      <div aria-hidden="true" className="absolute inset-0" style={GRID_STYLE} />
      <div className="relative grid gap-8 p-6 sm:p-8 lg:grid-cols-[1fr_18rem] lg:items-center">
        <div className="space-y-5">
          <div className="space-y-3" aria-live="polite">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-balance">{title}</h2>
            <p className="max-w-xl text-base sm:text-lg leading-relaxed text-zinc-300">{text}</p>
          </div>

          {(offline || nextStep === "install_gimp") && (
            <a
              href={GUIDE_URL}
              target="_blank"
              rel="noopener noreferrer"
              data-testid="onboarding-cue"
              className={CUE_CLASS}
            >
              {offline ? "Open the setup guide" : "How to install GIMP 3"}
            </a>
          )}
          {nextStep === "install_plugin" && (
            <button
              type="button"
              onClick={installBridge}
              disabled={installing}
              data-testid="onboarding-cue"
              className={CUE_CLASS}
            >
              {installing && <Loader2 className="h-5 w-5 animate-spin" />}
              {status?.bridge?.installed ? "Update the GIMP bridge plug-in" : "Install the GIMP bridge plug-in"}
            </button>
          )}
          {nextStep === "start_gimp" && (
            <p data-testid="bridge-hint" className="max-w-xl text-sm leading-relaxed text-zinc-400">
              GIMP already open? Restart it, or choose{" "}
              <span className="text-zinc-200">Filters &gt; Development &gt; MCP &gt; Start MCP Bridge</span>.
            </p>
          )}
        </div>

        <dl className="rounded-xl border border-white/10 bg-background/80 px-5 py-2">
          {rows(status).map(({ name, value, state }) => {
            const { Icon, className } = ROW_ICON[state];
            return (
              <div key={name} className="flex items-center gap-3 border-b border-white/10 py-3 last:border-0">
                <span
                  data-testid={name === "Server" ? "backend-dot" : undefined}
                  className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${className}`}
                >
                  <Icon className="h-3.5 w-3.5" strokeWidth={3} aria-hidden="true" />
                </span>
                <dt className="text-sm text-zinc-400">{name}</dt>
                <dd className="ml-auto text-right text-sm font-semibold">{value}</dd>
              </div>
            );
          })}
        </dl>
      </div>
    </section>
  );
}
