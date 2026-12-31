import { useEffect, useRef } from "react";
import { Data, download, I, time } from "./ui";

function clock(ms: number) {
  if (ms >= 86400000) return "24:00:00";
  return time(ms).replace(/\.000$/, "");
}

function MissingScript({ p, view, ready, active, analyze, go }: Data) {
  const stage = p.stages.transcription;
  const inProgress = active?.project === p.id && active.kind === "analysis";
  const attempted = useRef(false);
  const transcribe = () =>
    analyze(stage?.completed ? ["transcription"] : [], {
      mode: "Custom",
      modules: p.scenes.length
        ? ["transcription", "script"]
        : ["transcription"],
      fill_missing: true,
    });

  // One request per explicit Full Script visit. Never restart a cancelled job
  // or replace an existing transcription just because the page re-rendered.
  useEffect(() => {
    if (attempted.current || view !== "Full Script") return;
    attempted.current = true;
    if (
      p.meta.audio &&
      ready &&
      !active &&
      !p.transcript.length &&
      !stage?.completed
    )
      transcribe();
  }, [view, p, ready, active, stage, transcribe]);

  if (!p.meta.audio)
    return (
      <section className="panel">
        <h3>No audio track</h3>
        <p>Choose a recording with speech to get a script.</p>
        <button onClick={() => go("New Analysis")}>Choose another file</button>
      </section>
    );
  if (inProgress)
    return (
      <section className="panel" role="status">
        <h3>Processing locally…</h3>
        <p>The script will appear here as soon as transcription finishes.</p>
      </section>
    );
  if (!ready)
    return (
      <section className="panel">
        <h3>Speech recognition needs setup</h3>
        <p>
          Select an installed Whisper model in Settings and check whisper-cli in
          Model Manager.
        </p>
        <div className="row wrap">
          <button onClick={() => go("Settings")}>Settings</button>
          <button onClick={() => go("Model Manager")}>Model Manager</button>
        </div>
      </section>
    );
  return (
    <section className="panel">
      <h3>No script available yet</h3>
      <p>
        {stage?.error ||
          (stage?.completed
            ? "No speech was recognized. Check the language and speech model in Settings."
            : active
              ? "Wait for the current job to finish before starting transcription."
              : "Transcribe speech locally to read the script.")}
      </p>
      <button className="primary" disabled={!!active} onClick={transcribe}>
        <I.Mic /> Transcribe speech
      </button>
    </section>
  );
}

export function VoiceScript(props: Data) {
  const { p, view, now, seek, player, copy, exportFile, active, go } = props;
  const voice = p.voice;
  if (!voice) return <MissingScript {...props} />;
  const needsHindi = /\p{Script=Arabic}/u.test(voice.text);
  const working = active?.project === p.id && active.kind === "analysis";
  const retryHindi = () => {
    if (
      voice.edited_segments &&
      !window.confirm("Re-transcribe from audio and replace your text edits?")
    )
      return;
    props.analyze(["transcription"], {
      mode: "Custom",
      language: "hi",
      hindi_script: true,
      modules: p.scenes.length
        ? ["transcription", "script"]
        : ["transcription"],
      fill_missing: true,
    });
  };
  if (view === "Full Script")
    return (
      <section className="panel voiceText">
        <div className="row between wrap">
          <div className="row wrap">
            {needsHindi && (
              <button
                lang="hi"
                className="primary"
                disabled={!!active}
                onClick={retryHindi}
              >
                <I.Languages />
                {working ? "हिंदी तैयार हो रही है…" : "हिंदी में लिखें"}
              </button>
            )}
            <button className="primary" onClick={() => copy(voice.text)}>
              <I.Copy /> Copy script
            </button>
            <button
              onClick={() =>
                active
                  ? download("Full_Voice_Script.txt", voice.text)
                  : exportFile("Full_Voice_Script.txt")
              }
            >
              <I.Download /> Download TXT
            </button>
          </div>
          <div className="row wrap">
            <button className="link" onClick={() => go("Voice Studio")}>
              <I.Mic /> Voice Studio
            </button>
            <button className="link" onClick={() => go("SEO Generator")}>
              <I.Youtube /> SEO Generator
            </button>
            <button className="link" onClick={() => go("Minute Timeline")}>
              <I.Clock3 /> Minute Timeline <I.ArrowRight />
            </button>
          </div>
        </div>
        {needsHindi && !working && p.stages.transcription?.error && (
          <p role="alert" className="warn">
            {p.stages.transcription.error}
          </p>
        )}
        <article aria-label="Full spoken text" dir="auto">
          {voice.text}
        </article>
      </section>
    );

  const rows: Data[] = voice.minutes;
  const max = Math.max(1, ...rows.map((r) => r.words));
  const currentIndex = Math.min(rows.length - 1, Math.floor(now / 60000));
  const minute = rows[currentIndex];
  return (
    <div className="stack">
      <section className="panel row between wrap voiceStats">
        <div className="row wrap">
          <div>
            <small>Total words</small>
            <b>{voice.words.toLocaleString()}</b>
          </div>
          <div>
            <small>Avg. words/min</small>
            <b>{voice.average_wpm.toLocaleString()}</b>
          </div>
          <div>
            <small>Duration</small>
            <b>{clock(p.meta.duration_ms)}</b>
          </div>
        </div>
        <button onClick={() => go("Full Script")}>
          <I.FileText /> Full Script
        </button>
      </section>
      <div className="voiceLayout">
        <section className="panel minutePanel">
          <div className="row between wrap">
            <h3>Words by minute</h3>
            <button
              disabled={!!active}
              onClick={() => exportFile("Words_Per_Minute.csv")}
            >
              <I.Download />
              CSV
            </button>
          </div>
          <small>Choose a range to jump to its start.</small>
          <div className="minuteList">
            {rows.map((r, i) => (
              <button
                className="minuteRow"
                key={r.start}
                aria-pressed={i === currentIndex}
                onClick={() => seek(r.start)}
              >
                <span>
                  {clock(r.start)} – {clock(r.end)}
                </span>
                <span className="minuteTrack" aria-hidden="true">
                  <span style={{ width: (r.words / max) * 100 + "%" }} />
                </span>
                <b>
                  {r.words} {r.words === 1 ? "word" : "words"}
                </b>
                {r.estimated && <small className="warn">Estimated</small>}
              </button>
            ))}
          </div>
          <div className="minuteText">
            <div className="row between">
              <b>
                Minute {currentIndex + 1} · {minute.words}{" "}
                {minute.words === 1 ? "word" : "words"}
              </b>
              {minute.text && (
                <button className="link" onClick={() => copy(minute.text)}>
                  <I.Copy />
                  Copy minute
                </button>
              )}
            </div>
            <p dir="auto">
              {minute.text || "No speech transcribed in this minute."}
            </p>
          </div>
          {rows.some((r) => r.estimated) && (
            <small className="warn">
              Estimated counts split a segment across minutes when word timings
              are missing or the wording changed.
            </small>
          )}
          <small>
            Counts use transcript words. The average includes pauses. A shorter
            final minute shows its actual count.
          </small>
        </section>
        {player}
      </div>
    </div>
  );
}
