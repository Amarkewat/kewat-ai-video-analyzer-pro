# Architecture

## Process boundaries

A loopback Uvicorn process serves the bundled Vite application and versioned FastAPI routes. SQLite in WAL mode stores project identity, media hashes, job state and network preferences. Local project files contain originals and intermediate artifacts. The browser receives a per-launch HttpOnly cookie after session bootstrap. Host and origin checks reject untrusted sites. State mutations require a local request header.

The controller starts a single worker process group for each queued job. A macOS sandbox profile limits analysis, chat, model checks and export workers to loopback connections. Native children inherit that restriction. The server is the local control plane. Its transfer jobs have separate explicit online authorization. The profile does not change the system firewall or restrict other applications.

Model transfers use a fixed catalog and SHA-256 verification. The YouTube and Instagram importer uses the local yt-dlp module with plugins and user configuration disabled. The importer only accepts authorized public HTTPS addresses. An ephemeral connect proxy resolves and validates destination addresses before connecting. The macOS yt-dlp process is limited to that proxy. Direct media uses the same proxy. Instagram links are normalized before storage. Short share links may take up to three hops on approved Instagram hosts to a video permalink. The Instagram extractor is restricted to one public post. Playlists, carousels, restricted videos and non-video results are rejected. No browser credential access, external AI service, telemetry exporter or external CDN is configured.

## Data flow

1. Validate size, extension, supported media container and stream metadata. Hash bytes to identify duplicates. Store the reference under a generated project ID.
2. Extract 16 kHz PCM and use multilingual whisper.cpp with translated output kept separately. Preserve raw recognizer output and the current editable text. Auto mode uses pauses to choose smaller language-detection windows. Synchronized segments and source PTS share millisecond coordinates.
3. Decode sequential FFmpeg frames with presentation timestamps. Run PySceneDetect and small grayscale comparisons. Extract sampled JPEGs, then apply Tesseract line detection, palette clustering and optical-flow tracking. Use separate signal windows for energy, silence, spectral peaks and pulse estimates.
4. If installed, run a single local quantized vision model with bounded context and reduced frames. Validate returned JSON with Pydantic. Retry malformed content twice. Keep previous checkpoints when failures occur.
5. Assemble scene records and derived documents, joining evidence by time overlap. Suggested recipes reference original measurements. The app never applies a clip edit or executes generated code.
6. Save manifests atomically. Cache models, OCR readings, recognizer chunks, sampled frames and results independently. Scene edits invalidate dependent documents. An interrupted analysis can reuse completed stages. Online jobs require new confirmation after restart.

The project response includes applicable and pending modules. A completed checkpoint needs both a file and a successful manifest entry, except for the import metadata. Versioned motion, OCR, sound and script checkpoints allow older projects to gain new analysis on the next run. Opening a project does not run a migration. The fill_missing option retains successful analysis across settings changes and rechecks dependencies after each stage. The browser excludes modules whose local model files or executables are missing. Each export reads the saved evidence at generation time.

Whisper full JSON can contain UTF-8 sequences split across token strings. The reader rejoins bytes incrementally before caching. Complete, ordered word intervals can power shorter subtitle cues. If timing is incomplete or text was edited, subtitles use the segment clock. No word times are interpolated.

## Local interfaces

All application requests use `/api/v1`. Development access uses the same routes through the Vite proxy.

| Group | Purpose |
|---|---|
| session, state, events | Bootstrap, local model and resource information, server-sent job updates |
| projects | Multipart file and archive ingestion, project history and detail |
| projects/{id}/media, files, fallback | Range playback, approved local artifacts and sampled compatibility playback |
| projects/{id}/storage, backup | On-demand size breakdown and an isolated, verified ZIP backup job |
| projects/{id}/analysis, edit | Start a mode, rerun modules, change notes, transcript, boundaries and project records |
| projects/{id}/speakers | Queue optional two-group acoustic analysis. Manual labels are stored separately by segment interval. |
| projects/{id}/blueprint, assistant, export | Queue production guides, grounded conversations and downloads |
| projects/{id}/markdown | Read the combined Markdown report or pass a scene ID in the scene query parameter for a single excerpt |
| jobs/{id}/cancel, retry | Manage persistent processing jobs |
| network, transfer, models | Explicit transfer state, imports, managed model tests and removal |

Pydantic contracts in backend/core.py define the input options, recreation brief, version 1 scene and findings. Nested measurements carry their own frame or interval coordinates. A measured time is the presentation timestamp of an observation. A sampled change can occur anywhere between the supporting observations. Inferred layers and settings remain proposed reconstructions.

## Storage

The data root contains index.sqlite, results and projects. Each project directory contains original, metadata, audio, frames, scenes, transcription, visual-script, motion-graphics, visual-effects, typography, cinematography, audio-analysis, color-analysis, asset-prompts, recreation, ai-skills, style-profile and exports. Shared scene fields live in visual-script/scenes.json. Exports are regenerated from these data. No user source file is overwritten.


## Project cleanup

Storage actions use the project ID and a revision of the name and file inventory. A backup worker writes into a temporary file on the destination volume, checks the source hash, validates the ZIP entries and CRCs, and records a SHA-256 receipt. Confirming removal after backup rechecks both the saved archive and the project revision. Explicit direct deletion follows a separate confirmation path. Queued or active project jobs block removal. The app moves the project out of the library during the index transaction, then unlinks the files and associated job receipts. Shared model files and independent downloads stay outside that transaction.
