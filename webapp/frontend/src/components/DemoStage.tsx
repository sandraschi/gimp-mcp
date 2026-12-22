import { Check, Download, Loader2, Play, RotateCcw, Send, SkipForward, Square, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { type DemoRun, demosApi, type StepResult } from "../api/demos";
import { useStore } from "../store";
import BeforeAfter from "./BeforeAfter";

const BUTTON =
  "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white";
const PRIMARY = `${BUTTON} bg-primary text-white hover:bg-primary/80`;
const SECONDARY = `${BUTTON} border border-white/15 bg-white/5 text-zinc-100 hover:bg-white/10`;
const CODE = "overflow-auto rounded-lg border border-white/10 bg-black/40 p-3 text-xs leading-relaxed text-zinc-200";

interface Props {
  run: DemoRun;
  onRestart: () => void;
  onClose: () => void;
}

/** Plays one run of a demo. Give it the run id as key, so that a restart begins with fresh state. */
export default function DemoStage({ run, onRestart, onClose }: Props) {
  const addToast = useStore((s) => s.addToast);
  const { steps } = run.demo;
  const [results, setResults] = useState<StepResult[]>([]);
  const [selected, setSelected] = useState(0);
  const [running, setRunning] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [problem, setProblem] = useState("");
  const [sending, setSending] = useState(false);
  const stop = useRef(false);

  useEffect(() => {
    stop.current = false;
    return () => {
      stop.current = true;
    };
  }, []);

  const passed = results.filter((r) => r.success).length;
  const failed = results.some((r) => !r.success);
  const finished = passed === steps.length;
  const busy = running !== null;
  const shown = results[selected];
  const image = shown?.before ?? results[selected - 1]?.after ?? run.image;
  const hasResult = results.some((r) => r.success && (r.after || "").includes("/preview_"));

  /** Run steps from the next one on. A failed step is tried again; play stops at a failure. */
  const advance = async (all: boolean) => {
    stop.current = false;
    setProblem("");
    setPlaying(all);
    try {
      for (let index = passed; index < steps.length; index++) {
        setRunning(index);
        setSelected(index);
        const result = await demosApi.step(run.run_id, index);
        setResults((old) => [...old.slice(0, index), result]);
        if (!all || !result.success || stop.current) break;
      }
    } catch (e) {
      setProblem(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(null);
      setPlaying(false);
    }
  };

  const sendToDepot = async () => {
    setSending(true);
    try {
      const { filename } = await demosApi.sendToDepot(run.run_id);
      addToast(`Sent to the depot as ${filename}`, "success");
    } catch (e) {
      addToast(e instanceof Error ? e.message : String(e), "error");
    } finally {
      setSending(false);
    }
  };

  const status = failed
    ? `Step ${results.length} failed`
    : finished
      ? "Finished, every step worked"
      : `${passed} of ${steps.length} steps done`;

  return (
    <section
      data-testid="demo-stage"
      className="overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-primary/25 via-card to-card"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 p-5 sm:p-6">
        <div>
          <h3 className="text-2xl font-bold tracking-tight">{run.demo.name}</h3>
          <p
            aria-live="polite"
            data-testid="run-status"
            className={`mt-1 text-sm font-medium ${failed ? "text-red-400" : finished ? "text-emerald-400" : "text-zinc-300"}`}
          >
            {status}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {playing ? (
            <button
              type="button"
              className={SECONDARY}
              onClick={() => {
                stop.current = true;
                setPlaying(false);
              }}
            >
              <Square className="h-4 w-4" aria-hidden="true" /> Stop after this step
            </button>
          ) : (
            !finished && (
              <>
                <button type="button" className={PRIMARY} disabled={busy} onClick={() => advance(false)}>
                  <SkipForward className="h-4 w-4" aria-hidden="true" /> {failed ? "Retry step" : "Next step"}
                </button>
                <button type="button" className={SECONDARY} disabled={busy} onClick={() => advance(true)}>
                  <Play className="h-4 w-4" aria-hidden="true" /> Run all
                </button>
              </>
            )
          )}
          <button type="button" className={SECONDARY} disabled={busy} onClick={onRestart}>
            <RotateCcw className="h-4 w-4" aria-hidden="true" /> Restart
          </button>
          <button type="button" className={SECONDARY} disabled={busy} onClick={onClose}>
            Close
          </button>
        </div>
      </div>

      {problem && (
        <p
          role="alert"
          className="mx-5 mb-4 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300"
        >
          {problem}
        </p>
      )}

      <div className="grid border-t border-white/10 lg:grid-cols-[1fr_20rem]">
        <div className="relative min-w-0 bg-black/50">
          <BeforeAfter
            key={shown?.after ?? image}
            before={image}
            after={shown?.after}
            label={steps[selected]?.label ?? run.demo.name}
          />
          {busy && (
            <p className="absolute bottom-3 left-3 flex items-center gap-2 rounded-lg bg-black/80 px-3 py-2 text-sm text-white">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> GIMP is working on it
            </p>
          )}
        </div>
        <ol className="border-t border-white/10 bg-background/80 p-3 lg:border-l lg:border-t-0">
          {steps.map((step, i) => {
            const result = results[i];
            return (
              <li key={i}>
                <button
                  type="button"
                  aria-current={i === selected ? "step" : undefined}
                  onClick={() => setSelected(i)}
                  data-state={running === i ? "running" : result ? (result.success ? "ok" : "failed") : "waiting"}
                  className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors hover:bg-white/5 ${
                    i === selected ? "bg-white/10" : ""
                  }`}
                >
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                      result && running !== i
                        ? result.success
                          ? "bg-emerald-500 text-black"
                          : "bg-red-500 text-white"
                        : "bg-white/10 text-zinc-300"
                    }`}
                  >
                    {running === i ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-label="Running" />
                    ) : result ? (
                      result.success ? (
                        <Check className="h-3.5 w-3.5" strokeWidth={3} aria-label="Done" />
                      ) : (
                        <X className="h-3.5 w-3.5" strokeWidth={3} aria-label="Failed" />
                      )
                    ) : (
                      i + 1
                    )}
                  </span>
                  <span className={result || i === selected ? "text-zinc-100" : "text-zinc-400"}>{step.label}</span>
                  {result && (
                    <span className="ml-auto whitespace-nowrap text-xs tabular-nums text-zinc-400">
                      {result.seconds} s
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ol>
      </div>

      <div className="grid gap-5 border-t border-white/10 p-5 sm:p-6 lg:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <h4 className="text-sm font-semibold">Tool call</h4>
          <pre className={`${CODE} max-h-64`} data-testid="tool-call">
            {steps[selected]?.tool}
            {"\n"}
            {JSON.stringify(steps[selected]?.params, null, 2)}
          </pre>
        </div>
        <div className="min-w-0 space-y-2">
          <h4 className="text-sm font-semibold">Result</h4>
          {!shown ? (
            <p className="text-sm text-zinc-400">
              {running === selected ? "Waiting for the answer." : "This step has not run yet."}
            </p>
          ) : (
            <>
              {shown.error && (
                <p
                  role="alert"
                  className="break-words rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300"
                >
                  {shown.error}
                </p>
              )}
              {shown.success && !shown.after && (
                <p className="text-sm text-zinc-300">This step reads the image and does not change it.</p>
              )}
              <pre className={`${CODE} max-h-64`} data-testid="tool-result">
                {JSON.stringify(shown.result, null, 2)}
              </pre>
            </>
          )}
        </div>
      </div>

      {hasResult && (
        <div className="flex flex-wrap items-center gap-3 border-t border-white/10 p-5 sm:px-6">
          <a href={demosApi.resultUrl(run.run_id)} download className={SECONDARY}>
            <Download className="h-4 w-4" aria-hidden="true" /> Download the latest image
          </a>
          <button type="button" className={SECONDARY} disabled={sending || busy} onClick={sendToDepot}>
            {sending ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Send className="h-4 w-4" aria-hidden="true" />
            )}
            Send to depot
          </button>
          <p className="min-w-0 break-all text-xs text-zinc-400">{run.output_dir}</p>
        </div>
      )}
    </section>
  );
}
