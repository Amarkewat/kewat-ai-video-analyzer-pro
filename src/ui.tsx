import React from "react";
import {
  ArrowRight,
  Activity,
  AudioLines,
  Clock3,
  ShieldCheck,
  ChevronRight,
  Cpu,
  Boxes,
  Download,
  Search,
  Sun,
  Moon,
  CircleCheck,
  HardDrive,
  Copy,
  Image,
  FolderOpen,
  Trash2,
  Pencil,
  Upload,
  FileVideo,
  LoaderCircle,
  Plus,
  ScanLine,
  Link2,
  Instagram,
  ArrowUpRight,
  PanelLeft,
  Play,
  TriangleAlert,
  Film,
  History,
  Languages,
  Mic,
  ScrollText,
  Scan,
  GalleryVerticalEnd,
  Orbit,
  Sparkles,
  Type,
  Camera,
  Scissors,
  Radio,
  Palette,
  Component,
  Layers3,
  LibraryBig,
  Bot,
  PackageOpen,
  Settings2,
  LayoutGrid,
  Video,
  ListVideo,
  MonitorPlay,
  FileArchive,
  ChevronDown,
  Pause,
  RotateCcw,
  X,
  FileText,
  SlidersHorizontal,
  Check,
  MessageSquare,
  Focus,
  Youtube,
  Clapperboard,
} from "lucide-react";
export const I = {
  ArrowRight,
  Activity,
  AudioLines,
  Clock3,
  ShieldCheck,
  ChevronRight,
  Cpu,
  Boxes,
  Download,
  Search,
  Sun,
  Moon,
  CircleCheck,
  HardDrive,
  Copy,
  Image,
  FolderOpen,
  Trash2,
  Pencil,
  Upload,
  FileVideo,
  LoaderCircle,
  Plus,
  ScanLine,
  Link2,
  Instagram,
  ArrowUpRight,
  PanelLeft,
  Play,
  TriangleAlert,
  Film,
  History,
  Languages,
  Mic,
  ScrollText,
  Scan,
  GalleryVerticalEnd,
  Orbit,
  Sparkles,
  Type,
  Camera,
  Scissors,
  Radio,
  Palette,
  Component,
  Layers3,
  LibraryBig,
  Bot,
  PackageOpen,
  Settings2,
  LayoutGrid,
  Video,
  ListVideo,
  MonitorPlay,
  FileArchive,
  ChevronDown,
  Pause,
  RotateCcw,
  X,
  FileText,
  SlidersHorizontal,
  Check,
  MessageSquare,
  Focus,
  Youtube,
  Clapperboard,
};
export const groups = [
  {
    name: "Workspace",
    pages: [
      "Dashboard",
      "New Analysis",
      "YouTube Import",
      "Instagram Import",
      "Project History",
    ],
    icons: [LayoutGrid, Plus, Link2, Instagram, History],
  },
  {
    name: "Analysis",
    pages: [
      "Visual Script",
      "Transcription",
      "Full Script",
      "Minute Timeline",
      "Scene Explorer",
      "Frame Inspector",
      "Motion Graphics",
      "Visual Effects",
      "Typography",
      "Cinematography",
      "Editing Techniques",
      "Audio Analysis",
      "Color Grading",
    ],
    icons: [
      ScrollText,
      Mic,
      FileText,
      Clock3,
      ListVideo,
      Scan,
      Orbit,
      Sparkles,
      Type,
      Camera,
      Scissors,
      AudioLines,
      Palette,
    ],
  },
  {
    name: "Production",
    pages: [
      "SEO Generator",
      "Scene to AI Prompt",
      "Voice Studio",
      "Asset Library",
      "Asset Prompts",
      "Recreation Blueprint",
      "AI Skills",
      "Style Library",
      "AI Assistant",
      "Export Center",
    ],
    icons: [
      Youtube,
      Clapperboard,
      Mic,
      Image,
      Component,
      Layers3,
      Boxes,
      LibraryBig,
      Bot,
      PackageOpen,
    ],
  },
  {
    name: "System",
    pages: ["Model Manager", "System Monitor", "Settings"],
    icons: [Cpu, Activity, Settings2],
  },
];
export type Data = Record<string, any>;
export const BASE = "/api/v1";

export function VideoDownload({ project }: { project?: Data }) {
  if (!project?.meta.video) return null;
  const filename = (project.meta.filename || "")
    .replace(/[<>:"/\\|?*\p{Cc}\u202a-\u202e\u2066-\u2069]/gu, "_")
    .replace(/^[. ]+/, "");
  const label = project.name
    ? "Download video for " + project.name
    : "Download video";
  return (
    <a
      className="btn videoDownload"
      href={BASE + "/projects/" + project.id + "/media"}
      download={filename}
      aria-label={label}
      title={label}
    >
      <I.Download />
      <span>Download video</span>
    </a>
  );
}

export function progressStatus(done: number, total: number) {
  if (!Number.isFinite(total) || total <= 0 || !Number.isFinite(done))
    return null;
  const value = Math.min(total, Math.max(0, done));
  // Don't round the last unfinished unit up to 100%.
  const percent =
    value === total ? 100 : Math.min(99, Math.round((100 * value) / total));
  return {
    value,
    total,
    text: `${percent}% complete · ${100 - percent}% remaining`,
  };
}

export function ProgressMeter({
  done,
  total,
  label,
}: {
  done: number;
  total: number;
  label: string;
}) {
  const status = progressStatus(done, total);
  return (
    <div className="progressMeter">
      <progress
        aria-label={label}
        aria-valuetext={status?.text}
        value={status?.value}
        max={status?.total}
      />
      {status && <span>{status.text}</span>}
    </div>
  );
}

export const time = (ms: number) =>
  new Date(Math.max(ms || 0, 0))
    .toISOString()
    .slice(ms >= 3600000 ? 11 : 14, 23);
export const size = (bytes: number) =>
  ((bytes || 0) / (bytes >= 1073741824 ? 1073741824 : 1048576)).toFixed(1) +
  (bytes >= 1073741824 ? " GB" : " MB");
export async function api(path: string, body?: any, method?: string) {
  const res = await fetch(BASE + path, {
    method: method || (body === undefined ? "GET" : "POST"),
    headers: {
      "X-Kewat": "local",
      ...(body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
    },
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg ||
            "Unable to reach the local service. Refresh to reconnect.",
    );
  }
  return res.json();
}
export function Select({
  value,
  options,
  change,
  label,
}: {
  value: string;
  options: string[];
  change: (v: string) => void;
  label?: string;
}) {
  return (
    <label>
      {label}
      <select
        aria-label={label || "Select option"}
        value={value}
        onChange={(e) => change(e.target.value)}
      >
        {options.map((x) => (
          <option key={x} value={x}>
            {x || "None"}
          </option>
        ))}
      </select>
    </label>
  );
}
export function download(name: string, body: any) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [typeof body === "string" ? body : JSON.stringify(body, null, 2)],
      { type: "text/plain;charset=utf-8" },
    ),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
export function Details({
  data,
  seek,
}: {
  data: any;
  seek?: (ms: number) => void;
}): React.ReactNode {
  if (data == null || data === "") return null;
  if (Array.isArray(data))
    return (
      <>
        {data.slice(0, 80).map((x, i) => (
          <div className="result" key={i}>
            <Details data={x} seek={seek} />
          </div>
        ))}
        {data.length > 80 && (
          <details>
            <summary>More results ({data.length - 80})</summary>
            <More data={data.slice(80)} seek={seek} />
          </details>
        )}
      </>
    );
  if (typeof data !== "object") return <span>{String(data)}</span>;
  return (
    <>
      {data.kind && <small className="tag">{data.kind}</small>}
      {Object.entries(data)
        .filter(
          ([k, x]) =>
            k !== "kind" &&
            x != null &&
            x !== "" &&
            (!Array.isArray(x) || x.length),
        )
        .map(([k, x]: any) => (
          <div key={k} className="prop">
            {k !== "text" && <strong>{k.replaceAll("_", " ")} </strong>}
            {seek &&
            ["time", "start", "end", "start_time_ms", "end_time_ms"].includes(
              k,
            ) &&
            typeof x === "number" ? (
              <button className="timestamp" onClick={() => seek(x)}>
                {time(x)}
              </button>
            ) : Array.isArray(x) && x.every((i) => typeof i !== "object") ? (
              x.join(" · ")
            ) : (
              <Details data={x} seek={seek} />
            )}
          </div>
        ))}
    </>
  );
}
function More(props: any) {
  const [show, set] = React.useState(false);
  return show ? (
    <Details {...props} data={props.data} />
  ) : (
    <button onClick={() => set(true)}>Show next group</button>
  );
}
export function Mark() {
  return (
    <svg viewBox="0 0 40 40" width="35" height="35" aria-hidden="true">
      <rect fill="#54e0bf" x="1" y="1" rx="11" width="38" height="38" />
      <path d="M11 10h5v20h-5zm7 9 8-9h6l-9 10 9 10h-6l-8-9z" fill="#0a2321" />
    </svg>
  );
}
export function Signal() {
  return (
    <svg
      className="signal"
      viewBox="0 0 580 300"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="ink">
          <stop stopColor="#2c6766" stopOpacity="0" />
          <stop offset=".42" stopColor="#6ffde0" />
          <stop offset=".73" stopColor="#52dfcf" />
          <stop offset="1" stopColor="#059ab0" stopOpacity=".4" />
        </linearGradient>
        <radialGradient id="haze">
          <stop stopColor="#29cebd" stopOpacity=".26" />
          <stop offset="1" stopColor="#157d99" stopOpacity="0" />
        </radialGradient>
        <pattern id="grid" width="31" height="31" patternUnits="userSpaceOnUse">
          <path
            d="M31 0H0V31"
            fill="none"
            stroke="#68cfca"
            strokeOpacity=".095"
          />
        </pattern>
        <linearGradient id="plate" x1="0" x2=".8" y1="0" y2="1">
          <stop stopColor="#286962" />
          <stop offset="1" stopColor="#10282e" />
        </linearGradient>
      </defs>
      <rect width="580" height="300" fill="url(#grid)" />
      <ellipse cx="336" cy="156" rx="310" ry="210" fill="url(#haze)" />
      {[90, 116, 144, 177].map((r) => (
        <circle
          key={r}
          cx="326"
          cy="150"
          r={r}
          fill="none"
          stroke="#70dbd6"
          strokeOpacity=".18"
          strokeDasharray={r === 144 ? "2 5" : "0"}
        />
      ))}
      {Array.from({ length: 47 }, (_, j) => {
        const k = j - 23;
        return (
          <path
            key={j}
            d={
              "M-20 " +
              (148 + k * 0.7) +
              " C110 " +
              (145 + k * 2.2) +
              " 137 " +
              (278 - k * 1.5) +
              " 232 " +
              (134 + k * 2.4) +
              " S345 " +
              (72 + k * 5) +
              " 407 " +
              (151 + k * 3.4) +
              " S499 " +
              (218 - k * 5) +
              " 609 " +
              (86 + k * 2.8)
            }
            stroke="url(#ink)"
            strokeWidth=".87"
            strokeOpacity={0.29 + 0.48 * Math.cos(k * 0.06)}
            fill="none"
          />
        );
      })}
      <path
        d="M203 87V70h18m210 0h18v17m0 126v17h-18m-210 0h-18v-17"
        stroke="#74f5d1"
        strokeWidth="2"
        fill="none"
      />
      <circle
        cx="326"
        cy="150"
        r="54"
        stroke="#8beede"
        strokeOpacity=".38"
        fill="#0b282b"
        fillOpacity=".75"
      />
      <circle cx="326" cy="150" r="44" fill="url(#plate)" stroke="#8dfce2" />
      <path
        d="M316 132q0-4 4-2l28 17q4 3 0 6l-28 17q-4 2-4-2z"
        fill="#85ffe0"
      />
      {[
        [146, 82],
        [476, 108],
        [385, 238],
        [240, 213],
        [492, 194],
      ].map(([x, y]) => (
        <circle
          key={x}
          cx={x}
          cy={y}
          r="3.3"
          fill="#a3ffe9"
          stroke="#49ebd3"
          strokeWidth="6"
          strokeOpacity=".15"
        />
      ))}
    </svg>
  );
}
