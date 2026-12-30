import { useEffect, useState } from "react";
import { api, BASE, Data, download, I, Select, time } from "./ui";
import { modelReady } from "./review";

type Content = {
  titles: string[];
  description: string;
  tags: string;
  hashtags: string;
};
const parts = ["description", "tags", "hashtags"] as const;
const label = {
  description: "Description",
  tags: "Tags",
  hashtags: "Hashtags",
};

function seoText(data: Content) {
  return [
    "YouTube SEO",
    "Title ideas\n" + data.titles.map((x, i) => i + 1 + ". " + x).join("\n"),
    ...parts.map((k) => label[k] + "\n" + data[k]),
  ].join("\n\n");
}

function CopyButton({ name, text, copy }: Data) {
  return (
    <button
      className="link"
      aria-label={"Copy " + name}
      onClick={() => copy(text)}
      disabled={!text.trim()}
    >
      <I.Copy /> Copy
    </button>
  );
}

export function SEOGenerator({
  p,
  options,
  state,
  go,
  notify,
  act,
  edit,
  active,
  exportFile,
}: Data) {
  const [topic, setTopic] = useState(p?.seo?.topic || "");
  const [keywords, setKeywords] = useState(p?.seo?.keywords || "");
  const [language, setLanguage] = useState(
    p?.seo?.language ||
      (options.report === "English" && /[ऀ-ॿ]/.test(p?.voice?.text || "")
        ? "Hindi"
        : options.report || "English"),
  );
  const [draft, setDraft] = useState<Data | undefined>(p?.seo);
  const [content, setContent] = useState<Content | undefined>(p?.seo?.content);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const aiReady = p && modelReady(state, options, true);
  const [engine, setEngine] = useState(
    aiReady && (p.seo?.engine === "Local AI" || (!p.seo && p.voice))
      ? "Local AI"
      : "Quick draft",
  );
  const saved = JSON.stringify(p?.seo);
  useEffect(() => {
    if (!saved || saved === "null") return;
    const value = JSON.parse(saved);
    setContent(value.content);
    setDraft(value);
    setError("");
  }, [saved]);
  const dirty =
    !!content && JSON.stringify(draft?.content) !== JSON.stringify(content);
  const generating = p && active?.project === p.id && active.kind === "seo";
  const disabled = busy || !!active;
  const hasSceneText = p?.scenes?.some(
    (s: Data) =>
      s.notes?.trim() ||
      s.typography?.length ||
      s.visual_description?.some((f: Data) => f.kind === "AI-inferred"),
  );
  const source = p?.voice
    ? "Full Script"
    : hasSceneText
      ? "Scene analysis"
      : p?.brief?.topic || p?.brief?.script
        ? "Recreation Blueprint"
        : "Topic only";
  const canGenerate =
    topic.trim() ||
    keywords.trim() ||
    p?.voice ||
    hasSceneText ||
    p?.brief?.topic ||
    p?.brief?.script;
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      notify("Copied to clipboard");
    } catch {
      notify("Select the text and copy it manually.");
    }
  };
  async function generate() {
    if (
      dirty &&
      !window.confirm("Replace your unsaved edits with a new draft?")
    )
      return;
    setBusy(true);
    setError("");
    const input = {
      topic,
      keywords,
      language,
      options: engine === "Local AI" ? options : null,
    };
    try {
      if (p) {
        const job = await act("/seo", input);
        if (job && dirty) setContent(draft?.content);
      } else {
        const result = await api("/seo", input);
        setDraft(result);
        setContent(result.content);
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const valid =
    content &&
    [...content.titles, ...parts.map((k) => content[k])].every((x) => x.trim());
  return (
    <div className="stack creator">
      <section className="panel stack creatorForm">
        <div className="row between wrap">
          <div className="row">
            <span className="creatorIcon">
              <I.Youtube />
            </span>
            <div>
              <h3>YouTube metadata</h3>
              <small>
                {p
                  ? source === "Topic only"
                    ? p.meta.audio
                      ? "Enter a topic or open Full Script to transcribe the audio."
                      : "Enter a topic or analyze scenes to use on-screen text."
                    : "Based on " + source + " · Saved on this Mac"
                  : "Draft from a topic or open a video to use its script."}
              </small>
            </div>
          </div>
          <button
            className="link"
            onClick={() =>
              go(
                p
                  ? p.meta.audio
                    ? "Full Script"
                    : "Scene Explorer"
                  : "New Analysis",
              )
            }
          >
            {p
              ? p.meta.audio
                ? "Full Script"
                : "Scene Explorer"
              : "Choose a video"}{" "}
            <I.ArrowRight />
          </button>
        </div>
        <div className="creatorFields">
          <label>
            Video topic
            <input
              value={topic}
              maxLength={180}
              onChange={(e) => setTopic(e.target.value)}
              placeholder={
                source === "Topic only"
                  ? "e.g. Mobile photography for beginners"
                  : "Auto from video · or type a focus topic"
              }
            />
          </label>
          <label>
            Focus keywords
            <input
              value={keywords}
              maxLength={400}
              onChange={(e) => setKeywords(e.target.value)}
              placeholder="Optional · separate with commas"
            />
          </label>
          <Select
            label="SEO language"
            value={language}
            options={["English", "Hindi", "Marathi"]}
            change={setLanguage}
          />
          {p && (
            <Select
              label="Writing mode"
              value={engine}
              options={["Quick draft", "Local AI"]}
              change={setEngine}
            />
          )}
        </div>
        <div className="row between wrap">
          <small className="creatorHelp">
            {engine === "Quick draft"
              ? "Uses your keywords and source wording. No live search data."
              : aiReady
                ? "Writes with " +
                  options.runtime +
                  " on this Mac. Review names and facts."
                : "Choose an installed text model or use Quick draft."}
          </small>
          {engine === "Local AI" && !aiReady ? (
            <button onClick={() => go("Model Manager")}>Model Manager</button>
          ) : (
            <button
              className="primary"
              disabled={!canGenerate || disabled}
              onClick={generate}
            >
              <I.Sparkles />
              {generating || busy
                ? "Writing…"
                : content
                  ? "Regenerate SEO"
                  : "Generate SEO"}
            </button>
          )}
        </div>
        {error && (
          <p role="alert" className="warn">
            {error}
          </p>
        )}
      </section>
      {content && draft && (
        <section className="panel stack seoResults">
          <div className="row between wrap">
            <div>
              <h3>Publishing draft</h3>
              <small>
                {draft.engine} · {draft.language} · {draft.source}
                {dirty ? " · Unsaved edits" : p ? " · Saved" : ""}
              </small>
            </div>
            <div className="row wrap">
              <button onClick={() => copy(seoText(content))}>
                <I.Copy />
                Copy all
              </button>
              <button
                onClick={() => download("YouTube_SEO.txt", seoText(content))}
              >
                <I.Download />
                TXT
              </button>
              {p &&
                (dirty ? (
                  <button
                    className="primary"
                    disabled={disabled || !valid}
                    onClick={() =>
                      edit({ pid: p.id, action: "seo", value: content })
                    }
                  >
                    <I.Check />
                    Save changes
                  </button>
                ) : (
                  <button
                    disabled={disabled}
                    onClick={() => exportFile("YouTube_SEO.md")}
                  >
                    <I.Download />
                    MD
                  </button>
                ))}
            </div>
          </div>
          <div className="seoTitles">
            <h4>Title ideas</h4>
            {content.titles.map((title, i) => (
              <div className="row titleIdea" key={i}>
                <span>{i + 1}</span>
                <input
                  dir="auto"
                  aria-label={"Title " + (i + 1)}
                  maxLength={100}
                  value={title}
                  disabled={generating}
                  onChange={(e) =>
                    setContent({
                      ...content,
                      titles: content.titles.map((t, k) =>
                        k === i ? e.target.value : t,
                      ),
                    })
                  }
                />
                <small>{title.length}/100</small>
                <CopyButton
                  name={"title " + (i + 1)}
                  text={title}
                  copy={copy}
                />
              </div>
            ))}
          </div>
          {parts.map((k) => (
            <div key={k}>
              <div className="row between">
                <h4>{label[k]}</h4>
                <div className="row">
                  <small>
                    {content[k].length}/{k === "description" ? 5000 : 500}
                  </small>
                  <CopyButton name={k} text={content[k]} copy={copy} />
                </div>
              </div>
              <textarea
                dir="auto"
                aria-label={label[k]}
                maxLength={k === "description" ? 5000 : 500}
                rows={k === "description" ? 5 : 2}
                value={content[k]}
                disabled={generating}
                onChange={(e) =>
                  setContent({ ...content, [k]: e.target.value })
                }
              />
            </div>
          ))}
          {!p && (
            <small>
              Copy or download your draft before leaving this page. Open a
              project to save future drafts with the video.
            </small>
          )}
        </section>
      )}
    </div>
  );
}

function promptText(row: Data) {
  return [
    row.scene_id,
    "Image prompt\n" + row.image,
    "Video prompt\n" + row.video,
  ].join("\n\n");
}

export function ScenePrompts({
  p,
  go,
  copy,
  seek,
  now,
  active,
  analyze,
  edit,
  exportFile,
  aiReady,
}: Data) {
  const defaults = {
    style: "Natural",
    ratio: "Original",
    direction: "",
    ...p.prompt_settings,
  };
  const [settings, setSettings] = useState<Data>(defaults);
  const [rows, setRows] = useState<Data[]>([]);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [attempt, retry] = useState(0);
  const dirty = Object.keys(defaults).some((k) => settings[k] !== defaults[k]);
  const scenes: Data[] = p.scenes;
  const ready = p.meta.video && scenes.length > 0;
  useEffect(() => {
    if (!ready) return;
    let stale = false;
    setError("");
    api("/projects/" + p.id + "/scene-prompts")
      .then((result) => {
        if (!stale) setRows(result);
      })
      .catch((e) => {
        if (!stale) setError(e.message);
      });
    return () => {
      stale = true;
    };
  }, [p, ready, attempt]);
  const analyzeScenes = (vision: boolean) =>
    analyze([], {
      mode: "Custom",
      fill_missing: true,
      modules: [
        "frames",
        "color",
        "ocr",
        "motion",
        ...(vision ? ["vision"] : []),
        "script",
      ],
    });
  if (!ready)
    return (
      <section className="panel creatorEmpty stack">
        <span className="creatorIcon">
          <I.Clapperboard />
        </span>
        <h3>
          {p.meta.video
            ? "Find scenes in this video"
            : "Choose a video with a picture track"}
        </h3>
        <p>
          {p.meta.video
            ? "Detect cuts and read frames, text, colors and motion. Each scene gets a still image prompt and a timed video prompt."
            : "This project only has audio. Open a video to generate visual prompts."}
        </p>
        <div className="row wrap">
          {p.meta.video ? (
            <>
              <button
                disabled={!!active}
                className="primary"
                onClick={() => analyzeScenes(false)}
              >
                <I.ScanLine />
                Analyze scenes
              </button>
              {aiReady && (
                <button disabled={!!active} onClick={() => analyzeScenes(true)}>
                  <I.Sparkles />
                  Analyze with local vision
                </button>
              )}
            </>
          ) : (
            <button onClick={() => go("New Analysis")}>Choose video</button>
          )}
        </div>
        {active?.project === p.id && (
          <small role="status">{active.stage}</small>
        )}
      </section>
    );
  const selected = Math.max(
    0,
    scenes.findIndex((s) => s.end_time_ms > now),
  );
  const scene = scenes[selected];
  const row = rows.find((r) => r.scene_id === scene.scene_id);
  const frame = (s: Data) =>
    s.reference_frames[Math.floor(s.reference_frames.length / 2)];
  const frameUrl = (s: Data) =>
    BASE +
    "/projects/" +
    p.id +
    "/files/frames/" +
    encodeURIComponent(frame(s).file);
  const visible = scenes.filter((s, i) =>
    [s.scene_id, time(s.start_time_ms), rows[i]?.image, rows[i]?.video]
      .join(" ")
      .toLowerCase()
      .includes(search.trim().toLowerCase()),
  );
  return (
    <div className="stack creator">
      <section className="panel stack promptStyle">
        <div className="row between wrap">
          <div>
            <h3>
              {scenes.length} {scenes.length === 1 ? "scene" : "scenes"} · Image
              & video prompts
            </h3>
            <small>
              Generated locally from the saved scene analysis. No media is
              uploaded.
            </small>
          </div>
          <div className="row wrap">
            <button
              disabled={!rows.length || !!error || dirty}
              onClick={() => copy(rows.map(promptText).join("\n\n"))}
            >
              <I.Copy />
              Copy all
            </button>
            <button
              disabled={!!active || dirty || !!error}
              onClick={() => exportFile("Scene_AI_Prompts.md")}
            >
              <I.Download />
              Download all MD
            </button>
          </div>
        </div>
        <div className="promptFields">
          <Select
            value={settings.style}
            label="Visual style"
            change={(style) => setSettings({ ...settings, style })}
            options={[
              "Natural",
              "Cinematic",
              "Documentary",
              "3D illustration",
              "Watercolor",
              "Motion graphics",
            ]}
          />
          <Select
            value={settings.ratio}
            label="Aspect ratio"
            change={(ratio) => setSettings({ ...settings, ratio })}
            options={["Original", "16:9", "9:16", "1:1", "4:5", "21:9"]}
          />
          <label>
            Creative direction
            <input
              placeholder="Optional · e.g. warm evening light"
              maxLength={250}
              value={settings.direction}
              onChange={(e) =>
                setSettings({ ...settings, direction: e.target.value })
              }
            />
          </label>
          <button
            className={dirty ? "primary" : ""}
            disabled={!!active || !dirty}
            onClick={() =>
              edit({ pid: p.id, action: "prompt_settings", value: settings })
            }
          >
            Apply to all
          </button>
        </div>
        {dirty && (
          <small className="warn">
            Apply your settings to update the prompts and saved report.
          </small>
        )}
      </section>
      {error ? (
        <div className="panel" role="alert">
          {error} <button onClick={() => retry(attempt + 1)}>Retry</button>
        </div>
      ) : !row ? (
        <p role="status">Preparing prompts…</p>
      ) : (
        <div className="promptWorkspace">
          <section className="panel promptNav">
            <input
              type="search"
              aria-label="Search scene prompts"
              placeholder="Find a scene…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <div className="promptList">
              {visible.map((s) => (
                <button
                  key={s.scene_id}
                  aria-label={"Prompts for " + s.scene_id}
                  aria-pressed={s === scene}
                  onClick={() => seek(s.start_time_ms)}
                >
                  {frame(s) && <img loading="lazy" alt="" src={frameUrl(s)} />}
                  <span>
                    <b>{s.scene_id}</b>
                    <small>{time(s.start_time_ms)}</small>
                  </span>
                </button>
              ))}
              {!visible.length && <small>No matching scenes</small>}
            </div>
          </section>
          <div className="stack promptBody">
            <section className="panel sceneFocus">
              {frame(scene) && (
                <img
                  src={frameUrl(scene)}
                  alt={"Reference for " + scene.scene_id}
                />
              )}
              <div className="stack">
                <div>
                  <h3>
                    {row.scene_id} · {row.ratio}
                  </h3>
                  <small>
                    {time(scene.start_time_ms)} – {time(scene.end_time_ms)} ·{" "}
                    {scene.duration_ms / 1000}s
                  </small>
                </div>
                <span className="promptSource">{row.source}</span>
                <div className="row wrap">
                  <button onClick={() => copy(promptText(row))}>
                    <I.Copy />
                    Copy both
                  </button>
                  <button onClick={() => go("Scene Explorer")} className="link">
                    View scene <I.ArrowRight />
                  </button>
                </div>
              </div>
            </section>
            {row.source !== "Visual analysis" && (
              <div className="row between wrap">
                <small className="creatorHelp">
                  {row.source === "Frame reference"
                    ? "Use the reference frame with these prompts or add scene notes."
                    : "These prompts use saved text and measurements. Vision can add subject and action details."}
                </small>
                {aiReady ? (
                  <button
                    className="link"
                    disabled={!!active}
                    onClick={() =>
                      analyze(["vision", "script"], {
                        mode: "Custom",
                        scene: row.scene_id,
                        modules: ["frames", "vision", "script"],
                        fill_missing: true,
                      })
                    }
                  >
                    <I.Sparkles />
                    Analyze this scene
                  </button>
                ) : (
                  <button className="link" onClick={() => go("Model Manager")}>
                    Set up vision
                  </button>
                )}
              </div>
            )}
            {(["image", "video"] as const).map((k) => (
              <section key={k} className="panel promptCard">
                <div className="row between wrap">
                  <h3 className="row">
                    {k === "image" ? <I.Image /> : <I.Video />}
                    {k === "image" ? "Image" : "Video"} prompt
                  </h3>
                  <CopyButton name={k + " prompt"} text={row[k]} copy={copy} />
                </div>
                <p dir="auto">{row[k]}</p>
              </section>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
