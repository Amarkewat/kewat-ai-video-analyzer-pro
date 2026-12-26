import { useMemo, useState } from "react";
import { Data, I, Select, time } from "./ui";

export function SoundMap({ p, now, seek, active, exportFile }: Data) {
  const [filter, setFilter] = useState("All events");
  const [limit, more] = useState(10);
  const { sound } = p;
  const duration = p.meta.duration_ms;
  const envelope = useMemo(() => {
    const peaks: number[] = sound.levels_dbfs || [];
    const step = Math.max(1, Math.ceil(peaks.length / 440));
    const interval = sound.peak_interval_ms || 500;
    const bars = [];
    for (let i = 0; i < peaks.length; i += step) {
      const level = Math.max(...peaks.slice(i, i + step));
      const height = Math.max(1, Math.min(45, (level + 57) * 0.8));
      const x =
        (((sound.offset_ms || 0) + (i + 0.5 * step) * interval) * 1000) /
        duration;
      bars.push(
        <line
          key={i}
          x1={x}
          x2={x}
          y1={50 - height}
          y2={50 + height}
          strokeWidth={Math.min(5, (step * interval * 800) / duration)}
        />,
      );
    }
    return bars;
  }, [sound, duration]);
  const events: Data[] = sound.events || [];
  const types = Array.from(
    new Set(events.map((e) => e.candidate || e.event)),
  ) as string[];
  const matches = events.filter(
    (e) => filter === "All events" || (e.candidate || e.event) === filter,
  );
  if (!envelope.length) return null;
  return (
    <section className="panel stack soundMap">
      <div className="row between wrap">
        <div>
          <h3>Audio timeline</h3>
          <small>
            Mixed track · peak levels in half-second intervals ·{" "}
            {sound.beat_candidates_ms?.length || 0} pulse candidates
          </small>
        </div>
        {p.exports.includes("Audio_Events.csv") && (
          <button
            onClick={() => exportFile("Audio_Events.csv")}
            disabled={!!active}
          >
            <I.Download />
            Audio events CSV
          </button>
        )}
      </div>
      <div>
        <div className="levelChart">
          <svg
            viewBox="0 0 1000 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <g stroke="currentColor">{envelope}</g>
            <line
              x1={(1000 * now) / duration}
              x2={(1000 * now) / duration}
              y1="0"
              y2="100"
              stroke="var(--fg)"
              strokeWidth="3"
            />
          </svg>
          <input
            type="range"
            min={0}
            max={duration - 1}
            value={now}
            onChange={(e) => seek(+e.target.value)}
            aria-label="Seek audio timeline"
            aria-valuetext={time(now)}
          />
        </div>
        <div className="row between">
          <small>{time(now)}</small>
          <small>{time(duration)}</small>
        </div>
      </div>
      <div className="row between wrap">
        <Select
          label="Sound category"
          options={["All events", ...types]}
          value={filter}
          change={(v) => {
            setFilter(v);
            more(10);
          }}
        />
        <small>{matches.length} events · Sound types are estimates</small>
      </div>
      <div>
        {matches.slice(0, limit).map((e, i) => (
          <button
            key={i}
            className="row full bare soundCue"
            onClick={() => seek(e.start)}
          >
            <span>{time(e.start)}</span>
            <b>{e.candidate || e.event}</b>
            <small>
              {e.duration_ms} ms{" "}
              {e.dbfs != null ? " · " + e.dbfs + " dBFS" : ""}
            </small>
          </button>
        ))}
      </div>
      {matches.length > limit && (
        <button onClick={() => more(limit + 20)}>Show more events</button>
      )}
    </section>
  );
}
