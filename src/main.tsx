import { VoiceStudio } from "./voiceStudio";
import { SEOGenerator } from "./creator";
import { ToolFinder } from "./finder";
import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  api,
  BASE,
  groups,
  I,
  Mark,
  ProgressMeter,
  progressStatus,
  VideoDownload,
  Signal,
  Select,
  Data,
  time,
  size,
  Details,
} from "./ui";
import { Workspace } from "./workspace";
import { ImportVideo } from "./imports";
import { StorageDialog, StorageSelection, space } from "./storage";
import "./style.css";

const get = (key: string, fallback: any) =>
  JSON.parse(localStorage.getItem("kewat-" + key) || "null") ?? fallback;
function App() {
  const [narration, setNarration] = useState("");
  const [sample, setSample] = useState<File>();
  const [storage, setStorage] = useState<StorageSelection>();
  const [downloaded, setDownloaded] = useState("");
  const [view, V] = useState(
      location.hash === "#voice-studio" ? "Voice Studio" : "Dashboard",
    ),
    [state, S] = useState<Data>({
      projects: [],
      jobs: [],
      models: {},
      system: {},
    }),
    [session, U] = useState<Data>({}),
    [project, P] = useState<Data>(),
    [options, O] = useState<Data>(() =>
      get("options", {
        mode: "Professional",
        language: "auto",
        sampling: "adaptive",
        modules: [
          "metadata",
          "transcription",
          "scenes",
          "frames",
          "ocr",
          "color",
          "motion",
          "sound",
          "script",
          "assets",
          "blueprint",
        ],
        report: "English",
        runtime: "llama.cpp",
      }),
    );
  const [light, L] = useState(get("light", false)),
    [mini, M] = useState(false),
    [hide, H] = useState<string[]>([]),
    [toast, T] = useState(""),
    [files, F] = useState<File[]>([]),
    [busy, B] = useState(false),
    [filter, Q] = useState(""),
    [drag, D] = useState(false);
  const [projectId, setId] = useState(""),
    fileRef = useRef<HTMLInputElement>(null),
    promptVideoRef = useRef<HTMLInputElement>(null),
    timer = useRef<number>(0),
    current = useRef(""),
    pending = useRef(new Set<string>()),
    notify = (msg: string) => {
      T(msg);
      clearTimeout(timer.current);
      timer.current = window.setTimeout(() => T(""), 5800);
    };
  const go = (page: string) => {
    if (
      page === "Voice Studio" &&
      view === "Full Script" &&
      project?.voice?.text
    ) {
      if (
        narration &&
        narration !== project.voice.text &&
        !window.confirm("Replace the Voice Studio draft with this full script?")
      )
        return;
      setNarration(project.voice.text);
    }
    if (page !== "Voice Studio") setSample(undefined);
    if (page === "Voice Studio" || location.hash === "#voice-studio")
      history.replaceState(
        null,
        "",
        location.pathname +
          location.search +
          (page === "Voice Studio" ? "#voice-studio" : ""),
      );
    V(page);
    Q("");
    document.querySelector("main")?.scrollTo(0, 0);
  };
  const setOpt = (key: string, v: any) => O({ ...options, [key]: v });
  const task = async (fn: () => Promise<any>) => {
    try {
      return await fn();
    } catch (e: any) {
      notify(e.message);
      return null;
    }
  };
  const refresh = async () => {
    const data = await api("/state");
    S(data);
    return data;
  };
  const load = async (id: string) => {
    const data = await api("/projects/" + id);
    if (current.current === id) P(data);
  };
  const open = (id: string, page = "Visual Script") => {
    current.current = id;
    setId(id);
    setDownloaded("");
    P(undefined);
    go(page);
    task(() => load(id));
  };
  const queue = async (path: string, body: any = {}) => {
    const id = await api(path, body);
    if (typeof id === "string") pending.current.add(id);
    await refresh();
    return id;
  };
  const act = (path: string, body: any = {}) =>
    task(() => queue("/projects/" + current.current + path, body));
  const edit = (body: any) =>
    task(async () => {
      if (body.action === "check") {
        const update = (value: boolean) =>
          P((prev) =>
            prev && prev.id === body.pid
              ? {
                  ...prev,
                  checklist: { ...prev.checklist, [body.key]: value },
                }
              : prev,
          );
        update(body.value);
        try {
          await api("/projects/" + body.pid + "/edit", body);
        } catch (e) {
          update(!body.value);
          throw e;
        }
        return;
      }
      const data = await queue("/projects/" + body.pid + "/edit", body);
      if (body.action === "duplicate") open(data.id);
      else if (current.current) await load(current.current);
    });
  const removed = (id: string, bytes: number) => {
    setStorage(undefined);
    if (id === current.current) {
      current.current = "";
      setId("");
      P(undefined);
      if (view !== "Dashboard") go("Project History");
    }
    setDownloaded("");
    S((prev) => ({
      ...prev,
      projects: prev.projects.filter((p: Data) => p.id !== id),
      jobs: prev.jobs.filter((j: Data) => j.project !== id),
    }));
    notify("Project removed · " + space(bytes) + " removed from the library");
    task(refresh);
  };
  const exportFile = (name: string, includePdfs = false) => {
    notify("Preparing " + name);
    return act(
      "/export?name=" +
        encodeURIComponent(name) +
        (includePdfs ? "&include_pdfs=true" : ""),
    );
  };
  const analyze = (force: string[] = [], extra: Data = {}) =>
    act("/analysis", { ...options, force, ...extra });
  useEffect(() => {
    localStorage.setItem("kewat-options", JSON.stringify(options));
    localStorage.setItem("kewat-light", JSON.stringify(light));
  }, [options, light]);
  useEffect(() => {
    const studioLink = () => {
      if (location.hash === "#voice-studio") V("Voice Studio");
    };
    window.addEventListener("hashchange", studioLink);
    let es: EventSource | undefined;
    task(async () => {
      const s = await api("/session");
      U(s);
      if (!options.model)
        O((old: Data) => ({
          ...old,
          model: s.models.base.installed
            ? "base"
            : s.models.small.installed
              ? "small"
              : "base",
        }));
      // Keep the event stream connected even if the library is briefly unavailable.
      const initial = await task(refresh);
      if (initial?.projects.length) {
        const id = initial.projects[0].id;
        current.current = id;
        setId(id);
        await task(() => load(id));
      }
      let lastFinished = "";
      es = new EventSource(BASE + "/events");
      es.onmessage = async (event) => {
        const jobs = JSON.parse(event.data);
        S((prev) => ({ ...prev, jobs }));
        for (const job of jobs) {
          if (
            !pending.current.has(job.id) ||
            ["queued", "running", "cancelling"].includes(job.status)
          )
            continue;
          pending.current.delete(job.id);
          if (job.error && job.status !== "partial") notify(job.error);
          else if (job.status === "complete") {
            if (job.kind === "export") {
              const link = document.createElement("a");
              link.href =
                BASE +
                "/projects/" +
                job.project +
                "/files/exports/" +
                encodeURIComponent(job.result.name);
              link.download = job.result.name;
              link.click();
              setDownloaded(job.project);
              notify("Ready · " + job.result.name);
            } else if (job.kind === "import") {
              open(job.project);
              notify(
                job.result.duplicate
                  ? "Opened existing reference"
                  : "Import complete",
              );
            } else if (job.kind === "preview") notify("Video details ready");
            else notify(job.result.text || "Completed · " + job.kind);
          }
        }
        const finished = jobs
          .filter((j: Data) => j.ended && j.kind !== "export")
          .map((j: Data) => j.id)
          .join(",");
        if (finished !== lastFinished) {
          lastFinished = finished;
          if (current.current) await task(() => load(current.current));
          await task(refresh);
        }
      };
    });
    const interval = setInterval(() => task(refresh), 8000);
    return () => {
      window.removeEventListener("hashchange", studioLink);
      es?.close();
      clearInterval(interval);
    };
  }, []);
  const active =
    state.jobs.find((j: Data) =>
      ["running", "cancelling"].includes(j.status),
    ) || state.jobs.find((j: Data) => j.status === "queued");
  const title = state.projects.find((p: Data) => p.id === projectId)?.name;
  const pick = (arr: File[]) => {
    if (arr.length) {
      F(arr);
      go("New Analysis");
    }
  };
  const restoreOnly =
    files.length > 0 &&
    files.every((f) => f.name.toLowerCase().endsWith(".zip"));
  const importForPrompts = async (file: File) => {
    B(true);
    await task(async () => {
      const data = new FormData();
      data.append("file", file);
      const result = await api("/projects", data);
      await refresh();
      open(result.id, "Scene to AI Prompt");
    });
    B(false);
  };
  const start = async () => {
    B(true);
    await task(async () => {
      let first = "";
      for (const file of files) {
        const data = new FormData();
        data.append("file", file);
        const result = await api("/projects", data);
        first = first || result.id;
        if (result.duplicate)
          notify("Duplicate detected. Opening the existing project.");
        if (!file.name.toLowerCase().endsWith(".zip") && !result.duplicate)
          await queue("/projects/" + result.id + "/analysis", options);
      }
      F([]);
      await refresh();
      if (first) open(first);
    });
    B(false);
  };
  const network = (enabled: boolean) =>
    task(async () => {
      await api("/network?enabled=" + enabled, {});
      await refresh();
    });
  const transfer = (body: Data) =>
    task(async () => {
      await api("/network?enabled=true", {});
      try {
        return await queue("/transfer", { ...body, approved: true });
      } catch (e) {
        await network(false);
        throw e;
      }
    });
  const sys = state.system;
  const visionFiles = ["vision", "projector"]
    .map((key) => state.models[key])
    .filter((m) => m && !m.installed);
  const custom = (key: string, label: string, optionsList: string[]) => (
    <Select
      label={label}
      value={options[key]}
      options={optionsList}
      change={(v) => setOpt(key, v)}
    />
  );
  const config = (
    <>
      <div className="row between">
        <h3>Analysis settings</h3>
        <button className="link" onClick={() => go("Model Manager")}>
          Manage models <I.ArrowUpRight />
        </button>
      </div>
      <div className="formgrid">
        {custom("mode", "Depth", ["Quick", "Professional", "Deep", "Custom"])}
        {custom("model", "Whisper model", ["tiny", "base", "small", "medium"])}
        {custom("language", "Speech language", [
          "auto",
          "en",
          "hi",
          "mr",
          "es",
          "de",
          "fr",
          "ja",
          "ta",
          "bn",
          "gu",
          "te",
          "ur",
          "pa",
          "zh",
          "ar",
          "pt",
          "ko",
          "it",
          "ru",
          "kn",
          "ml",
          "ne",
          "id",
          "nl",
          "tr",
          "th",
          "vi",
          "pl",
          "fa",
          "sw",
        ])}
        <label>
          Speech vocabulary · optional
          <input
            value={options.vocabulary || ""}
            maxLength={240}
            onChange={(e) => setOpt("vocabulary", e.target.value)}
            placeholder="MPSC, भूगोल, महाराष्ट्र, PYQs"
          />
          <small>
            Names and technical terms to guide Whisper. Verify the spelling
            after transcription.
          </small>
        </label>
        {custom("sampling", "Frame interval · seconds", [
          "adaptive",
          "0.1",
          "0.25",
          "0.5",
          "1",
          "2",
          "5",
        ])}
        {custom("runtime", "Vision runtime", ["llama.cpp", "Ollama"])}
        <Select
          label="Maximum context · tokens"
          value={String(options.context || 4096)}
          change={(v) => setOpt("context", Number(v))}
          options={["3072", "4096", "6144"]}
        />
        {custom("report", "AI report language", [
          "English",
          "Hindi",
          "Marathi",
        ])}
        {options.runtime === "Ollama" && (
          <label>
            Installed Ollama model
            <input
              value={options.ollama || ""}
              onChange={(e) => setOpt("ollama", e.target.value)}
            />
          </label>
        )}
      </div>
      {options.mode === "Deep" && (
        <p>
          Deep scans use denser sampling and require more time, memory and disk
          space.
        </p>
      )}
      {options.mode === "Custom" && (
        <div className="chips">
          {session.stages?.map((s: string) => (
            <button
              key={s}
              className={options.modules.includes(s) ? "chosen" : ""}
              onClick={() =>
                setOpt(
                  "modules",
                  options.modules.includes(s)
                    ? options.modules.filter((x: string) => x !== s)
                    : [...options.modules, s],
                )
              }
            >
              {s}
            </button>
          ))}
        </div>
      )}
      {["auto", "hi", "ur"].includes(options.language) && (
        <label className="check">
          <input
            type="checkbox"
            checked={options.hindi_script !== false}
            onChange={(e) => setOpt("hindi_script", e.target.checked)}
          />
          Hindi (Devanagari) · हिंदी और उर्दू की बोली हुई बात देवनागरी में लिखें
        </label>
      )}
      <label className="check">
        <input
          type="checkbox"
          checked={!!options.diarize}
          onChange={(e) => setOpt("diarize", e.target.checked)}
        />{" "}
        Estimate speaker channels on stereo recordings
      </label>
      {!state.models[options.model]?.installed && (
        <p className="warn">
          Whisper {options.model} is missing. Select an installed model to
          transcribe speech.
        </p>
      )}
      {options.runtime === "llama.cpp" && !!visionFiles.length && (
        <p className="warn">
          Vision model unavailable. Measured results, OCR and transcription can
          still run.
        </p>
      )}
    </>
  );
  const recent = (full: boolean) => (
    <section className="panel recent">
      <div className="row between">
        <h3>{full ? "All projects" : "Recent projects"}</h3>
        {full ? (
          <input
            className="search"
            placeholder="Search projects"
            value={filter}
            onChange={(e) => Q(e.target.value)}
          />
        ) : (
          <button className="link" onClick={() => go("Project History")}>
            View all <I.ArrowRight />
          </button>
        )}
      </div>
      {!state.projects.length ? (
        <div className="empty">
          <div className="folderart">
            <I.FolderOpen />
          </div>
          <h4>No projects yet</h4>
          <p>Import a reference to start your first analysis.</p>
          <button onClick={() => fileRef.current?.click()}>
            <I.Plus /> Add media
          </button>
        </div>
      ) : (
        state.projects
          .filter((x: Data) =>
            x.name.toLowerCase().includes(filter.toLowerCase()),
          )
          .slice(0, full ? 10000 : 4)
          .map((x: Data) => (
            <div className="project row" key={x.id}>
              <button className="bare projectname" onClick={() => open(x.id)}>
                {x.meta.video ? (
                  <img
                    src={
                      BASE + "/projects/" + x.id + "/files/metadata/cover.jpg"
                    }
                  />
                ) : (
                  <I.AudioLines />
                )}
                <span>
                  <b>{x.name}</b>
                  <span className="muted block">
                    {time(x.meta.duration_ms)} · {size(x.meta.size)} ·{" "}
                    {new Date(x.created * 1000).toLocaleDateString()}
                  </span>
                </span>
              </button>
              {x.meta.audio && (
                <button
                  className="link scriptShortcut"
                  aria-label={"Full Script for " + x.name}
                  onClick={() => open(x.id, "Full Script")}
                >
                  <I.FileText />
                  Full Script
                </button>
              )}
              <VideoDownload project={x} />
              {full ? (
                <>
                  <button
                    title="Rename"
                    onClick={() => {
                      const value = prompt("Project name", x.name);
                      if (value) edit({ pid: x.id, action: "rename", value });
                    }}
                  >
                    <I.Pencil />
                  </button>
                  <button
                    title="Duplicate"
                    onClick={() => edit({ pid: x.id, action: "duplicate" })}
                  >
                    <I.Copy />
                  </button>
                  <button
                    title="Save all & delete"
                    aria-label={"Manage storage for " + x.name}
                    onClick={() => setStorage({ id: x.id })}
                  >
                    <I.HardDrive /> Storage
                  </button>
                  <button
                    title="Delete"
                    aria-label={"Delete " + x.name}
                    onClick={() => setStorage({ id: x.id, direct: true })}
                  >
                    <I.Trash2 />
                  </button>
                </>
              ) : (
                <>
                  <button
                    className="bare"
                    title="Save all & delete"
                    aria-label={"Manage storage for " + x.name}
                    onClick={() => setStorage({ id: x.id })}
                  >
                    <I.HardDrive />
                  </button>
                  <button className="bare" onClick={() => open(x.id)}>
                    <I.ChevronRight />
                  </button>
                </>
              )}
            </div>
          ))
      )}
    </section>
  );
  const statusCard = (
    <section className="panel readiness">
      <div className="row between">
        <h3>Local engines</h3>
        <I.Cpu />
      </div>
      {[
        [
          "Speech recognition",
          !!state.models[options.model]?.installed,
          "Whisper " + options.model,
          I.Mic,
        ],
        [
          "Text recognition",
          !!state.models.mar?.installed,
          "English, Hindi, Marathi",
          I.ScanLine,
        ],
        [
          "Visual intelligence",
          !!(
            state.models.vision?.installed && state.models.projector?.installed
          ),
          "Qwen3-VL · 2B",
          I.Orbit,
        ],
      ].map(([name, ready, sub, Icon]: any) => (
        <div className="engine row" key={name}>
          <span className="engineicon">
            <Icon />
          </span>
          <span>
            <b>{name}</b>
            <small>{sub}</small>
          </span>
          <small className={ready ? "ok" : "warn"}>
            {ready ? "Detected" : "Setup"}
          </small>
        </div>
      ))}
      <button className="full" onClick={() => go("Model Manager")}>
        Model Manager <I.ArrowRight />
      </button>
    </section>
  );
  const jobRow = (j: Data) => (
    <div className="job" key={j.id}>
      <div className="row between">
        <b>
          {j.kind}
          {j.stage && ["queued", "running", "cancelling"].includes(j.status)
            ? " · " + j.stage
            : ""}
        </b>
        <span className="flex-1 muted">
          {j.status}{" "}
          {j.status === "running" && j.total > 0 && (
            <>
              · {progressStatus(j.done, j.total)?.text} · {j.done} / {j.total}
            </>
          )}
        </span>
        {["running", "queued"].includes(j.status) ? (
          <button
            onClick={() => task(() => queue("/jobs/" + j.id + "/cancel"))}
          >
            Cancel
          </button>
        ) : (
          !["import", "preview", "model", "voiceover"].includes(j.kind) &&
          ["partial", "failed", "interrupted", "cancelled"].includes(
            j.status,
          ) && (
            <button
              onClick={() => task(() => queue("/jobs/" + j.id + "/retry"))}
            >
              Retry
            </button>
          )
        )}
        {j.status === "complete" && j.kind === "export" && (
          <a
            className="btn"
            href={
              BASE +
              "/projects/" +
              j.project +
              "/files/exports/" +
              encodeURIComponent(j.result.name)
            }
            download
          >
            <I.Download />
          </a>
        )}
      </div>
      {j.kind === "backup" && j.result?.path && (
        <div className="backupPath">
          <I.FileArchive />
          <span>{j.result.path}</span>
        </div>
      )}
      {j.error && <p className="warn">{j.error}</p>}
      {j.started && (
        <small>
          {new Date(j.created * 1000).toLocaleString()} ·{" "}
          {Math.max(0, Math.round((j.ended || Date.now() / 1000) - j.started))}{" "}
          s
        </small>
      )}
    </div>
  );
  const importButtons = (
    <>
      <button onClick={() => go("YouTube Import")}>
        <I.Link2 /> Import URL
      </button>
      <button onClick={() => go("Instagram Import")}>
        <I.Instagram /> Instagram
      </button>
    </>
  );
  const dash = view === "Dashboard";
  return (
    <div
      className={"app " + (light ? "light " : "") + (mini ? "mini" : "")}
      onDragOver={(e) => {
        e.preventDefault();
        D(true);
      }}
      onDragLeave={(e) => {
        if (!e.relatedTarget) D(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        D(false);
        if (view === "Voice Studio") setSample(e.dataTransfer.files[0]);
        else pick(Array.from(e.dataTransfer.files));
      }}
    >
      <input
        hidden
        type="file"
        multiple
        ref={fileRef}
        accept=".mp4,.mkv,.mov,.avi,.webm,.m4v,.mp3,.m4a,.wav,.zip"
        onChange={(e) => {
          pick(Array.from(e.target.files || []));
          e.target.value = "";
        }}
      />
      <aside>
        <div className="brand row">
          <Mark />
          <div>
            <b>
              KEWAT <em>AI</em>
            </b>
            <small>
              Video Analyzer <strong>PRO</strong>
            </small>
          </div>
        </div>
        <nav>
          {groups.slice(0, 3).map(({ name, pages, icons }) => (
            <div key={name}>
              <button
                className="section"
                onClick={() =>
                  H(
                    hide.includes(name)
                      ? hide.filter((x) => x !== name)
                      : [...hide, name],
                  )
                }
              >
                {name}
                <I.ChevronDown
                  className={hide.includes(name) ? "-rotate-90" : ""}
                />
              </button>
              {(!hide.includes(name) || mini) &&
                pages.map((v, i) => {
                  const Icon = icons[i];
                  return (
                    <button
                      title={v}
                      key={v}
                      className={view === v ? "selected" : ""}
                      onClick={() => go(v)}
                    >
                      <Icon />
                      <span>{v}</span>
                    </button>
                  );
                })}
            </div>
          ))}
        </nav>
        <div className="system">
          {groups[3].pages.map((v, i) => {
            const Icon = groups[3].icons[i];
            return (
              <button
                title={v}
                key={v}
                onClick={() => go(v)}
                className={view === v ? "selected" : ""}
              >
                <Icon />
                <span>{v}</span>
              </button>
            );
          })}
        </div>
      </aside>
      <div className="body">
        <header className="row">
          <button
            title="Toggle sidebar"
            className="bare"
            onClick={() => M(!mini)}
          >
            <I.PanelLeft />
          </button>
          <span className="divide" />
          <span className="muted crumb">Workspace</span>
          <I.ChevronRight className="muted crumb" />
          <b>{view}</b>
          <div className="flex-1" />
          <ToolFinder go={go} />
          <button
            className="privacy"
            title="Network settings"
            onClick={() => go("Settings")}
          >
            <span className="dot" />
            {state.online ? "Transfer enabled" : "Offline mode"}
          </button>
          <span className="divide" />
          <button
            className="bare"
            title="System monitor"
            onClick={() => go("System Monitor")}
          >
            <I.Activity />
          </button>
          <button
            className="bare"
            title="Switch theme"
            onClick={() => L(!light)}
          >
            {light ? <I.Moon /> : <I.Sun />}
          </button>
        </header>
        {active && (
          <div className="running">
            <I.LoaderCircle className="animate-spin" />
            <button
              className="bare stageName"
              onClick={() => go("System Monitor")}
            >
              <span>
                <span className="stageKind">{active.kind} · </span>
                {active.stage === "Local vision · scene" && active.total > 0
                  ? `Local vision · ${active.done} / ${active.total} ${active.total === 1 ? "scene" : "scenes"}`
                  : active.stage}
              </span>
            </button>
            {active.total > 0 && (
              <ProgressMeter
                label={active.stage + " progress"}
                done={active.done}
                total={active.total}
              />
            )}
            <button
              className="bare ml-auto"
              onClick={() =>
                task(() => queue("/jobs/" + active.id + "/cancel"))
              }
            >
              Cancel
            </button>
          </div>
        )}
        <main>
          <div
            className={
              "content " + (groups[1].pages.includes(view) ? "wide" : "")
            }
          >
            {dash ? (
              <>
                <div className="heading row between">
                  <div>
                    <h1>Dashboard</h1>
                    <p>
                      Analyze references and turn production techniques into
                      reusable guides.
                    </p>
                  </div>
                  <button
                    className="primary"
                    onClick={() => go("New Analysis")}
                  >
                    <I.Plus /> New analysis
                  </button>
                </div>
                <div className="hero">
                  <Signal />
                  <div className="heroText">
                    <div className="eyebrow">
                      <I.ScanLine /> LOCAL VIDEO INTELLIGENCE
                    </div>
                    <h2>Analyze a reference video</h2>
                    <p>
                      Drop a video or audio file here, or import a link.
                      <br />
                      Your analysis runs entirely on this Mac.
                    </p>
                    <div className="row actions">
                      <button
                        className="primary"
                        onClick={() => fileRef.current?.click()}
                      >
                        <I.Upload /> Choose file
                      </button>
                      {importButtons}
                    </div>
                    <small>MP4, MOV, MKV, AVI, WebM, M4V, MP3, WAV, M4A</small>
                  </div>
                </div>
                <div className="creatorShortcuts">
                  <button onClick={() => go("SEO Generator")}>
                    <span className="creatorIcon">
                      <I.Youtube />
                    </span>
                    <span>
                      <b>SEO Generator</b>
                      <small>YouTube titles, descriptions & tags</small>
                    </span>
                    <I.ArrowRight />
                  </button>
                  <button onClick={() => go("Scene to AI Prompt")}>
                    <span className="creatorIcon">
                      <I.Clapperboard />
                    </span>
                    <span>
                      <b>Scene to AI Prompt</b>
                      <small>Image & video prompts for each shot</small>
                    </span>
                    <I.ArrowRight />
                  </button>
                  <button onClick={() => go("Voice Studio")}>
                    <span className="creatorIcon">
                      <I.Mic />
                    </span>
                    <span>
                      <b>Voice Studio</b>
                      <small>Read a script in your own voice</small>
                    </span>
                    <I.ArrowRight />
                  </button>
                </div>
                <div className="overview">
                  {recent(false)}
                  {statusCard}
                </div>
                <div className="foot row">
                  <I.ShieldCheck /> Private by design <span>·</span> No cloud
                  processing <span>·</span> No telemetry
                </div>
              </>
            ) : (
              <>
                <div className="heading row between">
                  <div>
                    <h1>{view}</h1>
                    {title &&
                      !groups[0].pages.includes(view) &&
                      !groups[3].pages.includes(view) && (
                        <button
                          className="link"
                          onClick={() => go("Project History")}
                        >
                          {title} <I.ChevronDown />
                        </button>
                      )}
                  </div>
                  {project &&
                    title &&
                    view !== "Full Script" &&
                    view !== "Voice Studio" &&
                    !groups[0].pages.includes(view) &&
                    !groups[3].pages.includes(view) && (
                      <div className="row wrap projectActions">
                        <VideoDownload project={project} />
                        <button onClick={() => setStorage({ id: project.id })}>
                          <I.FileArchive /> Save all &amp; delete
                        </button>
                        <button
                          className="deleteLink"
                          onClick={() =>
                            setStorage({ id: project.id, direct: true })
                          }
                        >
                          <I.Trash2 /> Delete
                        </button>
                      </div>
                    )}
                  {view === "Project History" && (
                    <button onClick={() => fileRef.current?.click()}>
                      <I.FileArchive /> Import project
                    </button>
                  )}
                </div>
                {view === "New Analysis" ? (
                  <div className="stack">
                    <button
                      className="drop"
                      onClick={() => fileRef.current?.click()}
                    >
                      <I.Upload />
                      <h3>
                        {files.length
                          ? files.map((f) => f.name).join(", ")
                          : "Choose media or drop files here"}
                      </h3>
                      <p>
                        {files.length
                          ? "Click to replace selection"
                          : "Video, audio and Kewat project ZIP files"}
                      </p>
                    </button>
                    {restoreOnly ? (
                      <section className="panel">
                        <h3>Restore from backup</h3>
                        <p>
                          Open the saved media, analysis, assets and exports in
                          a separate project. Existing projects stay unchanged.
                        </p>
                      </section>
                    ) : (
                      <section className="panel">{config}</section>
                    )}
                    <div className="row between wrap">
                      <div className="row wrap">{importButtons}</div>
                      <button
                        className="primary"
                        disabled={!files.length || busy}
                        onClick={start}
                      >
                        {busy
                          ? "Importing…"
                          : restoreOnly
                            ? "Restore project"
                            : "Start analysis"}{" "}
                        <I.ArrowRight />
                      </button>
                    </div>
                  </div>
                ) : view === "Project History" ? (
                  recent(true)
                ) : view === "YouTube Import" || view === "Instagram Import" ? (
                  <ImportVideo
                    key={view}
                    instagram={view === "Instagram Import"}
                    jobs={state.jobs}
                    projects={state.projects}
                    choose={() => fileRef.current?.click()}
                    {...{ transfer, jobRow, open }}
                  />
                ) : view === "Model Manager" ? (
                  <div className="stack">
                    <section className="panel">
                      {config}
                      {options.runtime === "llama.cpp" &&
                        !!visionFiles.length && (
                          <div className="row wrap item">
                            <div className="flex-1">
                              <b>Qwen3-VL · local vision and text</b>
                              <small>
                                {visionFiles.map((m) => m.name).join(" + ")}
                              </small>
                              <small>
                                Interrupted transfers can resume. Each file is
                                verified before installation.
                              </small>
                            </div>
                            <button
                              className="primary"
                              disabled={!!active}
                              onClick={() =>
                                confirm(
                                  "Allow a one-time download from Hugging Face?\n\n" +
                                    visionFiles
                                      .map(
                                        (m) =>
                                          m.name + " (" + size(m.size) + ")",
                                      )
                                      .join("\n") +
                                    "\n\nNo project files will be uploaded.",
                                ) && transfer({ key: "vision-pair" })
                              }
                            >
                              <I.Download />{" "}
                              {visionFiles.some((m) => m.partial)
                                ? "Resume Qwen3-VL"
                                : "Set up Qwen3-VL"}{" "}
                              ·{" "}
                              {size(
                                visionFiles.reduce((n, m) => n + m.size, 0),
                              )}
                            </button>
                          </div>
                        )}
                      <button
                        disabled={
                          !!active ||
                          (options.runtime === "llama.cpp" &&
                            !!visionFiles.length)
                        }
                        onClick={() =>
                          task(() => queue("/models/test", options))
                        }
                      >
                        Test local vision
                      </button>
                    </section>
                    <section className="panel">
                      <h3>Model files</h3>
                      <p>
                        Only one heavy model runs at a time. RAM estimates are
                        approximate. Actual process memory appears in System
                        Monitor.
                      </p>
                      {Object.entries(state.models).map(([k, m]: any) => (
                        <div key={k} className="row item">
                          <I.Boxes />
                          <div className="flex-1">
                            <b>{m.name}</b>
                            <small>
                              {size(m.size)}{" "}
                              {m.ram ? " · ~" + m.ram + " GB RAM" : ""} ·{" "}
                              {m.installed
                                ? m.managed
                                  ? "Installed"
                                  : m.bundled
                                    ? "Included with app"
                                    : "External cache"
                                : m.partial
                                  ? size(m.partial) + " saved · incomplete"
                                  : "Not installed"}
                            </small>
                          </div>
                          {m.installed ? (
                            m.managed ? (
                              <button
                                disabled={!!active}
                                title="Remove model"
                                onClick={() =>
                                  confirm(
                                    "Remove " + m.name + " from this project?",
                                  ) &&
                                  task(async () => {
                                    await api(
                                      "/models/" + k,
                                      undefined,
                                      "DELETE",
                                    );
                                    await refresh();
                                  })
                                }
                              >
                                <I.Trash2 />
                              </button>
                            ) : (
                              <I.CircleCheck />
                            )
                          ) : (
                            <button
                              disabled={!!active}
                              onClick={() =>
                                confirm(
                                  "Allow online download of " +
                                    m.name +
                                    " (" +
                                    size(m.size) +
                                    ")?",
                                ) && transfer({ key: k })
                              }
                            >
                              <I.Download /> {m.partial ? "Resume" : "Download"}
                            </button>
                          )}
                        </div>
                      ))}
                    </section>
                  </div>
                ) : view === "System Monitor" ? (
                  <div className="stack">
                    <section className="panel">
                      <h3>System resources</h3>
                      <p>
                        {sys.native?.length
                          ? sys.native
                              .map(
                                (x: Data) =>
                                  x.name + " · " + size(x.bytes) + " resident",
                              )
                              .join(", ")
                          : "No active model process"}
                      </p>
                      {sys.available < 1800 * 1024 ** 2 && (
                        <p className="warn">
                          Low available memory. llama.cpp switches to CPU
                          processing and a smaller context below 2,100 MiB. If
                          memory drops below 850 MiB, vision waits for a manual
                          retry.
                        </p>
                      )}
                      <div className="formgrid">
                        {[
                          ["CPU usage", sys.cpu + "%"],
                          ["Memory used", sys.memory + "%"],
                          ["Available RAM", size(sys.available)],
                          ["Free space", size(sys.disk)],
                          ["macOS", sys.platform],
                          ["Architecture", sys.arch],
                        ].map(([a, b]) => (
                          <div key={a}>
                            {a}
                            <h3>{b}</h3>
                          </div>
                        ))}
                      </div>
                    </section>
                    <section className="panel">
                      <h3>Processing history</h3>
                      {state.jobs.length ? (
                        state.jobs.map(jobRow)
                      ) : (
                        <p>No operations yet.</p>
                      )}
                    </section>
                  </div>
                ) : view === "Settings" ? (
                  <div className="stack">
                    <section className="panel">{config}</section>
                    <section className="panel stack">
                      <h3>Local preferences</h3>
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={light}
                          onChange={(e) => L(e.target.checked)}
                        />
                        Use light mode
                      </label>
                      <p>
                        {sys.root} · Set KEWAT_DATA in .env to change the
                        project directory.
                      </p>
                      <p>
                        Strict offline mode is the startup default. Only
                        explicitly confirmed transfers can go online.
                      </p>
                      <button
                        disabled={!state.online}
                        onClick={() => network(false)}
                      >
                        Return to strict offline mode
                      </button>
                      <Details data={sys.tools} />
                      <b>Kewat AI Video Analyzer Pro · Amar Kewat</b>
                      <p>
                        Analyze Anything. Understand Everything. Recreate
                        Professionally.
                      </p>
                    </section>
                  </div>
                ) : view === "Voice Studio" && !session.stages ? (
                  <p role="status">Connecting to Voice Studio…</p>
                ) : view === "Voice Studio" ? (
                  <VoiceStudio
                    {...{
                      project,
                      notify,
                      queue,
                      active,
                      sample,
                      setSample,
                      narration,
                      setNarration,
                    }}
                    jobs={state.jobs}
                  />
                ) : view === "SEO Generator" && (project || !projectId) ? (
                  <SEOGenerator
                    key={project?.id || "topic"}
                    p={project}
                    {...{
                      go,
                      options,
                      state,
                      notify,
                      act,
                      edit,
                      active,
                      exportFile,
                    }}
                  />
                ) : view === "Scene to AI Prompt" && !projectId ? (
                  <section className="panel creatorEmpty stack">
                    <span className="creatorIcon">
                      <I.Clapperboard />
                    </span>
                    <h3>Choose a reference video</h3>
                    <p>
                      Get a still image prompt and a timed video prompt for
                      every scene. Select your style and aspect ratio, then copy
                      or download the prompts.
                    </p>
                    <div className="row wrap">
                      <button
                        className="primary"
                        disabled={busy}
                        onClick={() => promptVideoRef.current?.click()}
                      >
                        <I.Upload />
                        {busy ? "Importing…" : "Choose video"}
                      </button>
                      <input
                        ref={promptVideoRef}
                        hidden
                        type="file"
                        accept=".mp4,.mov,.mkv,.avi,.webm,.m4v"
                        aria-label="Video for scene prompts"
                        disabled={busy}
                        onChange={(event) => {
                          const file = event.target.files?.[0];
                          event.target.value = "";
                          if (file) importForPrompts(file);
                        }}
                      />
                      <button onClick={() => go("YouTube Import")}>
                        YouTube Import
                      </button>
                      <button onClick={() => go("Instagram Import")}>
                        Instagram Import
                      </button>
                    </div>
                  </section>
                ) : project ? (
                  <Workspace
                    {...{
                      view,
                      go,
                      project,
                      session,
                      state,
                      options,
                      setOpt,
                      analyze,
                      act,
                      edit,
                      exportFile,
                      notify,
                      config,
                      active,
                    }}
                  />
                ) : (
                  <div className="panel empty">
                    <I.Film />
                    <h3>
                      {projectId
                        ? "Opening project…"
                        : "Select a reference first"}
                    </h3>
                    <button onClick={() => go("New Analysis")}>
                      New analysis
                    </button>
                    <button onClick={() => go("Project History")}>
                      Open project
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </main>
      </div>
      {storage && (
        <StorageDialog
          selection={storage}
          jobs={state.jobs}
          close={() => setStorage(undefined)}
          refresh={refresh}
          removed={removed}
        />
      )}
      {toast && (
        <div className="toast row" role="status">
          {toast}
          {downloaded && toast.startsWith("Ready ·") && (
            <button
              className="link"
              onClick={() => {
                T("");
                setStorage({ id: downloaded });
              }}
            >
              Manage storage
            </button>
          )}
          <button className="bare" onClick={() => T("")}>
            <I.X />
          </button>
        </div>
      )}
      {drag && (
        <div className="drag">
          {view === "Voice Studio"
            ? "Drop a voice sample"
            : "Drop media to analyze"}
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
