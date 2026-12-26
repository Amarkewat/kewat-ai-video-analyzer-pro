import React, { useState } from "react";
import { Data, Details, I, ProgressMeter, Select, download, time } from "./ui";

const labels: Record<string, string> = {
  metadata: "Media details",
  audio: "Audio extraction",
  transcription: "Transcription",
  scenes: "Scene cuts",
  frames: "Reference frames",
  ocr: "On-screen text",
  color: "Palette",
  motion: "Motion",
  sound: "Sound analysis",
  vision: "Visual descriptions",
  script: "Visual script",
  assets: "Asset checklist",
  blueprint: "Blueprint",
  skills: "AI skills",
};

export function modelReady(state: Data, options: Data, textOnly = false) {
  return options.runtime === "Ollama"
    ? !!(options.ollama?.trim() && state.system.tools?.ollama)
    : !!(
        state.system.tools?.["llama-server"] &&
        state.models.vision?.installed &&
        (textOnly || state.models.projector?.installed)
      );
}

export function speechReady(state: Data, options: Data) {
  return !!(
    state.models[options.model]?.installed &&
    state.system.tools?.["whisper-cli"]
  );
}

export function remaining(p: Data, state: Data, options: Data) {
  const reasons: Record<string, string> = {};
  if (!modelReady(state, options)) {
    reasons.vision =
      options.runtime === "Ollama"
        ? "Choose an installed Ollama vision model."
        : "Set up llama.cpp, Qwen3-VL and its projector.";
    if (
      !modelReady(state, options, true) &&
      p.brief?.generate_narration &&
      !p.brief?.voiceover &&
      !p.brief?.script?.trim()
    )
      reasons.blueprint = "Narration requires a local model or a script.";
  }
  if (!speechReady(state, options))
    reasons.transcription =
      "Select an installed Whisper model and check whisper-cli.";
  if (
    !state.system.tools?.tesseract ||
    !["eng", "hin", "mar"].some((k) => state.models[k]?.installed)
  )
    reasons.ocr = "Install Tesseract and an OCR language pack.";
  const todo: string[] = p.pending || [];
  const blocked = todo.filter((k) => reasons[k]);
  const ready = todo.filter((k) => !reasons[k]);
  return { todo, blocked, ready, reasons };
}

export function Review({ p, state, options, active, analyze, go }: Data) {
  const { todo, blocked, ready, reasons } = remaining(p, state, options);
  const steps: string[] = p.applicable || [];
  if (!steps.length || !Object.keys(p.stages).length) return null;
  const done = steps.length - todo.length;
  return (
    <section className="workReview">
      <div className="row between wrap">
        <div className="row">
          <I.CircleCheck />
          <div>
            <b>
              {done} of {steps.length} steps complete
            </b>
            <small>
              {todo.length
                ? [
                    ready.length && ready.length + " available",
                    blocked.length &&
                      (blocked.length === 1
                        ? "1 needs setup"
                        : blocked.length + " need setup"),
                  ]
                    .filter(Boolean)
                    .join(" · ")
                : "All analysis files are up to date"}
            </small>
          </div>
        </div>
        <div className="row wrap">
          {!!blocked.length && (
            <button onClick={() => go("Model Manager")}>Model setup</button>
          )}
          {!!ready.length && (
            <button
              className="primary"
              disabled={!!active}
              onClick={() =>
                analyze([], {
                  fill_missing: true,
                  modules: steps.filter((k) => !reasons[k]),
                })
              }
            >
              <I.ScanLine />
              Finish available steps
            </button>
          )}
        </div>
      </div>
      <ProgressMeter
        done={done}
        total={steps.length}
        label="Analysis steps complete"
      />
      <details>
        <summary>Review steps</summary>
        <p>
          Includes all analysis modules for this file. Finishing reuses saved
          measurements and refreshes reports when inputs change.
        </p>
        {steps.map((k) => (
          <div className="row between item" key={k}>
            <div>
              <b>{labels[k]}</b>
              {todo.includes(k) && (
                <small>
                  {reasons[k] ||
                    p.stages[k]?.error ||
                    (p.stages[k]?.completed
                      ? "New analysis available"
                      : "Waiting for analysis")}
                </small>
              )}
            </div>
            <span className={blocked.includes(k) ? "warn" : "muted"}>
              {blocked.includes(k)
                ? "Setup needed"
                : ready.includes(k)
                  ? "Available"
                  : "Complete"}
            </span>
          </div>
        ))}
      </details>
    </section>
  );
}

export function Assets({ p, edit, active, copy, exportFile }: Data) {
  const [group, change] = useState("All categories");
  const [status, setStatus] = useState("All assets");
  const [limit, setLimit] = useState(24);
  const [saving, setSaving] = useState(false);
  const items: Data[] = p.assets;
  const collected = items.filter((x) => p.checklist[x.id]).length;
  const categories = [
    ...new Set(items.map((x) => x.category as string)),
  ].sort();
  const filtered = items.filter(
    (x) =>
      (group === "All categories" || x.category === group) &&
      (status === "All assets" ||
        !!p.checklist[x.id] === (status === "Collected")),
  );
  return (
    <>
      <section className="panel">
        <div className="row between wrap">
          <div>
            <h3>Production checklist</h3>
            <p>
              {collected} of {items.length} collected ·{" "}
              {items.length - collected} pending
            </p>
          </div>
          <div className="row wrap">
            {["Asset_Checklist.csv", "Asset_Prompts_Package.zip"].map(
              (name, i) =>
                p.exports.includes(name) && (
                  <button
                    disabled={!!active || saving}
                    key={name}
                    onClick={() => exportFile(name)}
                  >
                    <I.Download />
                    {i ? "Prompts ZIP" : "Checklist CSV"}
                  </button>
                ),
            )}
          </div>
        </div>
        <div className="row wrap">
          <Select
            label="Category"
            options={["All categories", ...categories]}
            value={group}
            change={(v) => {
              change(v);
              setLimit(24);
            }}
          />
          <Select
            label="Collection status"
            options={["All assets", "Pending", "Collected"]}
            value={status}
            change={(v) => {
              setStatus(v);
              setLimit(24);
            }}
          />
        </div>
      </section>
      {!filtered.length && (
        <p>
          {items.length
            ? "No assets match these filters."
            : "No asset evidence yet. Run the asset step after the visual script."}
        </p>
      )}
      <div className="cards assetGrid">
        {filtered.slice(0, limit).map((asset) => {
          const prompt = asset.audio_prompt || asset.image_prompt;
          return (
            <section className="panel stack" key={asset.id}>
              <div>
                <b>{asset.category}</b>
                <small>
                  {asset.id} · {time(asset.start)} – {time(asset.end)}
                </small>
              </div>
              <h3>{asset.description}</h3>
              <label className="check">
                <input
                  type="checkbox"
                  disabled={!!active || saving}
                  checked={!!p.checklist[asset.id]}
                  onChange={async (e) => {
                    setSaving(true);
                    try {
                      await edit({
                        pid: p.id,
                        action: "check",
                        key: asset.id,
                        value: e.target.checked,
                      });
                    } finally {
                      setSaving(false);
                    }
                  }}
                />
                Collected
              </label>
              <p>{prompt}</p>
              <details>
                <summary>Production notes</summary>
                <Details data={asset} />
              </details>
              <div className="row wrap">
                <button onClick={() => copy(prompt)}>
                  <I.Copy /> Copy prompt
                </button>
                <button onClick={() => download(asset.id + ".json", asset)}>
                  <I.Download /> JSON
                </button>
              </div>
            </section>
          );
        })}
      </div>
      {filtered.length > limit && (
        <button onClick={() => setLimit(limit + 24)}>
          Show more · {filtered.length - limit} remaining
        </button>
      )}
    </>
  );
}

export function parseTime(value: string) {
  const m = value
    .trim()
    .match(/^(?:(\d+):)?(\d+):([0-5]\d)(?:[.,](\d{1,3}))?$/);
  if (!m || (m[1] && Number(m[2]) > 59)) return undefined;
  return (
    ((Number(m[1] || 0) * 60 + Number(m[2])) * 60 + Number(m[3])) * 1000 +
    Number((m[4] || "").padEnd(3, "0"))
  );
}
