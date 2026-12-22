import { Copy, Pencil, Play, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Demo, type DemoList, type DemoRun, demosApi } from "../api/demos";
import DemoEditor from "../components/DemoEditor";
import DemoStage from "../components/DemoStage";
import { useStore } from "../store";

const SMALL_BUTTON =
  "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm text-zinc-300 hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-white";

interface CardProps {
  demo: Demo;
  starting: boolean;
  onStart: () => void;
  onEdit: () => void;
  onDuplicate: () => void;
  onDelete: () => void;
}

function DemoCard({ demo, starting, onStart, onEdit, onDuplicate, onDelete }: CardProps) {
  const [confirming, setConfirming] = useState(false);
  return (
    <article className="flex flex-col overflow-hidden rounded-2xl border border-white/10 bg-card" data-demo={demo.id}>
      {demo.sample ? (
        <img
          src={demosApi.sampleUrl(demo.sample)}
          alt=""
          className="aspect-[16/9] w-full border-b border-white/10 object-cover"
        />
      ) : (
        <p className="flex aspect-[16/9] items-center justify-center break-all border-b border-white/10 bg-gradient-to-br from-primary/25 to-card p-6 text-center text-sm text-zinc-300">
          {demo.input_path ?? "No image"}
        </p>
      )}
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex items-baseline justify-between gap-3">
          <h4 className="text-lg font-semibold">{demo.name}</h4>
          <span className="shrink-0 text-sm text-zinc-400">
            {demo.steps.length} {demo.steps.length === 1 ? "step" : "steps"}
          </span>
        </div>
        {demo.description && <p className="text-sm leading-relaxed text-zinc-300">{demo.description}</p>}
        {demo.error && <p className="break-words text-sm text-red-300">{demo.error}</p>}
        <div className="mt-auto flex flex-wrap items-center gap-1 pt-2">
          {confirming ? (
            <>
              <span className="mr-auto text-sm">Delete this demo for good?</span>
              <button type="button" className={`${SMALL_BUTTON} text-red-300`} onClick={onDelete}>
                Delete
              </button>
              <button type="button" className={SMALL_BUTTON} onClick={() => setConfirming(false)}>
                Keep
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={onStart}
                disabled={starting || demo.steps.length === 0}
                aria-label={`Start ${demo.name}`}
                className="mr-auto inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary/80 disabled:opacity-50"
              >
                <Play className="h-4 w-4" aria-hidden="true" /> Start
              </button>
              {!demo.builtin && !demo.error && (
                <button type="button" className={SMALL_BUTTON} onClick={onEdit} aria-label={`Edit ${demo.name}`}>
                  <Pencil className="h-4 w-4" aria-hidden="true" /> Edit
                </button>
              )}
              {!demo.error && (
                <button
                  type="button"
                  className={SMALL_BUTTON}
                  onClick={onDuplicate}
                  aria-label={`Duplicate ${demo.name}`}
                >
                  <Copy className="h-4 w-4" aria-hidden="true" /> Duplicate
                </button>
              )}
              {!demo.builtin && (
                <button
                  type="button"
                  className={SMALL_BUTTON}
                  onClick={() => setConfirming(true)}
                  aria-label={`Delete ${demo.name}`}
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </article>
  );
}

export default function DemosPage() {
  const addToast = useStore((s) => s.addToast);
  const [list, setList] = useState<DemoList | null>(null);
  const [run, setRun] = useState<DemoRun | null>(null);
  const [editing, setEditing] = useState<Demo | "new" | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const top = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      setList(await demosApi.list());
      setError("");
    } catch (e) {
      setError(`The demos did not load. ${e instanceof Error ? e.message : e}`);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const report = (e: unknown) => addToast(e instanceof Error ? e.message : String(e), "error");
  const showTop = () => top.current?.scrollIntoView({ block: "start" });

  const start = async (demo: Demo) => {
    setStarting(true);
    try {
      setRun(await demosApi.start(demo.id));
      setEditing(null);
      showTop();
    } catch (e) {
      report(e);
    } finally {
      setStarting(false);
    }
  };

  const edit = (demo: Demo | "new") => {
    setRun(null);
    setEditing(demo);
    showTop();
  };

  const duplicate = async (demo: Demo) => {
    try {
      const copy = await demosApi.duplicate(demo.id);
      await load();
      addToast(`Saved as ${copy.demo.name}`, "success");
    } catch (e) {
      report(e);
    }
  };

  const remove = async (demo: Demo) => {
    try {
      await demosApi.remove(demo.id);
      if (run?.demo.id === demo.id) setRun(null);
      if (editing !== "new" && editing?.id === demo.id) setEditing(null);
      await load();
      addToast(`Deleted ${demo.name}`, "success");
    } catch (e) {
      report(e);
    }
  };

  const cards = (demos: Demo[]) => (
    <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
      {demos.map((demo) => (
        <DemoCard
          key={demo.id}
          demo={demo}
          starting={starting}
          onStart={() => start(demo)}
          onEdit={() => edit(demo)}
          onDuplicate={() => duplicate(demo)}
          onDelete={() => remove(demo)}
        />
      ))}
    </div>
  );

  const saved = list?.demos.filter((d) => !d.builtin) ?? [];

  return (
    <div ref={top} className="mx-auto max-w-7xl scroll-mt-20 space-y-8 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">Demo Studio</h2>
          <p className="max-w-2xl text-base leading-relaxed text-zinc-300">
            Watch GIMP work step by step: every tool call, its answer, and the picture before and after.
          </p>
        </div>
        <button
          type="button"
          onClick={() => edit("new")}
          disabled={!list}
          className="inline-flex items-center gap-2 rounded-lg border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-semibold hover:bg-white/10 disabled:opacity-50"
        >
          <Plus className="h-4 w-4" aria-hidden="true" /> New demo
        </button>
      </header>

      {error && (
        <div role="alert" className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-300">
          {error}{" "}
          <button type="button" className="font-semibold underline" onClick={load}>
            Try again
          </button>
        </div>
      )}

      {run && <DemoStage key={run.run_id} run={run} onRestart={() => start(run.demo)} onClose={() => setRun(null)} />}
      {editing && list && (
        <DemoEditor
          key={editing === "new" ? "new" : editing.id}
          demo={editing === "new" ? undefined : editing}
          samples={list.samples}
          onCancel={() => setEditing(null)}
          onSaved={async (demo) => {
            setEditing(null);
            await load();
            addToast(`Saved ${demo.name}`, "success");
          }}
        />
      )}

      {list && (
        <>
          {saved.length > 0 && (
            <section className="space-y-4">
              <div>
                <h3 className="text-xl font-semibold">Your demos</h3>
                <p className="mt-1 break-all text-sm text-zinc-400">Saved in {list.saved_dir}</p>
              </div>
              {cards(saved)}
            </section>
          )}
          <section className="space-y-4">
            <h3 className="text-xl font-semibold">Built-in demos</h3>
            {cards(list.demos.filter((d) => d.builtin))}
          </section>
        </>
      )}
    </div>
  );
}
