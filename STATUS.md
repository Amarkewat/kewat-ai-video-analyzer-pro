# Feature status

This build has a working local analysis path. Full production qualification is pending representative real-world testing. “Verified” means the named path was exercised, with details in [Offline verification](OFFLINE_VERIFICATION.md). “Partial” means some requested behavior remains approximate, narrower than the full specification or unavailable. “Implemented” indicates a code path with incomplete acceptance coverage.

## Creator tools in 1.1

The **SEO Generator** creates editable YouTube metadata from a topic or a project. Local AI can rewrite it in Hindi, Marathi or English. Suggestions use the supplied content without live search metrics. **Scene to AI Prompt** produces separate still and timed video instructions. The app saves prompt settings and includes the results in Markdown and ZIP exports. Both workflows have browser coverage with controlled examples. See the [user guide](docs/USER_GUIDE.md#publishing-and-scene-prompts).

## Analysis and storage

| Specification section | Status | Coverage and limitations |
|---|---|---|
| 1–3 | Verified core | Portable browser application, native tools, local storage and real results. No editing or rendering engine. |
| 4 | Verified core | Local video and audio, project archives, drag/drop and multi-file intake. Codec coverage depends on FFmpeg and the browser. Multiple references are separate projects. |
| 5 | Implemented, unverified online | Authorized public YouTube, Instagram Reel, single Instagram video post and direct HTTPS intake. Instagram share redirects are limited to supported Instagram links. YouTube offers quality selection. Instagram chooses a compatible format automatically. The imported file provides a local cover. |
| 6 | Verified | FFprobe stream properties, size, duration and thumbnail. |
| 7–8 | Partial | Multilingual Whisper, code-switch sampling, split-byte recovery for Devanagari, editable text, original recognition, full voice script, minute-by-minute counts and seeking, timed subtitle preview and SRT/VTT output. Word timings need complete token coverage. Optional vocabulary, manual speaker labels, two-voice estimates and stereo channel analysis. General multi-speaker diarization remains unavailable. Voiceover drafts use Recreation Blueprint. |
| 9–10 | Verified core | Cuts, sampled image differences, adaptive and fixed sampling, PTS and boundary corrections. Transition subtypes remain candidates. |
| 11–14 | Partial | Validated scene records, linked measurements, time events, inferred layers, multiple views and external instructions. Semantics require the vision model. Original layer properties cannot be recovered. |
| 15–17 | Partial | Optical flow, transform candidates, OCR box matching, brightness changes and holds. Sustained motion has cumulative keyframes and a fit to four common easing curves. Blur recovery, shake and punch zoom candidates use multiple measurements. Ambiguous curves stay uncertain. No exhaustive VFX or animation classifier. |
| 18–19 | Partial | Multilingual OCR, boxes, colors, height and alignment. Rules for word-by-word, phrase and progressive lower-third changes are reflected in Typography and the blueprint. Word colors, stroke estimates and moving highlight detection are available. Masking and exact font recognition need review. |
| 20–22 | Partial | Displacement, framing interpretation through vision, cuts, speech bridges, pacing, opening speech and CTA cues. No actual audience analytics or definitive camera identification. |
| 23–25 | Partial | Mixed-track RMS, level range, edge fades, transient duration and relative level, pulse estimates, speech coverage, pacing and gaps. A mixed-track peak chart and CSV expose pulse, speech overlap, riser and ducking candidates. Individual voice energy and music mood need human review. [Voice Studio](docs/USER_GUIDE.md#voice-studio) uses a separately supplied reference. Short Hindi synthesis and both audio formats were tested locally. Other languages and long narration still need quality review. |
| 26–27 | Verified core | Swatches, distribution, luminance range, saturation, contrast and grading suggestions. No exact LUT identification. |
| 28–30 | Partial | Nine checklist categories, visual prompts, optional music and sound cues, category and status filters, individual JSON, CSV and ZIP. Asset Library exports sampled frames, OCR crops, mixed audio and an index in a ZIP. Categories depend on detected content. No replacement media is fetched or generated. |
| 31–33 | Partial | Topic, script, voiceover timing, brand and production controls. Template-based directions, optional local narration generation. Hindi narration ran locally. Wording and pacing require review. |
| 34 | Implemented | All 14 editor guides, data-only implementation examples for code targets and downloadable briefs. No external execution. |
| 35–36 | Verified packaging | 20 specialist skills plus a master, YAML, references, templates, examples and ZIP layouts. Host activation and editorial effectiveness unverified. |
| 37–40 | Verified core | The installed Qwen3-VL 2B and projector passed a local image check and controlled scene analysis. Timestamped chat and a Hindi draft ran locally. Resume transfers have controlled HTTP tests. Optional Ollama remains untested. |
| 41–44 | Verified core | Mode selection, dependencies, granular retries and cache reuse. Review steps reports missing files and model requirements. Finish available steps can reuse a previous mode's completed results. |
| 45–48 | Verified core | 31 destinations and searchable navigation, responsive layout, local fonts, themes, resizable analysis panels, read-only timeline and playback. Some views share the same underlying presentation. |
| 49–51 | Verified core | SQLite, files, history, reopening, archives, stage checkpoints, verified backup, project storage review, confirmed deletion and style comparison. Combined profiles guide a new blueprint. |
| 52–53 | Verified | 38 individual files and 9 archives from a controlled project. Export Center provides a single Markdown report, scene preview and copy, and a ZIP with optional PDFs. Full Script displays and exports text without timestamps. Minute Timeline gives one-minute counts with text in CSV. |
| 54–56 | Partial | M2 tests, serial model execution, low-memory fallback, resource and disk checks, worker restart. Sampled process memory on a short inference run. Longer thermal tests remain pending. |
| 57–58 | Verified core | Finding categories, source references, schema validation and malformed response retry limits. Low-level measurements remain nested JSON objects. |
| 59–60 | Verified core | Loopback binding, worker network restrictions, browser request interception, path/URL validation and explicit transfers. No independent security audit. |
| 61 | Verified core | Failure isolation, cancellation, interrupted-job recovery and actionable messages. Some native errors retain diagnostic text. |
| 62–64 | Verified core | Files, CLI dependency checks and setup, start, stop and local model management. Environment discovery uses scripts and settings. No standalone native installer. |
| 65–66 | Partial | Automated unit, integration, browser and offline tests. Real tutorial quality and live remote sources remain pending. |
| 67–72 | Partial | Functional core and analytical fallback tested. Remaining release gates are model quality, multilingual and representative real-video coverage, and broader technique validation. |

