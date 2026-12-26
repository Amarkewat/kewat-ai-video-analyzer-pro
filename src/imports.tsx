import { useState } from "react";
import { Data, Details, I, Select, VideoDownload } from "./ui";

const instagramHost = /^(?:www\.|m\.)?instagram\.com$/i;
export function isInstagramLink(raw: string) {
  try {
    return instagramHost.test(new URL(raw.trim()).hostname);
  } catch {
    return false;
  }
}
export function validInstagramLink(raw: string) {
  const link = raw
    .trim()
    .replace(/^https:\/\/[^/]+/i, (host) => host.toLowerCase());
  if (
    /^https:\/\/(?:www\.|m\.)?instagram\.com(?::443)?\/share\/(?:reel\/|p\/)?[A-Za-z0-9_-]{3,64}\/?(?:[?#][^\s\\]*)?$/.test(
      link,
    )
  )
    return true;
  const match =
    /^https:\/\/(?:www\.|m\.)?instagram\.com(?::443)?\/(?:(?!share\/)[A-Za-z0-9_][A-Za-z0-9_.]{0,29}\/)?(?:reels?|p|tv)\/([A-Za-z0-9_-]{3,28})\/?(?:[?#][^\s\\]*)?$/.exec(
      link,
    );
  return !!match && match[1] !== "audio";
}

export function ImportVideo({
  instagram,
  transfer,
  jobs,
  projects,
  jobRow,
  choose,
  open,
}: Data) {
  const [url, setUrl] = useState("");
  const [quality, setQuality] = useState("720");
  const [authorized, allow] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [previewId, setPreviewId] = useState("");
  const ig = instagram || isInstagramLink(url);
  const invalid = ig && !!url.trim() && !validInstagramLink(url);
  const busy =
    requesting ||
    jobs.some(
      (j: Data) =>
        ["import", "preview", "model"].includes(j.kind) &&
        ["queued", "running", "cancelling"].includes(j.status),
    );
  const history = jobs.filter(
    (j: Data) =>
      ["import", "preview"].includes(j.kind) &&
      (j.platform === "instagram") === ig,
  );
  const preview = history.find(
    (j: Data) => j.id === previewId && j.status === "complete",
  )?.result;
  const ready = !!url.trim() && !invalid && authorized && !busy;
  const submit = async (preview: boolean) => {
    if (!ready) return;
    setRequesting(true);
    allow(false);
    try {
      const id = await transfer({
        url: url.trim(),
        quality: ig ? "best" : quality,
        platform: ig ? "instagram" : undefined,
        preview,
      });
      if (preview) setPreviewId(id || "");
    } finally {
      setRequesting(false);
    }
  };
  return (
    <div className="stack">
      <section className="panel stack importPanel">
        <div className="row importLead">
          <div className="importIcon">{ig ? <I.Instagram /> : <I.Link2 />}</div>
          <div>
            <h3>
              {ig
                ? "Import a Reel or video post"
                : "Import a YouTube video or media link"}
            </h3>
            <p>
              {ig
                ? "In Instagram, open a public video and choose Share → Copy link."
                : "Paste a YouTube video, Short, share link or direct HTTPS media URL."}
            </p>
          </div>
        </div>
        <label>
          {ig ? "Instagram video URL" : "Video URL"}
          <input
            type="url"
            value={url}
            placeholder={
              ig
                ? "https://www.instagram.com/reel/…"
                : "https://www.youtube.com/watch?v=…"
            }
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            disabled={busy}
            aria-invalid={invalid}
            onChange={(e) => {
              setUrl(e.target.value);
              allow(false);
              setPreviewId("");
            }}
          />
        </label>
        {invalid && (
          <p role="alert" className="warn">
            Use an Instagram link with /reel/, /p/ or /tv/. For a shared
            redirect, open the post and copy its full link.
          </p>
        )}
        {ig ? (
          <small>
            One video per link · Best available quality · No Instagram login or
            browser cookies
          </small>
        ) : (
          <Select
            label="Maximum quality · YouTube"
            value={quality}
            change={setQuality}
            options={["360", "480", "720", "1080", "best", "audio"]}
          />
        )}
        <label className="check">
          <input
            type="checkbox"
            checked={authorized}
            disabled={busy || invalid || !url.trim()}
            onChange={(e) => allow(e.target.checked)}
          />
          I have permission to import this video and allow this online transfer.
        </label>
        <div className="row wrap">
          <button
            className="primary"
            disabled={!ready}
            onClick={() => submit(false)}
          >
            <I.Download /> Import locally
          </button>
          <button disabled={!ready} onClick={() => submit(true)}>
            Check metadata
          </button>
        </div>
        {preview && (
          <section className="importPreview">
            <h3>Video details</h3>
            <Details data={preview} />
          </section>
        )}
        <small className="row">
          <I.ShieldCheck />
          The app returns to offline mode after each check or import.
        </small>
      </section>
      <section className="panel row between wrap">
        <div>
          <h3>Already have the file?</h3>
          <p>
            {ig
              ? "Choose a saved video for private posts, carousels or links that require login."
              : "Choose a local video or audio file for offline analysis."}
          </p>
        </div>
        <button onClick={choose}>
          <I.Upload />
          {ig ? "Choose saved video" : "Upload instead"}
        </button>
      </section>
      {!!history.length && (
        <section className="panel">
          <h3>{ig ? "Instagram import history" : "Import history"}</h3>
          {history.map((j: Data) => (
            <div key={j.id}>
              {jobRow(j)}
              {j.kind === "import" && j.status === "complete" && j.project && (
                <div className="row wrap">
                  <VideoDownload
                    project={projects.find((p: Data) => p.id === j.project)}
                  />
                  <button className="link" onClick={() => open(j.project)}>
                    Open project <I.ArrowRight />
                  </button>
                </div>
              )}
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
