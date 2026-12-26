import { useState } from "react";
import { BASE, Data, I, time, Select } from "./ui";

export function MaterialDownload({ p, exportFile, active }: Data) {
  const name = "Extracted_Assets.zip";
  if (!p.exports.includes(name)) return null;
  return (
    <button
      className="primary"
      disabled={!!active}
      onClick={() => exportFile(name)}
    >
      <I.Download /> Download all assets
    </button>
  );
}

export function MaterialLibrary(props: Data) {
  const { p, seek, go, analyze, active, copy, configure } = props;
  const [type, setType] = useState("Scene previews");
  const [limit, setLimit] = useState(18);
  const [filter, setFilter] = useState("");
  const files = BASE + "/projects/" + p.id + "/files/";
  const scenes: Data[] = p.scenes;
  const frames = scenes.flatMap((s) =>
    s.reference_frames.map((f: Data) => ({ ...f, scene: s })),
  );
  const samples = scenes
    .flatMap((s) =>
      s.typography.map((x: Data) => ({
        ...x,
        scene: s,
        file: s.reference_frames.find((f: Data) => f.time === x.time)?.file,
      })),
    )
    .filter((x) => x.file);
  const previews = scenes
    .filter((s) => s.reference_frames.length)
    .map((s) => ({
      ...s.reference_frames[Math.floor(s.reference_frames.length / 2)],
      scene: s,
    }));
  const audio = p.stages.audio?.completed;
  const rows =
    type === "Text samples"
      ? samples
      : type === "All frames"
        ? frames
        : previews;
  const matches = rows.filter((x) =>
    [
      x.scene.scene_id,
      x.text || "",
      time(x.time),
      ...x.scene.color_palette.map((c: Data) => c.hex),
    ]
      .join(" ")
      .toLowerCase()
      .includes(filter.trim().toLowerCase()),
  );
  const missing = [
    "frames",
    "ocr",
    "color",
    "audio",
    "sound",
    "script",
    "assets",
  ].filter((k) => p.pending.includes(k));
  return (
    <div className="stack">
      <section className="panel stack">
        <div className="row between wrap">
          <div>
            <h3>Reference materials</h3>
            <small>
              {frames.length} sampled frames · {samples.length} text samples
              {audio ? " · Mixed audio" : ""}
            </small>
          </div>
          <MaterialDownload {...props} />
        </div>
        <p>
          The ZIP includes available frames, text crops, palettes, mixed audio,
          script, subtitles, prompts and checklist. Samples contain the visible
          background and original audio mix. Use material you have permission to
          reuse.
        </p>
        <div className="row wrap">
          {missing.length > 0 && (
            <button
              disabled={!!active}
              onClick={() =>
                analyze([], {
                  mode: "Custom",
                  fill_missing: true,
                  modules: missing,
                })
              }
            >
              <I.ScanLine /> Extract missing assets
            </button>
          )}
          {audio && (
            <a
              className="btn"
              href={files + "audio/speech.wav"}
              download="Mixed_track_16kHz.wav"
            >
              <I.AudioLines /> Mixed WAV
            </a>
          )}
          <button onClick={() => go("Asset Prompts")}>
            <I.Boxes /> Production checklist
          </button>
        </div>
      </section>
      {frames.length > 0 ? (
        <section>
          <div className="row between wrap">
            <div className="row wrap">
              <Select
                label="Browse materials"
                value={type}
                options={["Scene previews", "All frames", "Text samples"]}
                change={(v) => {
                  setType(v);
                  setLimit(18);
                  setFilter("");
                }}
              />
              <small>{matches.length} results</small>
            </div>
            <input
              className="search"
              type="search"
              placeholder={
                type === "Text samples"
                  ? "Search recognized text"
                  : "Scene, time or color"
              }
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                setLimit(18);
              }}
            />
          </div>
          <div className="cards materialGrid">
            {matches.slice(0, limit).map((item, i) => {
              const frame = files + "frames/" + item.file;
              const scene = item.scene;
              return (
                <section className="panel stack" key={type + i + item.file}>
                  <button
                    className="bare materialImage"
                    title="Inspect frame"
                    onClick={() => {
                      seek(item.time);
                      go("Frame Inspector");
                    }}
                  >
                    <img
                      loading="lazy"
                      src={frame}
                      alt={scene.scene_id + " at " + time(item.time)}
                    />
                    {item.box && (
                      <span
                        style={{
                          left: (item.box[0] * 100) / item.canvas[0] + "%",
                          top: (item.box[1] * 100) / item.canvas[1] + "%",
                          width: (item.box[2] * 100) / item.canvas[0] + "%",
                          height: (item.box[3] * 100) / item.canvas[1] + "%",
                        }}
                      />
                    )}
                  </button>
                  <div className="row between">
                    <b>{scene.scene_id}</b>
                    <small>{time(item.time)}</small>
                  </div>
                  {item.text ? (
                    <button
                      className="link"
                      title="Copy detected text"
                      dir="auto"
                      onClick={() => copy(item.text)}
                    >
                      <I.Copy />
                      {item.text}
                    </button>
                  ) : (
                    <div className="row wrap">
                      {scene.color_palette
                        .slice(0, 6)
                        .map((c: Data, j: number) => (
                          <button
                            key={j}
                            title={"Copy scene color " + c.hex}
                            className="swatch"
                            style={{ background: c.hex }}
                            onClick={() => copy(c.hex)}
                          />
                        ))}
                    </div>
                  )}
                  <a
                    className="btn"
                    href={frame}
                    download={scene.scene_id + "-" + item.file}
                  >
                    <I.Download /> Save frame
                  </a>
                </section>
              );
            })}
          </div>
          {matches.length === 0 && (
            <p>
              No matching samples. Try another filter or check the OCR step.
            </p>
          )}
          {matches.length > limit && (
            <button onClick={() => setLimit(limit + 18)}>Show more</button>
          )}
        </section>
      ) : (
        configure
      )}
    </div>
  );
}
