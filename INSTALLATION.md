# Install on Apple Silicon

Use a local, writable folder outside cloud-synced storage for confidential work. The application stores references in its own project directory. Allocate enough room for the original, extracted audio, frames and any exported ZIP copies.

## Prerequisites

Run `bash check_dependencies.sh`. The tested system uses macOS on arm64, Homebrew Python 3.13, Node 22, npm, FFmpeg with FFprobe, whisper.cpp, Tesseract, Pango, HarfBuzz, Deno and llama.cpp. Ollama is optional. A system Chrome installation is used by Playwright tests. A modern browser is sufficient for the dashboard.

Review any missing system tools before installing. The application never installs Homebrew packages automatically. An example for a clean Mac with Homebrew is below. Remove any packages already installed.

```bash
brew install python@3.13 node@22 ffmpeg whisper-cpp tesseract pango harfbuzz deno llama.cpp
```

The Node 22 keg may need its bin directory on PATH. Use the Homebrew instructions displayed after installation. Python 3.12 is an alternative dependency resolution path and has not been validated on this Mac.

## First launch

- Run `bash setup.sh` in the folder containing this document. It creates a project environment, installs the Python lock for 3.13 and npm lock, builds the frontend, and downloads any missing English, Hindi and Marathi Tesseract files with SHA-256 verification. The project uses its own copy of yt-dlp and EJS.
- Run `bash download_models.sh` for multilingual Whisper Base and the Qwen pair. Each missing model requires an affirmative response. Alternative keys are tiny, small and medium. Run `bash download_models.sh small` for Small alone. Use Medium only with adequate available RAM.
- Run `bash start.sh` and use the printed address. To avoid opening a tab set `KEWAT_OPEN=0`. The frontend is served by the backend and requires no Node process at runtime.
- Run `bash stop.sh` before relocating an installation or replacing source. For a portable copy transfer the source archive, run setup again and restore a Complete_Project.zip from Project History. Virtual environments are machine-specific.

## Model inventory

The default model directory is `models/`. The speech engine recognizes compatible GGML files from the local whisper.cpp and HyperFrames caches. External copies cannot be deleted in Model Manager. A .pt or MLX file cannot be substituted for a whisper.cpp GGML file.

| Capability | Files |
|---|---|
| Speech | ggml-base.bin, ggml-small.bin or another listed multilingual file |
| Local vision and text | Qwen3VL-2B-Instruct-Q4_K_M.gguf plus mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf |
| OCR | tessdata/eng.traineddata, hin.traineddata and mar.traineddata |

The Qwen pair requires about 1.55 GB of downloads. Base adds 148 MB. Sizes are storage requirements. Real RAM use depends on context, Metal and concurrent applications. In **Model Manager → Set up Qwen3-VL**, review the list of missing files before approving the one-time transfer. The app downloads them sequentially, verifies each checksum and returns to offline mode. Use **Test local vision** to check recognition and structured output. Reopen an existing project and select **Finish available steps** to add missing analysis. The optional Ollama adapter launches a separate cloud-disabled loopback process and requires a locally installed model name. Model selection does not automatically pull weights.

The download manager keeps interrupted model transfers for a later approved resume attempt. It verifies the response range and the SHA-256 of the finished file. A server that ignores ranges sends the whole file again. Checksum failures discard the corrupt partial file.

The maximum context setting supports 3,072, 4,096 and 6,144 tokens. Below 2,100 MiB available, llama.cpp uses a 3,072-token CPU profile with smaller image inputs. At less than 850 MiB available it skips inference and reports a memory warning. Close other applications before retrying. Text-only jobs can use the Qwen weights without loading the projector.

## Runtime options

Copy .env.example to .env if needed. Each line is a literal NAME=value with no shell commands or quotation marks. KEWAT_DATA selects a local directory. KEWAT_PORT selects the preferred port, with a loopback fallback when busy. KEWAT_MAX_GB defaults to a 6 GiB input and uncompressed archive limit. A 1 GiB free-space reserve is checked during import. Changing the directory does not migrate existing data.

For development, start the backend with `.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765`. In a second terminal run `npm run dev`. Access Vite through 127.0.0.1. Build the bundled interface with `npm run build`.


## Backup location

The default is ~/Downloads/Kewat Backups. To save directly to external storage, mount the drive and set KEWAT_BACKUPS in .env to an absolute folder on that drive, then restart the app. Choose a directory outside the project library. macOS may ask for permission to write to Downloads. The app leaves the project in place if writing or verification fails.

The complete backup and its uncompressed contents must both fit the configured KEWAT_MAX_GB import limit. The archive is written directly to the destination, avoiding a separate project-sized staging ZIP in the library. Encrypted or cloud-backed folders have their own storage and privacy behavior.
