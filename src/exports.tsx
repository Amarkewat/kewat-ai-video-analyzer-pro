import { useEffect, useState } from "react";
import { api, Data, download, I, time } from "./ui";
import { MaterialDownload } from "./materials";

const report = "Complete_Video_Analysis.md";
const archive = "Complete_Video_Analysis.zip";

function readReport(id: string, scene = ""): Promise<string> {
  return api(
    "/projects/" +
      id +
      "/markdown" +
      (scene ? "?scene=" + encodeURIComponent(scene) : ""),
  );
}

function MarkdownPreview({ p, copy, notify, close }: Data) {
  const [scene, select] = useState("");
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let stale = false;
    setText("");
    setError("");
    readReport(p.id, scene)
      .then((result) => {
        if (!stale) setText(result);
      })
      .catch((e) => {
        if (!stale) setError(e.message);
      });
    return () => {
      stale = true;
    };
  }, [p, scene]);
  return (
    <section id="markdown-preview" className="panel stack reportPreview">
      <div className="row between wrap">
        <h3>Markdown preview</h3>
        <button className="bare" aria-label="Close preview" onClick={close}>
          <I.X />
        </button>
      </div>
      <div className="row wrap">
        <select
          aria-label="Markdown content"
          value={scene}
          onChange={(event) => {
            setText("");
            select(event.target.value);
          }}
        >
          <option value="">Full report</option>
          {p.scenes.map((s: Data) => (
            <option key={s.scene_id} value={s.scene_id}>
              {s.scene_id} · {time(s.start_time_ms)} – {time(s.end_time_ms)}
            </option>
          ))}
        </select>
        <button
          disabled={!text}
          onClick={() =>
            copy(text).catch(() =>
              notify("Select the preview text and copy it manually."),
            )
          }
        >
          <I.Copy /> {scene ? "Copy scene" : "Copy Markdown"}
        </button>
        {scene && (
          <button
            disabled={!text}
            onClick={() =>
              download(
                "Scene_" + scene.replace(/[^a-z0-9_-]/gi, "_") + ".md",
                text,
              )
            }
          >
            <I.Download /> Download scene MD
          </button>
        )}
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : text ? (
        <pre key={scene} tabIndex={0} dir="auto">
          {text}
        </pre>
      ) : (
        <small role="status">Preparing preview…</small>
      )}
    </section>
  );
}

export function ExportCenter({
  p,
  go,
  active,
  copy,
  exportFile,
  notify,
}: Data) {
  const [preview, showPreview] = useState(false);
  const [includePdfs, setPdfs] = useState(
    () => localStorage.getItem("kewat-zip-pdfs") === "true",
  );
  const [busy, setBusy] = useState(false);
  const files: string[] = p.exports;
  const hasReport = files.includes(report);
  const hasArchive = files.includes(archive);
  const getFile = async (name: string) => {
    if (busy) return;
    setBusy(true);
    try {
      // A running ZIP must not block a read-only copy of the saved report.
      if (name === report && active) {
        download(report, await readReport(p.id));
      } else {
        await exportFile(name, name === archive && includePdfs);
      }
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };
  const otherFiles = files.filter(
    (name) => ![report, archive, "Extracted_Assets.zip"].includes(name),
  );
  return (
    <div className="stack">
      {(hasReport || hasArchive) && (
        <div className="exportFormats">
          {hasReport && (
            <section className="panel exportFormat markdownFormat">
              <div className="row">
                <I.FileText />
                <h3>Markdown report</h3>
              </div>
              <p>
                {p.scenes.length
                  ? "Read the script, scene details, sample prompts and blueprint in one text file."
                  : "Get the full voice script in one text file. Analyze scenes to add visual details."}
              </p>
              <small>{report}</small>
              <div className="row wrap">
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => getFile(report)}
                >
                  <I.Download /> Download MD
                </button>
                <button
                  aria-expanded={preview}
                  aria-controls="markdown-preview"
                  onClick={() => showPreview(!preview)}
                >
                  <I.ScrollText /> {preview ? "Hide preview" : "Preview & copy"}
                </button>
              </div>
            </section>
          )}
          {hasArchive && (
            <section className="panel exportFormat">
              <div className="row">
                <I.FileArchive />
                <h3>ZIP archive</h3>
              </div>
              <p>
                Get the Markdown report, detailed files and editing skills.
                Adding PDFs takes longer.
              </p>
              <small>{archive}</small>
              <div className="row wrap">
                <button
                  disabled={busy || !!active}
                  onClick={() => getFile(archive)}
                >
                  <I.Download /> Download ZIP
                </button>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={includePdfs}
                    onChange={(e) => {
                      setPdfs(e.target.checked);
                      localStorage.setItem(
                        "kewat-zip-pdfs",
                        String(e.target.checked),
                      );
                    }}
                  />
                  Include PDFs
                </label>
              </div>
            </section>
          )}
        </div>
      )}
      {hasReport && preview && (
        <MarkdownPreview
          {...{ p, copy, notify }}
          close={() => showPreview(false)}
        />
      )}
      <div className="row wrap">
        <button onClick={() => go("Asset Library")}>
          <I.Image /> Asset Library
        </button>
        <MaterialDownload {...{ p, active, exportFile }} />
      </div>
      {["Packages", "Individual files"].map((label, i) => {
        const group = otherFiles.filter(
          (name) => name.endsWith(".zip") === (i === 0),
        );
        return group.length ? (
          <section key={label} className="panel exportFiles">
            <h3>{label}</h3>
            <div className="cards">
              {group.map((name) => (
                <button
                  key={name}
                  disabled={busy || !!active}
                  onClick={() => getFile(name)}
                >
                  <I.Download /> {name}
                </button>
              ))}
            </div>
          </section>
        ) : null;
      })}
    </div>
  );
}
