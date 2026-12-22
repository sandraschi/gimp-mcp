import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { type Demo, type DemoDraft, demosApi, type ToolInfo } from "../api/demos";

const FIELD =
  "w-full rounded-lg border border-white/15 bg-black/40 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-primary";
const ICON_BUTTON =
  "rounded-md p-2 text-zinc-300 hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white";
const OWN_IMAGE = "own";

interface StepForm {
  key: number;
  label: string;
  tool: string;
  params: string;
}

interface Props {
  demo?: Demo;
  samples: string[];
  onSaved: (demo: Demo) => void;
  onCancel: () => void;
}

let nextKey = 0;

function newStep(number: number): StepForm {
  const params = {
    operation: "apply",
    operation_name: "sepia",
    input_path: "{previous}",
    output_path: `{out}/step_${number}.png`,
  };
  return { key: nextKey++, label: "", tool: "gimp_gegl_tool", params: JSON.stringify(params, null, 2) };
}

function readParams(text: string): Record<string, unknown> | null {
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" && !Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

/** Form for a saved demo: a new one, or the given one. */
export default function DemoEditor({ demo, samples, onSaved, onCancel }: Props) {
  const [name, setName] = useState(demo?.name ?? "");
  const [description, setDescription] = useState(demo?.description ?? "");
  const [image, setImage] = useState(demo?.input_path ? OWN_IMAGE : (demo?.sample ?? samples[0]));
  const [path, setPath] = useState(demo?.input_path ?? "");
  const [steps, setSteps] = useState<StepForm[]>(
    () => demo?.steps.map((s) => ({ ...s, key: nextKey++, params: JSON.stringify(s.params, null, 2) })) ?? [newStep(1)],
  );
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    demosApi
      .tools()
      .then((d) => setTools(d.tools.sort((a, b) => a.name.localeCompare(b.name))))
      .catch((e) => setError(`The list of tools did not load: ${e.message}`));
  }, []);

  const change = (index: number, patch: Partial<StepForm>) =>
    setSteps((old) => old.map((s, i) => (i === index ? { ...s, ...patch } : s)));

  const move = (index: number, by: number) =>
    setSteps((old) => {
      const next = [...old];
      [next[index], next[index + by]] = [next[index + by], next[index]];
      return next;
    });

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const broken = steps.findIndex((s) => !readParams(s.params));
    if (broken >= 0) {
      setError(`The parameters of step ${broken + 1} are not a valid JSON object`);
      return;
    }
    const draft: DemoDraft = {
      name,
      description,
      ...(image === OWN_IMAGE ? { input_path: path.trim() } : { sample: image }),
      steps: steps.map((s) => ({ label: s.label, tool: s.tool, params: readParams(s.params)! })),
    };
    setSaving(true);
    setError("");
    try {
      onSaved((await demosApi.save(draft, demo?.id)).demo);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={save}
      data-testid="demo-editor"
      className="space-y-6 rounded-2xl border border-white/10 bg-card p-5 sm:p-6"
    >
      <h3 className="text-2xl font-bold tracking-tight">{demo ? `Edit ${demo.name}` : "New demo"}</h3>

      <div className="grid gap-4 md:grid-cols-2">
        <label className="space-y-1.5 text-sm font-medium">
          Name
          <input className={FIELD} required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="space-y-1.5 text-sm font-medium">
          Image
          <select className={FIELD} value={image} onChange={(e) => setImage(e.target.value)}>
            {samples.map((s) => (
              <option key={s} value={s}>
                Sample: {s.replace(".jpg", "")}
              </option>
            ))}
            <option value={OWN_IMAGE}>My own image</option>
          </select>
        </label>
        {image === OWN_IMAGE && (
          <label className="space-y-1.5 text-sm font-medium md:col-span-2">
            Path of the image on this computer
            <input
              className={FIELD}
              required
              placeholder="D:/Pictures/photo.jpg"
              value={path}
              onChange={(e) => setPath(e.target.value)}
            />
          </label>
        )}
        <label className="space-y-1.5 text-sm font-medium md:col-span-2">
          Description
          <textarea
            className={FIELD}
            rows={2}
            maxLength={500}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
      </div>

      <div className="space-y-3">
        <h4 className="text-lg font-semibold">Steps</h4>
        <p className="max-w-3xl text-sm leading-relaxed text-zinc-300">
          Each step calls one tool. In the parameters, <code className="text-zinc-100">{"{input}"}</code> is the image
          of the demo, <code className="text-zinc-100">{"{previous}"}</code> the file written by the step before, and{" "}
          <code className="text-zinc-100">{"{out}"}</code> the output folder. Give every output file its own name.
        </p>
        {steps.map((step, i) => {
          const schema = tools.find((t) => t.name === step.tool)?.inputSchema;
          const valid = readParams(step.params) !== null;
          return (
            <fieldset key={step.key} className="space-y-3 rounded-xl border border-white/10 bg-background/80 p-4">
              <legend className="sr-only">Step {i + 1}</legend>
              <div className="flex flex-wrap items-end gap-3">
                <span className="pb-2 text-sm font-bold text-zinc-300">{i + 1}</span>
                <label className="min-w-[12rem] flex-1 space-y-1.5 text-sm font-medium">
                  What it does
                  <input
                    className={FIELD}
                    maxLength={200}
                    placeholder="Tone it sepia"
                    value={step.label}
                    onChange={(e) => change(i, { label: e.target.value })}
                  />
                </label>
                <label className="min-w-[12rem] flex-1 space-y-1.5 text-sm font-medium">
                  Tool
                  <select className={FIELD} value={step.tool} onChange={(e) => change(i, { tool: e.target.value })}>
                    {!schema && <option value={step.tool}>{step.tool}</option>}
                    {tools.map((t) => (
                      <option key={t.name}>{t.name}</option>
                    ))}
                  </select>
                </label>
                <div className="flex">
                  <button
                    type="button"
                    className={ICON_BUTTON}
                    disabled={i === 0}
                    onClick={() => move(i, -1)}
                    aria-label={`Move step ${i + 1} up`}
                  >
                    <ArrowUp className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    className={ICON_BUTTON}
                    disabled={i === steps.length - 1}
                    onClick={() => move(i, 1)}
                    aria-label={`Move step ${i + 1} down`}
                  >
                    <ArrowDown className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    className={ICON_BUTTON}
                    disabled={steps.length === 1}
                    onClick={() => setSteps((old) => old.filter((_, n) => n !== i))}
                    aria-label={`Remove step ${i + 1}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <label className="block space-y-1.5 text-sm font-medium">
                Parameters (JSON)
                <textarea
                  className={`${FIELD} font-mono text-xs leading-relaxed ${valid ? "" : "border-red-500"}`}
                  rows={Math.min(14, step.params.split("\n").length + 1)}
                  spellCheck={false}
                  aria-invalid={!valid}
                  value={step.params}
                  onChange={(e) => change(i, { params: e.target.value })}
                />
              </label>
              {!valid && <p className="text-sm text-red-300">This is not a valid JSON object.</p>}
              {schema?.properties && (
                <details className="text-sm text-zinc-300">
                  <summary className="cursor-pointer">Parameters that {step.tool} accepts</summary>
                  <dl className="mt-2 max-h-56 space-y-1.5 overflow-auto text-xs leading-relaxed">
                    {Object.entries(schema.properties).map(([key, info]) => (
                      <div key={key}>
                        <dt className="inline font-mono text-zinc-100">
                          {key}
                          {schema.required?.includes(key) ? " (required)" : ""}
                        </dt>
                        <dd className="ml-2 inline">{info.description}</dd>
                      </div>
                    ))}
                  </dl>
                </details>
              )}
            </fieldset>
          );
        })}
        <button
          type="button"
          onClick={() => setSteps((old) => [...old, newStep(old.length + 1)])}
          className="inline-flex items-center gap-2 rounded-lg border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-semibold hover:bg-white/10"
        >
          <Plus className="h-4 w-4" aria-hidden="true" /> Add a step
        </button>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300">
          {error}
        </p>
      )}
      <div className="flex gap-3">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-white hover:bg-primary/80 disabled:opacity-50"
        >
          Save demo
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-white/15 bg-white/5 px-5 py-2.5 text-sm font-semibold hover:bg-white/10"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
