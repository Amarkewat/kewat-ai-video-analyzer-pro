# Kewat AI Video Analyzer Pro

[हिंदी में शुरू करें](README.hi.md) · [Download Hindi guide (PDF)](https://github.com/Amarkewat/kewat-ai-video-analyzer-pro/releases/download/v1.1.0/Kewat-AI-Mac-User-Guide-Hindi.pdf) · [Installation](INSTALLATION.md) · [User guide](docs/USER_GUIDE.md) · [Troubleshooting](TROUBLESHOOTING.md) · [MIT license](LICENSE)

A local video analysis studio for Apple Silicon Macs. Open a recording, read the entire narration in one click, check how quickly each minute is spoken, and inspect the cuts, captions and sound behind a scene. Export the results as a readable Markdown report or a collection of files.

![Kewat dashboard with a controlled example, Full Script and Download video actions](docs/images/dashboard.png)

## Start on a Mac

The interface runs in your browser. Python and the media tools run on the same Mac. GitHub hosts the source and documentation. Use a writable local folder with space for the source video, extracted frames and model files.

1. Check the [Mac prerequisites](INSTALLATION.md#prerequisites). The tested setup uses Apple Silicon, Homebrew, Python 3.13 and Node.js 22.
2. Clone the repository and check your tools.

```bash
git clone https://github.com/Amarkewat/kewat-ai-video-analyzer-pro.git
cd kewat-ai-video-analyzer-pro
bash check_dependencies.sh
```

3. Install missing system tools from the [installation guide](INSTALLATION.md), then run setup. It installs the Python and JavaScript dependencies, builds the interface and downloads missing OCR dictionaries.
4. Install a multilingual speech model and start the app.

```bash
bash setup.sh
bash download_models.sh small
bash start.sh
```

The model installer asks for confirmation. **Small** is about 488 MB and recommended for Hindi. Use `bash download_models.sh base` for a smaller 148 MB model. Select an installed model in **Settings**. For optional local scene descriptions and writing tools, run `bash download_models.sh vision projector` and approve the two files, about 1.55 GB together.

Open the address printed by the launcher, usually [127.0.0.1:8765](http://127.0.0.1:8765/). If that port is busy, use the printed address. On later launches just run `bash start.sh` from this folder. Run `bash stop.sh` to stop the server.

## Get the script first

1. Choose **New Analysis** and import a recording you have permission to use.
2. Open **Full Script** next to its name. If speech recognition is ready and the app is idle, a new project starts transcription automatically. Saved projects open their existing text.
3. Choose **Copy script** or **Download TXT** for continuous paragraphs without timestamps. Open **Minute Timeline** for word counts, playback and CSV. Counts that cross a minute boundary without reliable word timings are marked estimated.

**Hindi and mixed speech** · Leave **Speech language** on `auto` for mixed recordings or choose `hi` for Hindi. **Hindi (Devanagari)** is enabled by default. If Hindi or Urdu speech appears in Urdu script, the app retries the affected passages from local audio. For an older transcript, choose **Full Script → हिंदी में लिखें**. The [Hindi workflow](docs/USER_GUIDE.md#hindi-in-devanagari) explains how to inspect the first recognition and keep the original script if preferred.

## Choose what to analyze

| Task | Where to go | What you get |
| --- | --- | --- |
| Import media | Dashboard, YouTube Import, Instagram Import | Local MP4, MOV, MKV, AVI, WebM, M4V, MP3, WAV or M4A files. Supported public video links require permission and a network transfer. |
| Review speech | Transcription | Search, edits, optional speaker grouping, time-aligned subtitles, SRT and VTT. |
| Inspect a cut | Visual Script, Scene Explorer, Frame Inspector | Scene boundaries, reference frames, OCR, colors, motion and supporting timestamps. |
| Review sound | Audio Analysis | Levels, pauses, candidate events, beat estimates and a CSV timeline. |
| Plan original work | Asset Library, Asset Prompts, Recreation Blueprint | Reference material, suggested assets and production notes organized by scene. |
| Monitor work | Progress bar, System Monitor | Current step, completed and remaining percentages for measurable work, and local resource use. |

**Quick** samples lightly. **Professional** adds motion, sound and production steps. **Deep** uses denser sampling. **Custom** lets you select modules. On an 8 GB Mac, start with Full Script or a small set of modules. Local vision can take considerably longer when memory is limited.

## Prepare a YouTube upload or a new scene

Open **SEO Generator** on Dashboard to start from a topic, or open it from **Full Script** to work with your saved video. Get three title ideas, a description, tags and hashtags. A quick draft uses the existing wording. **Local AI** can rewrite the metadata in English, Hindi or Marathi using an installed model. You can edit and save project drafts. Neither mode queries YouTube search traffic or publishes anything.

**Scene to AI Prompt** creates a still image prompt and a timed video prompt for each visual scene. Pick a scene, change the visual style or aspect ratio, then copy either prompt or download all of them. See the [step-by-step guide](docs/USER_GUIDE.md#publishing-and-scene-prompts).

## Record a voiceover

Open [Voice Studio](docs/USER_GUIDE.md#voice-studio) from the Dashboard or Full Script. An optional local OmniVoice installation can read edited text using an authorized voice sample. Review the audio and download MP3 or WAV. The voice library stays separate from project exports and backups.

## Export and manage storage

![Export Center with Markdown, ZIP and asset options](docs/images/export-center.png)

| Goal | Choose |
| --- | --- |
| Read or share one text document | **Download MD** for `Complete_Video_Analysis.md`. Use **Preview & copy** to select a single scene. |
| Save separate reports | **Download ZIP**. Enable **Include PDFs** only when needed, as rendering them adds time. |
| Keep a media copy | **Download video** for the imported file, or **Download all assets** for extracted materials. |
| Reopen the project later | **Save all** for a project backup. **Save all & delete** creates and verifies a backup before asking you to confirm deletion. |

Browser downloads follow your browser settings. Verified backups default to `~/Downloads/Kewat Backups`. For more space on the internal drive, set `KEWAT_BACKUPS` to a mounted external drive in [your local configuration](.env.example). Check the backup before deleting the project.

## Privacy and limitations

After setup, local analysis can run offline. Online imports and model transfers require separate actions. The local interface uses loopback, with no cloud inference or telemetry. Keep `data/`, `models/`, project ZIPs, transcripts and browser downloads private. Backups can contain the source media and the original speech recognition.

Review names, numbers, overlapping speech and translated wording against playback. AI descriptions, speaker groups and suggested editing techniques can be wrong. A finished video cannot reliably reveal every source layer, plugin, font or LUT. The app produces analysis and production guides. It does not render an edited video.

## How it works

- **Interface** — React, TypeScript, Vite and Tailwind CSS.
- **Local service** — FastAPI, SQLite and a queue that runs one isolated job at a time.
- **Media** — FFmpeg, FFprobe, OpenCV, PySceneDetect and Tesseract with English, Hindi and Marathi dictionaries.
- **Speech and AI** — whisper.cpp for speech, llama.cpp with optional Qwen3-VL 2B weights for visual and text work, and optional Ollama support. Generated report language can be English, Hindi or Marathi.

See [architecture](ARCHITECTURE.md), [feature status](STATUS.md), [offline measurements](OFFLINE_VERIFICATION.md), [local DMG build](packaging/macos/README.md) and the [Hindi PDF guide](output/pdf/Kewat-AI-Mac-User-Guide-Hindi.pdf). The seven-page guide includes the Mac startup steps, Hindi transcription, creator tools, backups and troubleshooting.

## Development

Run `bash run_tests.sh` on a configured Mac with Chrome and the Homebrew whisper.cpp sample. Use `KEWAT_BENCHMARK=1 bash run_tests.sh` to include controlled 5, 15 and 30 minute workloads. [GitHub Actions](.github/workflows/checks.yml) runs the frontend tests, production build and portable Python checks. Native macOS integration and model checks run locally.

Read [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) before opening an issue or pull request.

Created by **Amar Kewat**. The original project code is available under the [MIT License](LICENSE). Third-party runtimes, model weights, fonts and user media have their own terms. The source release excludes local model files and personal disk images.
