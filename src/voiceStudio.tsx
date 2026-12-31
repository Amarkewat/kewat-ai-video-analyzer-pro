import { useEffect, useMemo, useRef, useState } from "react";
import { api, BASE, Data, I } from "./ui";

const root = BASE + "/studio";
const languages: Record<string, string> = {
  hi: "Hindi",
  en: "English",
  mr: "Marathi",
};
const line =
  "नमस्कार दोस्तों, आज हम सीखेंगे कि वीडियो की पूरी हिंदी स्क्रिप्ट एक क्लिक में कैसे निकालें।";
const defaults = { language: "hi", speed: 1, pitch: 0, pause_ms: 350 };
const seconds = (v: number) => v.toFixed(1) + " s";

// Trim locally, even for a long recording. The server only needs the selected phrase.
function wav(samples: Float32Array) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buf);
  const tag = (offset: number, s: string) =>
    Array.from(s).forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
  tag(0, "RIFF");
  view.setUint32(4, buf.byteLength - 8, true);
  tag(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 24000, true);
  view.setUint32(28, 48000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  tag(36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++)
    view.setInt16(
      44 + i * 2,
      Math.round(Math.max(-1, Math.min(1, samples[i])) * 32767),
      true,
    );
  return new Blob([buf], { type: "audio/wav" });
}

function AddVoice({ sample, setSample, close, saved, notify, canClose }: Data) {
  const [pcm, setPcm] = useState<Float32Array>();
  const [start, setStart] = useState(0),
    [length, setLength] = useState(10);
  const [name, setName] = useState(""),
    [words, setWords] = useState("");
  const [permission, setPermission] = useState(false),
    [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [recording, setRecording] = useState(false);
  const [preview, setPreview] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const mic = useRef<MediaRecorder | null>(null);
  const stopTimer = useRef<number>(0);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      window.clearTimeout(stopTimer.current);
      mic.current?.stream.getTracks().forEach((x) => x.stop());
    };
  }, []);
  useEffect(() => {
    let valid = true;
    setPcm(undefined);
    setError("");
    setPermission(false);
    setWords("");
    if (!sample) return;
    if (sample.size > 32 * 1024 ** 2) {
      setError("Choose a file under 32 MB.");
      return;
    }
    const ctx = new OfflineAudioContext(1, 1, 24000);
    sample
      .arrayBuffer()
      .then((data: ArrayBuffer) => ctx.decodeAudioData(data))
      .then((audio: AudioBuffer) => {
        if (!valid) return;
        if (audio.duration < 3 || audio.duration > 3600) throw Error();
        const mono = new Float32Array(audio.length);
        for (let c = 0; c < audio.numberOfChannels; c++) {
          const ch = audio.getChannelData(c);
          for (let i = 0; i < ch.length; i++)
            mono[i] += ch[i] / audio.numberOfChannels;
        }
        setStart(0);
        setLength(Math.min(10, Math.floor(audio.duration * 100) / 100));
        setPcm(mono);
      })
      .catch(() => {
        if (valid)
          setError(
            "Choose a playable audio clip with at least 3 seconds of speech.",
          );
      });
    return () => {
      valid = false;
    };
  }, [sample]);
  const duration = pcm ? pcm.length / 24000 : 0;
  const clip = useMemo(
    () =>
      pcm
        ? wav(
            pcm.subarray(
              Math.round(start * 24000),
              Math.round((start + length) * 24000),
            ),
          )
        : null,
    [pcm, start, length],
  );
  useEffect(() => {
    if (!clip) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(clip);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [clip]);
  const peaks = useMemo(() => {
    if (!pcm) return [];
    const stride = Math.floor(pcm.length / 90);
    return Array.from({ length: 90 }, (_, i) => {
      let peak = 0;
      for (let k = i * stride; k < (i + 1) * stride; k += 6)
        peak = Math.max(peak, Math.abs(pcm[k]));
      return Math.max(5, Math.sqrt(peak) * 100);
    });
  }, [pcm]);
  const stop = () => {
    window.clearTimeout(stopTimer.current);
    if (mic.current?.state === "recording") mic.current.stop();
  };
  async function record() {
    if (mic.current?.state === "recording") {
      stop();
      return;
    }
    let stream: MediaStream | undefined;
    try {
      setRecording(true);
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mounted.current) {
        stream.getTracks().forEach((x) => x.stop());
        return;
      }
      const recorder = new MediaRecorder(stream);
      mic.current = recorder;
      const blocks: Blob[] = [];
      recorder.ondataavailable = (e) => blocks.push(e.data);
      recorder.onstop = () => {
        recorder.stream.getTracks().forEach((x) => x.stop());
        if (!mounted.current) return;
        setRecording(false);
        setSample(
          new File(blocks, "Recorded sample", { type: recorder.mimeType }),
        );
      };
      recorder.start();
      stopTimer.current = window.setTimeout(stop, 20000);
    } catch {
      stream?.getTracks().forEach((x) => x.stop());
      setRecording(false);
      setError(
        "Microphone unavailable. Check browser access or choose an audio file.",
      );
    }
  }
  async function save() {
    if (!clip || !permission || saving || recording) return;
    const form = new FormData();
    form.append("file", clip, "voice.wav");
    for (const [key, value] of Object.entries({
      name,
      transcript: words,
      start: 0,
      length,
      consent: permission,
    }))
      form.append(key, String(value));
    setSaving(true);
    try {
      const profile = await api("/studio/profiles", form);
      saved(profile);
    } catch (e: any) {
      notify(e.message);
      setSaving(false);
    }
  }
  return (
    <section className="panel stack addVoice">
      <div className="row between wrap">
        <h3>Add a voice</h3>
        {canClose && (
          <button className="link" disabled={saving} onClick={close}>
            Cancel
          </button>
        )}
      </div>
      <p>
        Use one speaker in a quiet room. Record or select 3–20 seconds of clear
        speech.
      </p>
      <div className="row wrap">
        <button
          onClick={() => input.current?.click()}
          disabled={saving || recording}
        >
          <I.Upload />
          Choose audio
        </button>
        <input
          hidden
          type="file"
          ref={input}
          accept="audio/*"
          aria-label="Voice sample"
          onChange={(e) => {
            if (e.target.files?.[0]) setSample(e.target.files[0]);
            e.target.value = "";
          }}
        />
        {typeof MediaRecorder !== "undefined" &&
          typeof navigator.mediaDevices?.getUserMedia === "function" && (
            <button onClick={record} disabled={saving}>
              <I.Mic />
              {recording ? "Stop recording" : "Record"}
            </button>
          )}
      </div>
      {recording && (
        <p role="status">
          Recording up to 20 seconds. Stop when the sentence is complete.
        </p>
      )}
      {error && (
        <p role="alert" className="warn">
          {error}
        </p>
      )}
      {!sample && !recording && (
        <small>
          WAV, MP3 or M4A · Up to 32 MB
          <br />
          Only the selected clip is saved on this Mac.
        </small>
      )}
      {sample && !pcm && !error && <small role="status">Reading audio…</small>}
      {pcm && (
        <>
          <small>
            {sample?.name} · {seconds(duration)}
          </small>
          <div className="voiceWave" aria-hidden>
            {peaks.map((h, i) => (
              <i
                key={i}
                className={
                  (duration * (i + 0.5)) / 90 >= start &&
                  (duration * (i + 0.5)) / 90 < start + length
                    ? "chosen"
                    : ""
                }
                style={{ height: h + "%" }}
              />
            ))}
          </div>
          <label>
            Start · {seconds(start)}
            <input
              type="range"
              min={0}
              max={Math.max(0, duration - 3)}
              step=".01"
              value={start}
              onChange={(e) => {
                const a = Number(e.target.value);
                setStart(a);
                setLength(
                  Math.min(length, Math.floor((duration - a) * 100) / 100),
                );
              }}
            />
          </label>
          <label>
            Sample length · {seconds(length)}
            <input
              type="range"
              min={3}
              max={Math.min(20, duration - start)}
              step=".01"
              value={length}
              onChange={(e) => setLength(Number(e.target.value))}
            />
          </label>
          {preview && (
            <audio controls src={preview} aria-label="Selected clip" />
          )}
          <label>
            Voice name
            <input
              maxLength={50}
              value={name}
              placeholder="My voice"
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label>
            Words in this clip
            <textarea
              dir="auto"
              rows={3}
              maxLength={1200}
              placeholder="Type exactly what you hear in the preview"
              value={words}
              onChange={(e) => setWords(e.target.value)}
            />
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={permission}
              onChange={(e) => setPermission(e.target.checked)}
            />
            This is my voice or I have permission to use it.
          </label>
          <button
            className="primary"
            disabled={
              saving ||
              recording ||
              !name.trim() ||
              !permission ||
              !words.trim() ||
              length < 3
            }
            onClick={save}
          >
            {saving ? "Saving…" : "Save voice"}
          </button>
        </>
      )}
    </section>
  );
}

export function VoiceStudio({
  project,
  notify,
  queue,
  active,
  sample,
  setSample,
  narration,
  setNarration,
  jobs,
}: Data) {
  const [library, setLibrary] = useState<Data>();
  const [err, setErr] = useState("");
  const [selected, select] = useState("");
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [config, tune] = useState(defaults);
  const [selectedTake, pick] = useState("");
  const recent = jobs.find((j: Data) => j.kind === "voiceover");
  const seq = useRef(0);
  async function refresh() {
    const request = ++seq.current;
    try {
      const result = await api("/studio");
      if (seq.current === request) {
        setLibrary(result);
        setErr("");
      }
    } catch (e: any) {
      if (seq.current === request) setErr(e.message);
    }
  }
  useEffect(() => {
    refresh();
  }, [recent?.id, recent?.status]);
  useEffect(() => {
    if (recent?.status === "complete" && recent?.result?.take)
      pick(recent.result.take);
  }, [recent?.result?.take]);
  const profiles: Data[] = library?.profiles || [],
    takes: Data[] = library?.takes || [];
  const current = profiles.find((v) => v.id === selected) || profiles[0];
  const playing = takes.find((t) => t.id === selectedTake) || takes[0];
  const ready = library?.model && library?.runtime;
  function replace(text: string) {
    if (
      !narration.trim() ||
      narration === text ||
      window.confirm("Replace the current Voice Studio script?")
    ) {
      setNarration(text);
      return true;
    }
    return false;
  }
  function close() {
    setAdding(false);
    setSample(undefined);
  }
  async function remove(kind: "profiles" | "takes", item: Data) {
    if (
      !window.confirm(
        kind === "profiles"
          ? "Delete this saved voice sample and its transcript? Existing voiceovers and the original file will stay."
          : "Delete this voiceover, both audio formats and its saved script? Downloaded copies will stay.",
      )
    )
      return;
    try {
      await api("/studio/" + kind + "/" + item.id, undefined, "DELETE");
      await refresh();
      notify(kind === "profiles" ? "Voice removed" : "Voiceover removed");
    } catch (e: any) {
      notify(e.message);
    }
  }
  const render = async () => {
    if (busy || !current) return;
    setBusy(true);
    try {
      await queue("/studio/generate", {
        profile: current.id,
        text: narration,
        ...config,
      });
      notify("Voiceover queued on this Mac");
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };
  const inProgress = active?.kind === "voiceover";
  const add = adding || !!sample || !current;
  if (!library)
    return (
      <div className="panel" role="status">
        {err || "Opening Voice Studio…"}
        {err && <button onClick={refresh}>Retry</button>}
      </div>
    );
  return (
    <div className="voiceStudio stack">
      <div className="row between wrap">
        <p>
          Turn your script into a voiceover. Your voice and audio stay on this
          Mac.
        </p>
        <span className={ready ? "voiceBadge" : "warn"}>
          <I.Cpu />
          {ready ? "OmniVoice · Local" : "Setup needed"}
        </span>
      </div>
      {!ready && (
        <section className="panel stack">
          <h3>Local voice setup</h3>
          <p>
            Missing{" "}
            {!library.runtime && !library.model
              ? "the OmniVoice Python runtime and model"
              : !library.runtime
                ? "the OmniVoice Python runtime"
                : "the local OmniVoice model"}
            . Configure the installed files using the Voice Studio section of
            the user guide. No download runs automatically.
          </p>
          <button onClick={refresh}>Check again</button>
        </section>
      )}
      {err && (
        <p role="alert" className="warn">
          {err}
        </p>
      )}
      <div className="voiceGrid">
        {add ? (
          <AddVoice
            {...{ sample, setSample, close, notify }}
            canClose={!!current}
            saved={(v: Data) => {
              select(v.id);
              refresh();
              close();
              notify("Voice saved on this Mac");
            }}
          />
        ) : (
          <section className="panel stack voicePicker">
            <div className="row between">
              <h3>My voices</h3>
              <button className="link" onClick={() => setAdding(true)}>
                <I.Plus />
                Add voice
              </button>
            </div>
            <label>
              Voice profile
              <select
                value={current.id}
                onChange={(e) => select(e.target.value)}
              >
                {profiles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name}
                  </option>
                ))}
              </select>
            </label>
            <div className="voiceRef stack">
              <div className="row">
                <span className="creatorIcon">
                  <I.AudioLines />
                </span>
                <div>
                  <b>{current.name}</b>
                  <small>Original sample · {seconds(current.duration)}</small>
                </div>
              </div>
              <audio
                controls
                preload="metadata"
                src={root + "/profiles/" + current.id + "/reference.wav"}
                aria-label="Original voice sample"
              />
            </div>
            <small className="row">
              <I.ShieldCheck />
              Private library · excluded from project exports and backups
            </small>
            <button
              className="link deleteLink"
              disabled={inProgress}
              onClick={() => remove("profiles", current)}
            >
              <I.Trash2 />
              Delete voice
            </button>
          </section>
        )}
        <section className="panel stack voiceEditor">
          <div className="row between wrap">
            <h3>Narration script</h3>
            <div className="row wrap">
              {project?.voice?.text && (
                <button
                  className="link"
                  onClick={() => replace(project.voice.text)}
                >
                  <I.ScrollText />
                  Use full script
                </button>
              )}
              {narration ? (
                <button className="link" onClick={() => setNarration("")}>
                  Clear
                </button>
              ) : (
                <button className="link" onClick={() => setNarration(line)}>
                  Try a Hindi example
                </button>
              )}
            </div>
          </div>
          <textarea
            dir="auto"
            aria-label="Narration script"
            rows={6}
            placeholder="Write or paste your script here. Start a new line to add a pause."
            maxLength={40000}
            value={narration}
            onChange={(e) => setNarration(e.target.value)}
          />
          <div className="row wrap between">
            <label className="row">
              Language
              <select
                value={config.language}
                onChange={(e) => tune({ ...config, language: e.target.value })}
              >
                {Object.entries(languages).map(([id, name]) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <small>
              {narration.trim() ? narration.trim().split(/\s+/).length : 0}{" "}
              words · {narration.length.toLocaleString()} / 40,000
            </small>
          </div>
          <div className="readSettings">
            {(
              [
                [
                  "speed",
                  "Speed",
                  0.75,
                  1.25,
                  0.05,
                  config.speed.toFixed(2) + "×",
                ],
                [
                  "pitch",
                  "Pitch",
                  -3,
                  3,
                  1,
                  (config.pitch > 0 ? "+" : "") + config.pitch + " st",
                ],
                [
                  "pause_ms",
                  "Line pause",
                  0,
                  2000,
                  50,
                  config.pause_ms + " ms",
                ],
              ] as const
            ).map(([k, title, min, max, step, value]) => (
              <label key={k}>
                {title}
                <b>{value}</b>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={step}
                  value={config[k]}
                  onChange={(e) =>
                    tune({ ...config, [k]: Number(e.target.value) })
                  }
                />
              </label>
            ))}
          </div>
          <div className="row between wrap">
            <button
              className="link"
              onClick={() => tune({ ...defaults, language: config.language })}
            >
              <I.RotateCcw />
              Reset controls
            </button>
            <button
              className="primary"
              disabled={
                add ||
                !ready ||
                !narration.trim() ||
                narration.length > 40000 ||
                busy ||
                !!active
              }
              onClick={render}
            >
              <I.Mic />
              {inProgress ? "Generating…" : "Generate voiceover"}
            </button>
          </div>
          {active && (
            <small role="status">
              {inProgress
                ? active.stage
                : "Wait for the current task to finish."}
            </small>
          )}
          {!active && recent?.status === "failed" && (
            <small role="alert" className="warn">
              {recent.error}
            </small>
          )}
        </section>
      </div>
      <section className="panel stack voiceLibrary">
        <div className="row between wrap">
          <h3>
            Voiceovers <small>({takes.length})</small>
          </h3>
          {playing && (
            <button
              className="link"
              onClick={() => {
                if (replace(playing.text))
                  tune({
                    language: playing.language,
                    speed: playing.speed,
                    pitch: playing.pitch,
                    pause_ms: playing.pause_ms,
                  });
              }}
            >
              <I.Pencil />
              Reuse script
            </button>
          )}
        </div>
        {!playing ? (
          <p>
            Your generated audio will appear here for playback and download.
          </p>
        ) : (
          <>
            <div className="takeGrid">
              <div className="takeList">
                {takes.map((t) => (
                  <button
                    className={t === playing ? "chosen" : ""}
                    key={t.id}
                    onClick={() => pick(t.id)}
                  >
                    <I.Play />
                    <span>
                      <b>
                        {t.name} · {seconds(t.duration)}
                      </b>
                      <small dir="auto">{t.text}</small>
                    </span>
                  </button>
                ))}
              </div>
              <div className="stack takeDetail">
                <div className="row between wrap">
                  <small>
                    AI voice · {languages[playing.language]} ·{" "}
                    {new Date(playing.created * 1000).toLocaleString()}
                  </small>
                  <button
                    className="link deleteLink"
                    onClick={() => remove("takes", playing)}
                  >
                    <I.Trash2 />
                    Delete audio
                  </button>
                </div>
                <p dir="auto">{playing.text}</p>
                <audio
                  controls
                  preload="metadata"
                  aria-label="Generated voiceover"
                  src={root + "/takes/" + playing.id + "/voice.wav"}
                />
                <div className="row wrap">
                  {["mp3", "wav"].map((ext) => (
                    <a
                      className="btn"
                      key={ext}
                      download
                      href={
                        root +
                        "/takes/" +
                        playing.id +
                        "/voice." +
                        ext +
                        "?download=true"
                      }
                    >
                      <I.Download />
                      Download {ext.toUpperCase()}
                    </a>
                  ))}
                </div>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
