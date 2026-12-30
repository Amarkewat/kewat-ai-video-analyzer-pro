import { ScenePrompts } from "./creator";
import { SoundMap } from "./sound";
import { MaterialLibrary, MaterialDownload } from "./materials";
import { ExportCenter } from "./exports";
import { Review, Assets, modelReady, speechReady, parseTime } from "./review";
import React, { useEffect, useRef, useState } from "react";
import { VoiceScript } from "./voice";
import { BASE, Data, I, time, Details, Select, download, groups } from "./ui";
const categories = [
  "Tutorial",
  "YouTube",
  "YouTube Shorts",
  "Instagram Reels",
  "Educational",
  "MCQ quiz",
  "Faceless",
  "Documentary",
  "Cinematic",
  "Product advertisement",
  "Motion graphics explainer",
];
const panes: Data = {
  "Motion Graphics": "motion_graphics",
  "Visual Effects": "visual_effects",
  Typography: "typography",
  Cinematography: "camera_analysis",
  "Editing Techniques": "editing_techniques",
  "Audio Analysis": "audio_analysis",
  "Color Grading": "grading",
};
const fields: Data = {
  Summary: ["visual_description", "inferred_elements"],
  "Detailed document": [
    "visual_description",
    "inferred_elements",
    "camera_analysis",
    "editing_techniques",
    "typography",
    "caption_styles",
    "motion_graphics",
    "visual_effects",
    "audio_analysis",
    "recreation_instructions",
    "limitations",
  ],
  "Micro-timeline": ["visual_events"],
  "Layer breakdown": ["estimated_layers"],
  "Production guide": ["recreation_instructions", "asset_requirements"],
  "AI editor": [
    "recreation_instructions",
    "motion_graphics",
    "estimated_layers",
  ],
};
const modes = [
  "Summary",
  "Table",
  "Scene cards",
  "Detailed document",
  "Micro-timeline",
  "Storyboard",
  "Layer breakdown",
  "Production guide",
  "AI editor",
];
const downloads: Data = {
  "Visual Script": "Visual_Script.md",
  "Motion Graphics": "Motion_Graphics.md",
  "Visual Effects": "Visual_Effects.md",
  Typography: "Typography.md",
  Cinematography: "Cinematography.md",
  "Editing Techniques": "Editing_Techniques.md",
  "Audio Analysis": "Sound_Design.md",
  "Color Grading": "Color_Grading.md",
  Transcription: "Complete_Transcription.txt",
  "Scene Explorer": "Scene_Analysis.json",
};
export function Workspace({
  view,
  go,
  project: p,
  session,
  state,
  options,
  analyze,
  act,
  edit,
  exportFile,
  notify,
  config,
  active,
}: Data) {
  const [now, N] = useState(0),
    [mode, M] = useState("Detailed document"),
    [q, Q] = useState(""),
    [show, C] = useState(false),
    [fallback, F] = useState(false),
    [playing, G] = useState(false),
    [brief, B] = useState<Data>(p.brief),
    [question, H] = useState(""),
    [transcript, T] = useState("Exact"),
    [inspect, A] = useState("Overview"),
    [picked, K] = useState(""),
    [profile, R] = useState<Data>({});
  const ref = useRef<HTMLVideoElement>(null);
  const base = BASE + "/projects/" + p.id,
    url = (f: string) => base + "/files/" + f,
    img = (x: Data) => url("frames/" + x.file);
  const scenes = p.scenes,
    index = Math.max(
      0,
      scenes.findIndex((s: Data) => s.end_time_ms > now),
    ),
    s = scenes[index],
    fs = s?.reference_frames || [],
    duration = p.meta.duration_ms;
  const seek = (t: number) => {
    N(t);
    if (ref.current) ref.current.currentTime = t / 1000;
  };
  useEffect(() => {
    Q("");
    C(false);
    A("Overview");
  }, [view]);
  useEffect(() => {
    B(p.brief);
    N(0);
    F(false);
  }, [p.id]);
  useEffect(() => {
    if (!playing || !fallback || ref.current) return;
    const interval = setInterval(
      () => N((n) => (n + 250 >= duration ? (G(false), 0) : n + 250)),
      250,
    );
    return () => clearInterval(interval);
  }, [playing, fallback, duration]);
  const copy = async (data: any) => {
    await navigator.clipboard.writeText(
      typeof data === "string" ? data : JSON.stringify(data, null, 2),
    );
    notify("Copied to clipboard");
  };
  const editData = (action: string, i: number, old: string, msg: string) => {
    let value = prompt(msg, old);
    if (value !== null) edit({ pid: p.id, action, index: i, value });
  };
  const text = (w: Data) => (transcript === "Clean" ? w.clean : w.text);
  const words =
    transcript === "Translated"
      ? p.english
      : transcript === "Subtitle-ready"
        ? (p.subtitles ?? p.transcript)
        : p.transcript;
  const at = parseTime(q);
  const relevant = scenes.filter((z: Data) =>
    at !== undefined
      ? z.start_time_ms <= at && at < z.end_time_ms
      : !q.trim() ||
        JSON.stringify([
          z.scene_id,
          z.transcript_segments,
          z.typography,
          z.visual_description,
          z.notes,
        ])
          .toLowerCase()
          .includes(q.trim().toLowerCase()),
  );
  const search = (
    <input
      type="search"
      placeholder="Search text or scenes"
      value={q}
      onChange={(e) => Q(e.target.value)}
    />
  );
  const timeBtn = (t: number) => (
    <button className="timestamp" onClick={() => seek(t)}>
      {time(t)}
    </button>
  );
  const empty = <p>No supporting evidence in this interval.</p>;
  function evidence(data: any) {
    return !data || !Object.keys(data).length ? (
      empty
    ) : (
      <Details data={data} seek={seek} />
    );
  }
  function palette(list: Data[]) {
    return (
      <div className="chips">
        {list.map((c) => (
          <button
            key={c.hex}
            title={c.percent + "%"}
            onClick={() => copy(c.hex)}
          >
            <span style={{ background: c.hex }} className="swatch" />
            {c.hex}
          </button>
        ))}
      </div>
    );
  }
  const scenesGrid = (
    <div className="cards">
      {relevant.map((z: Data) => (
        <button
          className="sceneCard"
          key={z.scene_id}
          onClick={() => seek(z.start_time_ms)}
        >
          {z.reference_frames.length > 0 && (
            <img
              loading="lazy"
              src={img(
                z.reference_frames[Math.floor(z.reference_frames.length / 2)],
              )}
            />
          )}
          <b>
            {z.scene_id} · {time(z.start_time_ms)}
          </b>
          <p>
            {z.visual_description[0]?.text ||
              z.transcript_segments[0]?.text ||
              z.method}
          </p>
        </button>
      ))}
    </div>
  );
  const aiReady = modelReady(state, options);
  const textReady = modelReady(state, options, true);
  const configure = (
    <>
      <div className="row between">
        <button onClick={() => C(!show)}>
          <I.SlidersHorizontal />
          {options.mode} settings
        </button>
        <div className="row wrap">
          {["Transcription", "Visual Script"].includes(view) &&
            p.meta.audio && (
              <button
                className="scriptShortcut"
                onClick={() => go("Full Script")}
              >
                <I.FileText />
                Full Script
              </button>
            )}
          {["Visual Script", "Scene Explorer"].includes(view) &&
            p.meta.video && (
              <button onClick={() => go("Scene to AI Prompt")}>
                <I.Clapperboard /> Scene to AI Prompt
              </button>
            )}
          {downloads[view] && p.exports.includes(downloads[view]) && (
            <button onClick={() => exportFile(downloads[view])}>
              <I.Download /> Download{" "}
              {downloads[view].split(".").pop().toUpperCase()}
            </button>
          )}
          <button
            className="primary"
            disabled={!!active}
            onClick={() => analyze()}
          >
            <I.ScanLine />
            {s ? "Resume analysis" : "Analyze reference"}
          </button>
        </div>
      </div>
      {show && (
        <section className="panel">
          {config}
          <h4>Individual modules</h4>
          <div className="chips">
            {(p.applicable || session.stages).map((key: string) => (
              <button
                key={key}
                title="Rerun this stage"
                onClick={() =>
                  analyze([key], {
                    mode: "Custom",
                    modules: ["script", "assets"],
                  })
                }
              >
                {p.stages[key]?.error
                  ? "⚠ "
                  : !p.pending?.includes(key)
                    ? "✓ "
                    : ""}
                {key} <I.RotateCcw />
              </button>
            ))}
          </div>
          <Details data={p.meta} />
        </section>
      )}
      <Review {...{ p, state, options, active, analyze, go }} />
    </>
  );
  const player = (
    <div className="player">
      <div className="stage">
        {fallback && p.meta.video && (
          <img src={base + "/fallback/" + Math.floor(now / 250) * 250} />
        )}
        {(!fallback || p.stages.audio) && (
          <video
            ref={ref}
            className={fallback ? "backup" : ""}
            key={base + fallback}
            controls
            preload="metadata"
            src={fallback ? url("audio/speech.wav") : base + "/media"}
            onError={() => F(true)}
            onLoadedMetadata={(e) => {
              if (now > 0) e.currentTarget.currentTime = now / 1000;
            }}
            onTimeUpdate={(e) =>
              N(
                Math.min(
                  duration - 1,
                  Math.round(e.currentTarget.currentTime * 1000),
                ),
              )
            }
          />
        )}
        {fallback && !p.stages.audio && (
          <button onClick={() => G(!playing)}>
            {playing ? "Pause" : "Play sampled frames"}
          </button>
        )}
      </div>
      <div className="row between timeline">
        <button
          disabled={index <= 0}
          onClick={() => seek(scenes[index - 1].start_time_ms)}
        >
          ‹
        </button>
        <span>{time(now)}</span>
        <input
          type="range"
          min="0"
          max={duration - 1}
          value={now}
          onChange={(e) => seek(+e.target.value)}
          aria-label="Seek reference"
        />
        <span>{time(duration)}</span>
        <button
          disabled={index >= scenes.length - 1}
          onClick={() => seek(scenes[index + 1].start_time_ms)}
        >
          ›
        </button>
      </div>
      <div className="markers">
        {scenes.map((x: Data) => (
          <button
            key={x.scene_id}
            title={x.scene_id + " · " + time(x.start_time_ms)}
            style={{ width: (100 * x.duration_ms) / duration + "%" }}
            className={s === x ? "here" : ""}
            onClick={() => seek(x.start_time_ms)}
          />
        ))}
      </div>
      {fallback && (
        <small>Sampled playback for an unsupported browser codec.</small>
      )}
      {s && view !== "Minute Timeline" && (
        <div className="row between segment">
          <span>
            {s.scene_id} · {s.method}
          </span>
          {index > 0 && (
            <button
              onClick={() =>
                editData(
                  "boundary",
                  index,
                  s.start_time_ms,
                  "Correct scene start in milliseconds",
                )
              }
            >
              Correct boundary
            </button>
          )}
        </div>
      )}
    </div>
  );
  const side = (
    <div className="sceneList">
      <h4>Scenes · {scenes.length}</h4>
      {search}
      {relevant.map((z: Data) => (
        <button
          className={"scene " + (z === s ? "current" : "")}
          key={z.scene_id}
          onClick={() => seek(z.start_time_ms)}
        >
          {z.reference_frames.length > 0 && (
            <img loading="lazy" src={img(z.reference_frames[0])} />
          )}
          <div>
            {z.scene_id}
            <small>{time(z.start_time_ms)}</small>
          </div>
        </button>
      ))}
    </div>
  );
  const inspector = s && (
    <div className="inspector">
      <Select
        value={inspect}
        change={A}
        options={[
          "Overview",
          "Motion Graphics",
          "Typography",
          "Audio Analysis",
          "Recreation",
        ]}
      />
      {inspect === "Overview" ? (
        <>
          {palette(s.color_palette)}
          {evidence(s.visual_description)}
          {evidence(s.inferred_elements)}
          <p>{s.limitations[0]}</p>
        </>
      ) : (
        evidence(s[panes[inspect] || "recreation_instructions"])
      )}
    </div>
  );
  const setBrief = (key: string, v: any) => B({ ...brief, [key]: v });
  const choose = (label: string, key: string, list: string[]) => (
    <Select
      label={label}
      value={brief[key] ?? list[0]}
      options={list}
      change={(x) => setBrief(key, x)}
    />
  );
  const saveBlueprint = () =>
    act("/blueprint", {
      ...{ category: "Tutorial", mode: "Reference-inspired", editor: "Codex" },
      ...brief,
      options,
    });
  const voiceover = state.projects.filter(
    (x: Data) => x.id !== p.id && x.meta.audio,
  );
  const production = view === "Recreation Blueprint";

  if (view === "Full Script" || view === "Minute Timeline")
    return (
      <VoiceScript
        key={p.id + view}
        ready={speechReady(state, options)}
        {...{
          view,
          p,
          now,
          seek,
          player,
          copy,
          exportFile,
          active,
          go,
          analyze,
        }}
      />
    );

  if (view === "Scene to AI Prompt")
    return (
      <ScenePrompts
        key={p.id}
        {...{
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
        }}
      />
    );
  if (view === "Asset Library")
    return (
      <MaterialLibrary
        key={p.id}
        {...{ p, seek, go, analyze, active, copy, exportFile, configure }}
      />
    );
  if (view === "Export Center")
    return (
      <ExportCenter
        key={p.id}
        {...{ p, go, active, copy, exportFile, notify }}
      />
    );
  if (view === "AI Skills")
    return !s ? (
      <div className="stack">{configure}</div>
    ) : (
      <div className="stack">
        <div className="row">
          <button onClick={() => exportFile("Claude_Skills.zip")}>
            Claude Code ZIP
          </button>
          <button onClick={() => exportFile("Codex_Skills.zip")}>
            Codex ZIP
          </button>
          <button
            className="primary"
            onClick={() => exportFile("Complete_AI_Editing_Skills.zip")}
          >
            All skills
          </button>
        </div>
        <div className="cards">
          {Object.entries(session.skills).map(([name, body]: any) => (
            <section className="panel" key={name}>
              <h4 className="capitalize">{name.replaceAll("-", " ")}</h4>
              <p>{body}</p>
              <div className="row">
                <button onClick={() => exportFile(name + ".md")}>
                  SKILL.md
                </button>
                <button onClick={() => exportFile(name + ".zip")}>ZIP</button>
              </div>
            </section>
          ))}
        </div>
      </div>
    );
  if (view === "Style Library")
    return (
      <div className="stack">
        <p>
          Select measured traits across references to use in this project's
          blueprint.
        </p>
        <div className="cards">
          {state.projects
            .filter((z: Data) => z.profile)
            .map((z: Data) => (
              <section key={z.id} className="panel">
                <h3>{z.name}</h3>
                {Object.entries(z.profile).map(([key, v]: any) => (
                  <label key={key} className="check item">
                    <input
                      type="checkbox"
                      checked={profile[key]?.id === z.id}
                      onChange={(e) =>
                        R({
                          ...profile,
                          [key]: e.target.checked ? { id: z.id, v } : null,
                        })
                      }
                    />
                    <div>
                      <b>{key}</b>
                      <Details data={v} />
                    </div>
                  </label>
                ))}
              </section>
            ))}
        </div>
        <button
          disabled={!Object.values(profile).some(Boolean)}
          onClick={() => {
            act("/blueprint", {
              ...brief,
              profile: Object.fromEntries(
                Object.entries(profile)
                  .filter(([, x]) => x)
                  .map(([k, x]) => [k, x.v]),
              ),
            });
            go("Recreation Blueprint");
          }}
        >
          Apply selected traits
        </button>
      </div>
    );
  if (production)
    return (
      <div className="stack">
        <section className="panel stack">
          <div className="formgrid">
            {[
              ["Topic", "topic"],
              ["Target audience", "audience"],
              ["Brand name", "brand"],
              ["Brand colors", "colors"],
              ["Logo reference", "logo"],
              ["Duration in seconds", "duration"],
            ].map(([label, k]) => (
              <label key={k}>
                {label}
                <input
                  type={k === "duration" ? "number" : "text"}
                  value={brief[k] || ""}
                  onChange={(e) =>
                    setBrief(
                      k,
                      k === "duration" ? +e.target.value : e.target.value,
                    )
                  }
                />
              </label>
            ))}
            {choose("Category", "category", categories)}
            {choose("Style", "mode", [
              "Reference-inspired",
              "Simplified",
              "Professional",
              "Cinematic",
              "Educational",
              "Motion graphics-focused",
              "Faceless",
              "Custom",
            ])}
            {choose("Target language", "language", [
              "English",
              "Hindi",
              "Marathi",
              "Hinglish",
            ])}
            {choose("Aspect ratio", "ratio", [
              "16:9",
              "9:16",
              "1:1",
              "4:5",
              "2.39:1",
            ])}
            {choose("Editor", "editor", session.editors)}
            <label>
              New voiceover project
              <select
                value={brief.voiceover || ""}
                onChange={(e) => setBrief("voiceover", e.target.value)}
              >
                <option value="">Estimated timing</option>
                {voiceover.map((x: Data) => (
                  <option value={x.id} key={x.id}>
                    {x.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="check">
            <input
              type="checkbox"
              checked={!!brief.generate_narration}
              onChange={(e) => setBrief("generate_narration", e.target.checked)}
            />{" "}
            Draft original narration with the local model when no script or
            voiceover is supplied
          </label>
          <label>
            Original script
            <textarea
              rows={4}
              id="original-script"
              placeholder="Paste your new script or select a transcribed voiceover above"
              value={brief.script || ""}
              onChange={(e) => setBrief("script", e.target.value)}
            />
          </label>
          <div className="formgrid">
            {[
              "Editing",
              "Animation",
              "Captions",
              "Transitions",
              "B-roll",
              "Complexity",
              "Sound",
              "Cinematic",
            ].map((k) => (
              <label key={k}>
                {k} · {brief.intensity?.[k] ?? 50}
                <input
                  type="range"
                  value={brief.intensity?.[k] ?? 50}
                  onChange={(e) =>
                    setBrief("intensity", {
                      ...brief.intensity,
                      [k]: +e.target.value,
                    })
                  }
                />
              </label>
            ))}
          </div>
          <button
            className="primary"
            disabled={!!active || !s}
            onClick={saveBlueprint}
          >
            Generate instructions
          </button>
        </section>
        {p.blueprint.scenes && (
          <section className="panel">
            <div className="row between">
              <h3>Production document</h3>
              <button onClick={() => exportFile("Recreation_Blueprint.pdf")}>
                Download PDF
              </button>
            </div>
            {p.blueprint.original_voiceover && (
              <div className="narrationDraft">
                <h4>Voiceover draft</h4>
                <small>
                  Check the wording, facts and pacing before recording.
                </small>
                <p dir="auto">{p.blueprint.original_voiceover}</p>
                <div className="row wrap">
                  <button
                    onClick={() => {
                      setBrief("script", p.blueprint.original_voiceover);
                      document.getElementById("original-script")?.focus();
                    }}
                  >
                    <I.Pencil />
                    Use in script field
                  </button>
                  <button onClick={() => copy(p.blueprint.original_voiceover)}>
                    <I.Copy />
                    Copy voiceover
                  </button>
                  <button
                    onClick={() =>
                      download(
                        "Voiceover_Draft.txt",
                        p.blueprint.original_voiceover,
                      )
                    }
                  >
                    <I.Download />
                    Save voiceover
                  </button>
                </div>
              </div>
            )}
            <button onClick={() => copy(p.blueprint.master_prompt)}>
              Copy editor prompt
            </button>
            <button
              onClick={() => download("Production_Blueprint.json", p.blueprint)}
            >
              Download JSON
            </button>
            <Details data={p.blueprint} />
          </section>
        )}
      </div>
    );
  if (view === "AI Assistant")
    return (
      <div className="stack">
        <section className="panel stack">
          <h3>Local assistant</h3>
          {!textReady && (
            <p className="warn">
              Set up a model for generated answers. You can search saved scene
              evidence offline below.
            </p>
          )}
          <p>
            Local assistant · {options.runtime} · Uses saved scene evidence.
            Include a timestamp to focus on a specific section.
          </p>
          {p.chat.map((msg: Data, i: number) => (
            <div key={i}>
              <b>{msg.question}</b>
              <p dir="auto">{msg.answer}</p>
              <div className="row wrap">
                {msg.scene && (
                  <button
                    className="link"
                    onClick={() => {
                      seek(msg.at);
                      go("Visual Script");
                    }}
                  >
                    <I.Play /> {msg.scene} · {time(msg.at)}
                  </button>
                )}
                <button className="link" onClick={() => copy(msg.answer)}>
                  <I.Copy />
                  Copy answer
                </button>
              </div>
            </div>
          ))}
          <div className="row wrap">
            {[
              "Explain motion",
              "Describe the captions",
              "List the layers",
              "Suggest sound cues",
            ].map((topic) => (
              <button
                key={topic}
                onClick={() =>
                  H(
                    topic +
                      " at " +
                      time(now) +
                      " using only the measured scene evidence.",
                  )
                }
              >
                {topic}
              </button>
            ))}
          </div>
          <textarea
            value={question}
            rows={3}
            onChange={(e) => H(e.target.value)}
            placeholder="Explain the animation at 00:15"
          />
          <button
            className="primary"
            disabled={!textReady || !s || !question.trim() || !!active}
            onClick={() => {
              act("/assistant", { question, options, at: now });
              H("");
            }}
          >
            Ask local model
          </button>
          <button onClick={() => go("Model Manager")}>Check model</button>
        </section>
        <section className="panel stack">
          <div>
            <h3>Saved evidence</h3>
            <p>
              Search a phrase, scene ID or timestamp. These results come
              directly from the project.
            </p>
          </div>
          <input
            type="search"
            aria-label="Search saved evidence"
            value={q}
            onChange={(e) => Q(e.target.value)}
            placeholder="Try S002, 00:12.500 or a spoken phrase"
          />
          {q.trim() && !relevant.length && <p>No matching scene.</p>}
          {(q.trim() ? relevant.slice(0, 20) : s ? [s] : []).map((z: Data) => (
            <article key={z.scene_id}>
              <div className="row between wrap">
                <b>
                  {z.scene_id} · {time(z.start_time_ms)} – {time(z.end_time_ms)}
                </b>
                <button
                  onClick={() => {
                    seek(at ?? z.start_time_ms);
                    go("Visual Script");
                  }}
                >
                  Open scene <I.ArrowRight />
                </button>
              </div>
              <p>{z.transcript_segments.map((x: Data) => x.text).join(" ")}</p>
              {z.typography.length > 0 && (
                <p>
                  On screen ·{" "}
                  {Array.from(
                    new Set(z.typography.map((x: Data) => x.text)),
                  ).join(" · ")}
                </p>
              )}
              <details>
                <summary>Measurements and suggestions</summary>
                <Details
                  data={{
                    motion: z.motion_graphics,
                    sound: z.audio_analysis,
                    steps: z.recreation_instructions,
                  }}
                />
              </details>
            </article>
          ))}
          {q.trim() && relevant.length > 20 && (
            <small>
              Showing the first 20 matches. Narrow your search to see more
              specific results.
            </small>
          )}
        </section>
      </div>
    );
  if (view === "Asset Prompts")
    return (
      <div className="stack">
        {configure}
        <div className="row wrap">
          <button onClick={() => go("Asset Library")}>
            <I.Image />
            Browse extracted assets
          </button>
          <MaterialDownload {...{ p, active, exportFile }} />
        </div>
        <Assets key={p.id} {...{ p, edit, active, copy, exportFile }} />
      </div>
    );
  const panel = panes[view];
  return (
    <div className="stack">
      {configure}
      <section className="studio">
        {side}
        {player}
        {inspector}
      </section>
      {view === "Audio Analysis" && (
        <SoundMap key={p.id} {...{ p, now, seek, active, exportFile }} />
      )}
      {view === "Transcription" ? (
        <section className="panel stack">
          <div className="row wrap">
            {search}
            <Select
              value={transcript}
              change={T}
              options={[
                "Exact",
                "Clean",
                "Subtitle-ready",
                "Translated",
                "Voiceover",
              ]}
            />
            <button onClick={() => copy(words.map(text).join("\n"))}>
              Copy all
            </button>
            {transcript === "Clean" && words.length > 0 && (
              <button
                onClick={() =>
                  download(
                    "Clean_Script.txt",
                    words.map(text).filter(Boolean).join(" "),
                  )
                }
              >
                <I.Download />
                Clean TXT
              </button>
            )}
            <button onClick={() => exportFile("Subtitles.srt")}>SRT</button>
            <button onClick={() => exportFile("Subtitles.vtt")}>VTT</button>
          </div>
          {["Exact", "Clean"].includes(transcript) &&
            p.transcript.length > 0 && (
              <details className="voiceReview">
                <summary>
                  Speaker labels · review a two-person conversation
                </summary>
                <p>
                  Compare pitch and tone across at least six clear passages.
                  Voice A and Voice B are tentative groups. A change in delivery
                  or background sound can mislead this check. Listen and correct
                  the labels below. Full Script stays plain.
                </p>
                <div className="row wrap">
                  <button disabled={!!active} onClick={() => act("/speakers")}>
                    <I.AudioLines />
                    Suggest two voices
                  </button>
                  <button
                    disabled={!!active}
                    onClick={() => exportFile("Speaker_Transcript.csv")}
                  >
                    <I.Download />
                    Speaker CSV
                  </button>
                </div>
              </details>
            )}
          {transcript === "Translated" && (
            <button
              disabled={!!active}
              onClick={() => analyze(["transcription"], { translate: true })}
            >
              Translate locally to English
            </button>
          )}
          {transcript === "Voiceover" ? (
            <>
              <p>
                Use the production guide to write a new narration with similar
                pacing.
              </p>
              <Details data={p.profile.voiceover} seek={seek} />
              {p.blueprint.original_voiceover && (
                <p>{p.blueprint.original_voiceover}</p>
              )}
              <button onClick={() => go("Recreation Blueprint")}>
                Create voiceover script
              </button>
            </>
          ) : (
            words.map(
              (w: Data, i: number) =>
                text(w).toLowerCase().includes(q.toLowerCase()) && (
                  <div
                    key={i}
                    className={
                      "speech row " +
                      (w.start <= now && w.end > now ? "current" : "")
                    }
                  >
                    {timeBtn(w.start)}
                    <div className="flex-1">
                      <div style={{ whiteSpace: "pre-line" }}>{text(w)}</div>
                      {w.raw && w.raw !== w.text && (
                        <details>
                          <summary>Original recognition</summary>
                          <p dir="auto">{w.raw}</p>
                        </details>
                      )}
                      <small>
                        {[
                          w.language,
                          w.speaker_label &&
                            w.speaker_label +
                              (w.speaker_method === "Manual"
                                ? ""
                                : " · Estimated"),
                          w.timing,
                          w.speaker != null ? "Channel " + w.speaker : "",
                          w.review_wrap ? "Review line length" : "",
                          w.uncertain ? "Uncertain" : "",
                          w.filler ? "Filler" : "",
                          w.repeated ? "Repeated" : "",
                          w.edited ? "Edited" : "",
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </small>
                      {!w.edited && w.words?.length > 0 && (
                        <details>
                          <summary>Word timings</summary>
                          {w.words.map((a: Data, j: number) => (
                            <button
                              className="timestamp"
                              title={time(a.start)}
                              key={j}
                              onClick={() => seek(a.start)}
                            >
                              {a.text}
                            </button>
                          ))}
                        </details>
                      )}
                    </div>
                    <button onClick={() => copy(text(w))}>
                      <I.Copy />
                    </button>
                    {transcript !== "Translated" &&
                      transcript !== "Subtitle-ready" && (
                        <>
                          <button
                            title="Set speaker label"
                            disabled={!!active}
                            onClick={() =>
                              editData(
                                "speaker",
                                i,
                                w.speaker_label || "",
                                "Speaker for this passage. Leave blank to clear.",
                              )
                            }
                          >
                            <I.Mic />
                          </button>
                          <button
                            title="Edit segment"
                            onClick={() =>
                              editData(
                                "segment",
                                i,
                                w.text,
                                "Transcript, original preserved",
                              )
                            }
                          >
                            <I.Pencil />
                          </button>
                          <button
                            title="Regenerate segment"
                            onClick={() =>
                              analyze(["transcription"], {
                                segment: i,
                                mode: "Custom",
                                modules: ["script"],
                              })
                            }
                          >
                            <I.RotateCcw />
                          </button>
                        </>
                      )}
                  </div>
                ),
            )
          )}
        </section>
      ) : view === "Scene Explorer" ? (
        scenesGrid
      ) : view === "Frame Inspector" ? (
        <div className="stack">
          {picked && <img className="focusframe" src={picked} />}
          <div className="cards">
            {fs.map((x: Data) => (
              <div key={x.file} className="panel">
                <button
                  className="bare"
                  onClick={() => {
                    K(img(x));
                    seek(x.time);
                  }}
                >
                  <img src={img(x)} loading="lazy" />
                </button>
                <div className="row between">
                  {timeBtn(x.time)}
                  <a className="btn" href={img(x)} download>
                    <I.Download />
                  </a>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : s ? (
        <section className="panel stack">
          <div className="row between wrap">
            <h3>
              {s.scene_id} · {timeBtn(s.start_time_ms)} –{" "}
              {timeBtn(s.end_time_ms)}
            </h3>
            {!panel && <Select options={modes} value={mode} change={M} />}
            <div className="row">
              <button
                title="Copy scene"
                onClick={() => copy(panel ? s[panel] : s)}
              >
                <I.Copy />
              </button>
              <button
                title="Edit production notes"
                onClick={() =>
                  editData("notes", index, s.notes, "Production notes")
                }
              >
                <I.Pencil />
              </button>
              <button
                disabled={!aiReady || !!active || !p.meta.video}
                title={
                  aiReady
                    ? "Regenerate scene description"
                    : "Set up a vision model in Model Manager"
                }
                onClick={() => analyze(["vision"], { scene: s.scene_id })}
              >
                <I.RotateCcw />
              </button>
              <button
                title="Download JSON"
                onClick={() => download(s.scene_id + ".json", s)}
              >
                <I.Download />
              </button>
            </div>
          </div>
          {s.notes && <p>{s.notes}</p>}
          {panel ? (
            <>
              {panel === "grading" && palette(s.color_palette)}
              {panel === "typography" && !!s.caption_styles?.length && (
                <section>
                  <h3>Caption style candidates</h3>
                  {evidence(s.caption_styles)}
                </section>
              )}
              {panel === "audio_analysis" && (
                <Details
                  seek={seek}
                  data={{
                    estimated_bpm: p.sound.estimated_bpm,
                    peak_window_dbfs: p.sound.peak_window_dbfs,
                    rms_dbfs: p.sound.rms_dbfs,
                    level_range_db: p.sound.level_range_db,
                    voiceover: p.profile.voiceover,
                    level_range_note: p.sound.level_range_note,
                    note: p.sound.note,
                  }}
                />
              )}
              {panel === "editing_techniques" && <Details data={p.profile} />}
              <div>{evidence(s[panel])}</div>
            </>
          ) : ["Storyboard", "Scene cards"].includes(mode) ? (
            scenesGrid
          ) : mode === "Table" ? (
            <table>
              <thead>
                <tr>
                  <th>Scene</th>
                  <th>Start</th>
                  <th>Duration</th>
                  <th>Evidence</th>
                </tr>
              </thead>
              <tbody>
                {relevant.map((z: Data) => (
                  <tr key={z.scene_id}>
                    <td>{z.scene_id}</td>
                    <td>{timeBtn(z.start_time_ms)}</td>
                    <td>{time(z.duration_ms)}</td>
                    <td>{z.visual_description[0]?.text || z.method}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <>
              <div>
                {s.transcript_segments.map((w: Data) => (
                  <p key={w.start}>
                    {timeBtn(w.start)} {w.text}
                  </p>
                ))}
              </div>
              {fields[mode].map((k: string) => (
                <div className="blocksection" key={k}>
                  <h4>{k.replaceAll("_", " ")}</h4>
                  {evidence(s[k])}
                </div>
              ))}
            </>
          )}
        </section>
      ) : (
        <section className="panel">
          <h3>Reference details</h3>
          <Details data={p.meta} />
        </section>
      )}
    </div>
  );
}
