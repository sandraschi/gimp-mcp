import { useState } from "react";

// The transparency grid of an image editor, as in the dashboard hero
const GRID_STYLE = {
  backgroundImage: "repeating-conic-gradient(rgb(255 255 255 / 0.09) 0% 25%, transparent 0% 50%)",
  backgroundSize: "24px 24px",
};
const TAG_CLASS = "rounded bg-black/70 px-2 py-0.5 text-xs font-medium text-white";
const IMAGE_CLASS = "h-[min(56vh,30rem)] w-full object-contain";

interface Props {
  before: string;
  after?: string | null;
  label: string;
}

/** Two states of an image under a divider the user can drag. Differently shaped images stand side by side. */
export default function BeforeAfter({ before, after, label }: Props) {
  const [split, setSplit] = useState(50);
  const [shapes, setShapes] = useState<Record<string, number>>({});

  const measure = (event: React.SyntheticEvent<HTMLImageElement>, url: string) => {
    const { naturalWidth, naturalHeight } = event.currentTarget;
    setShapes((old) => ({ ...old, [url]: naturalWidth / naturalHeight }));
  };

  if (!after || after === before) {
    return (
      <div style={GRID_STYLE}>
        <img src={before} alt={label} className={IMAGE_CLASS} />
      </div>
    );
  }

  const known = shapes[before] && shapes[after];
  const sameShape = !known || Math.abs(shapes[before] / shapes[after] - 1) < 0.02;
  const beforeImage = (
    <img
      src={before}
      alt={`Before: ${label}`}
      className={IMAGE_CLASS}
      onLoad={(e) => measure(e, before)}
      style={sameShape ? { clipPath: `inset(0 ${100 - split}% 0 0)` } : undefined}
    />
  );
  const afterImage = (
    <img
      src={after}
      alt={`After: ${label}`}
      className={`${IMAGE_CLASS} ${sameShape ? "absolute inset-0" : ""}`}
      onLoad={(e) => measure(e, after)}
      style={sameShape ? { clipPath: `inset(0 0 0 ${split}%)` } : undefined}
    />
  );

  if (!sameShape) {
    return (
      <div className="grid gap-px sm:grid-cols-2" style={GRID_STYLE}>
        <div className="relative">
          {beforeImage}
          <span className={`${TAG_CLASS} absolute left-3 top-3`}>Before</span>
        </div>
        <div className="relative">
          {afterImage}
          <span className={`${TAG_CLASS} absolute left-3 top-3`}>After</span>
        </div>
      </div>
    );
  }

  return (
    <div className="relative select-none" style={GRID_STYLE} data-testid="before-after">
      {beforeImage}
      {afterImage}
      <div aria-hidden="true" className="absolute inset-y-0 w-0.5 bg-white shadow" style={{ left: `${split}%` }}>
        <span className="absolute left-1/2 top-1/2 h-9 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-lg" />
      </div>
      <span className={`${TAG_CLASS} pointer-events-none absolute left-3 top-3`}>Before</span>
      <span className={`${TAG_CLASS} pointer-events-none absolute right-3 top-3`}>After</span>
      <input
        type="range"
        min={0}
        max={100}
        value={split}
        onChange={(e) => setSplit(Number(e.target.value))}
        aria-label="Compare before and after"
        className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0"
      />
    </div>
  );
}
