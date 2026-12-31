import { useEffect, useRef, useState } from "react";
import { groups, I } from "./ui";

const hints: Record<string, string> = {
  "Full Script": "Plain text, copy and download TXT · स्क्रिप्ट",
  "Minute Timeline": "Words by minute, speech rate and CSV · शब्द",
  "Voice Studio": "Personal voice clone, text to speech, WAV, MP3 · अपनी आवाज़",
  "SEO Generator": "YouTube title ideas, description, tags, hashtags · टाइटल",
  "Scene to AI Prompt": "Image and video prompts for every scene · प्रॉम्प्ट",
  "Asset Library": "Download all assets, frames, text crops and audio · सामग्री",
  "Asset Prompts": "Production checklist, graphics and sound prompts",
  "Audio Analysis": "Waveform, sound effects, music and level changes · आवाज़",
  Transcription: "Subtitles, speaker labels, translations and corrections",
  "Visual Script": "Storyboard, scene evidence, layers and micro-timeline",
  "Model Manager": "Whisper, Qwen, llama.cpp and Ollama",
  "AI Assistant": "Ask questions about a scene or timestamp",
  "Recreation Blueprint": "New topic, voiceover draft and editor instructions",
  "Project History":
    "Download video, restore backup, storage, save all and delete",
  "Instagram Import": "Public reels and single video posts",
  "YouTube Import": "Shorts, YouTube and direct media links",
  Typography: "On-screen text, font, captions and highlights",
  "Export Center": "Markdown MD report, copy a scene, PDF and ZIP packages",
  "System Monitor": "Memory, CPU, progress and job history",
  "Motion Graphics": "Animation, easing and keyframes",
  "Visual Effects": "VFX, blur, shake and brightness changes",
};
const tools = groups.flatMap((group) =>
  group.pages.map((page, i) => ({
    page,
    hint: hints[page] || group.name,
    Icon: group.icons[i],
  })),
);
export function ToolFinder({ go }: { go: (page: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [term, setTerm] = useState("");
  const matches = tools.filter(({ page, hint }) =>
    term
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .every((t) => (page + " " + hint).toLowerCase().includes(t)),
  );
  const open = () => {
    if (!document.querySelector("dialog[open], .storageDialog")) {
      dialog.current?.showModal();
      dialog.current?.querySelector("input")?.focus();
    }
  };
  useEffect(() => {
    const listen = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        open();
      }
    };
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);
  function choose(page: string) {
    dialog.current?.close();
    go(page);
  }
  return (
    <>
      <button className="finderButton" aria-label="Find tools" onClick={open}>
        <I.Search />
        <span>Find tools</span>
        <kbd>⌘ K</kbd>
      </button>
      <dialog
        className="toolFinder"
        aria-label="Find a tool"
        ref={dialog}
        onClose={() => setTerm("")}
        onClick={(e) => {
          if (e.target === e.currentTarget) dialog.current?.close();
        }}
      >
        <div>
          <div className="row">
            <I.Search />
            <input
              className="flex-1"
              type="search"
              aria-label="Search tools"
              placeholder="Search tools, exports or features"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && matches[0]) choose(matches[0].page);
                if (e.key === "ArrowDown")
                  dialog.current
                    ?.querySelector<HTMLButtonElement>(".toolMatches button")
                    ?.focus();
              }}
            />
            <button
              className="bare"
              aria-label="Close tool search"
              onClick={() => dialog.current?.close()}
            >
              <I.X />
            </button>
          </div>
          <div className="toolMatches">
            {matches.length === 0 && (
              <p>No matching tools. Try “script”, “assets” or “audio”.</p>
            )}
            {matches.map(({ page, hint, Icon }) => (
              <button key={page} className="bare" onClick={() => choose(page)}>
                <Icon />
                <span className="flex-1">
                  <b>{page}</b>
                  <small>{hint}</small>
                </span>
                <I.ArrowRight />
              </button>
            ))}
          </div>
        </div>
      </dialog>
    </>
  );
}
