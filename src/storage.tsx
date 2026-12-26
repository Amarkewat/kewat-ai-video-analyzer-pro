import { useEffect, useRef, useState } from "react";
import { api, Data, I, ProgressMeter } from "./ui";

export type StorageSelection = { id: string; direct?: boolean };

export function space(bytes: number) {
  const units = ["B", "KB", "MB", "GB", "TB"];
  const order =
    bytes > 0 ? Math.min(4, Math.floor(Math.log(bytes) / Math.log(1024))) : 0;
  return (
    (bytes / 1024 ** order).toLocaleString(undefined, {
      maximumFractionDigits: 1,
    }) +
    " " +
    units[order]
  );
}

const labels: Record<string, string> = {
  original: "Imported media",
  frames: "Reference frames",
  audio: "Extracted audio",
  analysis: "Analysis & assets",
  exports: "Saved exports",
};

export function StorageDialog({
  selection,
  jobs,
  close,
  removed,
  refresh,
}: {
  selection: StorageSelection;
  jobs: Data[];
  close: () => void;
  removed: (id: string, bytes: number) => void;
  refresh: () => Promise<any>;
}) {
  const { id, direct } = selection;
  const path = "/projects/" + id;
  const dialog = useRef<HTMLDialogElement>(null);
  const [info, setInfo] = useState<Data>();
  const [step, setStep] = useState<
    "choose" | "direct" | "saving" | "saved" | "verified"
  >(direct ? "direct" : "choose");
  const [jobId, setJob] = useState("");
  const [after, setAfter] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState("");
  const [backup, setBackup] = useState<Data>();
  const job = jobs.find((j) => j.id === jobId);
  const active = jobs.find(
    (j) =>
      j.project === id &&
      ["queued", "running", "cancelling"].includes(j.status),
  );
  useEffect(() => {
    dialog.current?.showModal();
    return () => dialog.current?.close();
  }, []);
  useEffect(() => {
    let stale = false;
    api(path + "/storage")
      .then((d) => {
        if (!stale) setInfo(d);
      })
      .catch((e) => {
        if (!stale) setError(e.message);
      });
    return () => {
      stale = true;
    };
  }, [path, active?.id]);
  useEffect(() => {
    if (step !== "saving" || !job) return;
    if (job.status === "complete" && job.result?.path) {
      setBackup(job);
      setStep(after ? "verified" : "saved");
    } else if (["failed", "interrupted", "cancelled"].includes(job.status)) {
      setError(job.error || "Backup cancelled. All project files were kept.");
      setStep("choose");
    }
  }, [job, step, after]);
  const save = async (remove: boolean) => {
    setWaiting(true);
    setError("");
    setAfter(remove);
    try {
      const jid = await api(path + "/backup", {});
      setJob(jid);
      setStep("saving");
      await refresh();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setWaiting(false);
    }
  };
  const remove = async () => {
    if (!info || waiting) return;
    setWaiting(true);
    setError("");
    try {
      const response = await api(path + "/edit", {
        action: "delete",
        confirm: id,
        mode: step === "verified" ? "saved" : "direct",
        backup: backup?.id,
        revision: info.revision,
      });
      removed(id, response.removed);
    } catch (e: any) {
      setError(e.message);
      setWaiting(false);
    }
  };
  const blocked = !!active || info?.busy || waiting;
  const confirmation = step === "verified" || step === "direct";
  const existing = jobs.find(
    (j) =>
      j.kind === "backup" &&
      j.status === "complete" &&
      j.project === id &&
      j.result?.revision === info?.revision,
  );
  const heading = {
    choose: "Project storage",
    saving: "Saving all material",
    saved: "Backup verified",
    verified: "Backup verified",
    direct: "Delete this project?",
  }[step];
  return (
    <dialog
      ref={dialog}
      aria-labelledby="storage-title"
      className="storageDialog"
      onCancel={(e) => {
        e.preventDefault();
        if (!waiting) close();
      }}
    >
      <div className="row between">
        <h3 id="storage-title" className="row">
          {step === "direct" ? (
            <I.Trash2 />
          ) : backup && step !== "choose" ? (
            <I.CircleCheck />
          ) : (
            <I.HardDrive />
          )}
          {heading}
        </h3>
        <button
          disabled={waiting}
          className="bare"
          aria-label="Close storage"
          onClick={close}
        >
          <I.X />
        </button>
      </div>
      {info && (
        <>
          <div className="storageCard">
            <div className="row between">
              <b>{info.name}</b>
              <b>{space(info.total)}</b>
            </div>
            <div className="storageMeter" aria-hidden="true">
              {Object.entries(info.sizes).map(([k, v]: any) => (
                <span
                  key={k}
                  className={"part-" + k}
                  style={{ width: (100 * v) / Math.max(1, info.total) + "%" }}
                />
              ))}
            </div>
            <div className="storageLegend">
              {Object.entries(info.sizes).map(([key, bytes]: any) => (
                <span key={key}>
                  <i className={"part-" + key} />
                  {labels[key]} <b>{space(bytes)}</b>
                </span>
              ))}
            </div>
          </div>
          {step === "choose" && (
            <>
              <p>
                Save one restorable ZIP with the imported media, frames, audio,
                analysis, asset prompts and all existing exports.
              </p>
              <div className="backupPath">
                <I.FolderOpen />
                <span>{info.directory}</span>
              </div>
              <p className="muted">
                A backup on this disk still uses space. You can move it to an
                external drive later.
              </p>
              {existing && (
                <button
                  disabled={blocked}
                  className="link"
                  onClick={() => {
                    setError("");
                    setBackup(existing);
                    setStep("verified");
                  }}
                >
                  Review last backup before deleting <I.ArrowRight />
                </button>
              )}
            </>
          )}
          {step === "saving" && (
            <>
              <p>
                {job?.stage || "Preparing ZIP…"} · The project stays in your
                library until you confirm deletion.
              </p>
              <ProgressMeter
                label="Backup progress"
                done={job?.done}
                total={job?.total}
              />
              <div className="storageActions">
                <button
                  onClick={() =>
                    api("/jobs/" + jobId + "/cancel", {}).catch((e) =>
                      setError(e.message),
                    )
                  }
                >
                  Cancel backup
                </button>
              </div>
            </>
          )}
          {backup && ["saved", "verified"].includes(step) && (
            <>
              <p className="ok">
                Saved and checked {backup.result.count} files ·{" "}
                {space(backup.result.size)} ZIP
              </p>
              <div className="backupPath">
                <I.FileArchive />
                <span>{backup.result.path}</span>
                <button
                  className="bare"
                  title="Copy backup path"
                  onClick={() =>
                    navigator.clipboard
                      .writeText(backup.result.path)
                      .catch(() => setError("Select the path to copy it."))
                  }
                >
                  <I.Copy />
                </button>
              </div>
              <p>
                Restore this ZIP anytime from Project History → Import project.
              </p>
            </>
          )}
          {confirmation && (
            <p className="deleteNotice">
              Permanently remove the app’s copy of this project, including its
              media, analysis, assets, exports and job history.{" "}
              {step === "direct"
                ? "No new backup will be made. "
                : "The verified backup stays on disk. "}
              Your source files outside the library and previous downloads are
              untouched.
            </p>
          )}
          {blocked && !waiting && step !== "saving" && (
            <p className="warn">
              Wait for this project’s active task to finish or cancel it in
              System Monitor.
            </p>
          )}
          {step === "choose" && (
            <div className="storageActions">
              <button
                disabled={blocked}
                className="deleteLink"
                onClick={() => {
                  setError("");
                  setStep("direct");
                }}
              >
                <I.Trash2 /> Delete only
              </button>
              <button disabled={blocked} onClick={() => save(false)}>
                Save all
              </button>
              <button
                className="primary"
                disabled={blocked}
                onClick={() => save(true)}
              >
                <I.FileArchive /> Save all &amp; delete
              </button>
            </div>
          )}
          {step === "saved" && (
            <div className="storageActions">
              <button
                className="deleteLink"
                onClick={() => setStep("verified")}
              >
                Delete local copy…
              </button>
              <button className="primary" onClick={close}>
                Done
              </button>
            </div>
          )}
          {confirmation && (
            <div className="storageActions">
              <button
                className="bare"
                disabled={waiting}
                onClick={() => {
                  setError("");
                  setStep("choose");
                }}
              >
                Storage options
              </button>
              <button disabled={waiting} onClick={close}>
                Keep project
              </button>
              <button
                disabled={blocked}
                className="dangerButton"
                onClick={remove}
              >
                <I.Trash2 />
                {waiting ? "Checking…" : "Delete project"}
              </button>
            </div>
          )}
        </>
      )}
      {!info && !error && <p>Measuring storage…</p>}
      {error && (
        <p className="warn" role="alert">
          {error}
        </p>
      )}
    </dialog>
  );
}
