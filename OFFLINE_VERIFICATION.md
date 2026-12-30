# Offline verification report

These are historical checks. The sample reports and export screenshot use controlled fixtures. Recordings, project data and full machine logs are excluded.


## Creator tools in 1.1.0

The production build, 87 backend tests, 7 frontend tests and 9 browser workflows passed on the development Mac. The backend reported one Starlette test-client deprecation warning. The creator workflows covered topic-only SEO, project edits, import from the prompt screen, per-scene prompts and downloaded text. The backup round trip preserved the SEO draft and the prompt settings. Tests use a temporary library selected before the backend loads.

These checks use controlled examples. They do not measure YouTube ranking performance, accuracy on a particular channel or the output quality of an external image or video generator.

## Export update · 24 December 2026

The production build, 71 backend tests, 6 frontend tests and 2 Chrome browser tests passed. The backend reported one Starlette test-client deprecation warning. The controlled project produced 38 individual file types and 9 archive types. Browser downloads of the default ZIP and the ZIP with PDFs passed integrity checks with 308 and 312 entries respectively. The standalone Markdown matched the report in both archives byte for byte. The browser also copied the full text and downloaded a single scene excerpt. See [Export Center](docs/images/export-center.png).

## Original verification

**16–17 December 2026 · Apple M2 · 8 GiB unified memory · macOS 27.0 · Python 3.13.14 · Node 22.23.5**

These checks ran on the target Mac. No tests ran in Google AI Studio. The test media and projects were isolated from the main project library.

## Results

| Check | Actual result |
|---|---|
| Python environment | pip check found no broken requirements |
| Setup | Existing environment rebuilt with PIP_NO_INDEX=1 and npm_config_offline=true. First-time system installation on another Mac remains untested. |
| Production build | TypeScript and Vite passed |
| Service lifecycle | Started, stopped and restarted on 127.0.0.1. The session endpoint responded after the launcher exited. |
| Backend | 68 passed, 0 skipped. One Starlette test-client dependency deprecation warning. |
| Frontend | 6 Vitest tests passed |
| Browser | 2 Chrome end-to-end tests passed. Upload, analysis, finishing missing steps, seeking, asset filtering, evidence search at a cut, subtitle preview, ZIP download, backup, deletion and restore completed. |
| Media | 11-second title-card fixture with the Homebrew whisper.cpp sample. Cut detected at 5.5 seconds. OCR recognized FIRST STEP and NEXT STEP. Small returned the English speech with word timestamps. |
| Exports | 37 individual outputs and 9 ZIPs created and read back in integration tests. Downloaded analysis archive contained 311 entries with no CRC failures. Complete project archive restored and retained scene results. |
| Skills | All 21 generated skill folders passed quick_validate.py. No live Claude Code or Codex activation test was performed. |
| Indic PDF | Embedded font verified with pypdf. Hindi and Marathi text and conjuncts were visually inspected in a rasterized PDF. Copying from a PDF can reorder some combining characters. |
| Inference | Real whisper.cpp Small passed. Qwen3-VL 2B passed the local image and JSON test in the test suite and through the running service. A malformed-output unit test verified the retry limit. |

## Local vision, assistant and narration checks · 17 December

The installed Qwen3-VL Q4_K_M and Q8 projector matched their pinned SHA-256 hashes. The controlled model test recognized a red image. A separate run of `tests/verify_local_ai.py` under the loopback-only sandbox used a two-scene video of 11 seconds with no voice. The model identified the words “FIRST STEP” and “NEXT STEP” and described the background colors. It answered “NEXT STEP” for a question about 00:06. Measured OCR geometry remains more reliable than the model's sometimes inconsistent descriptions of text alignment.

A first Hindi draft failed structured output. Shorter generation requests and a repeat check produced a Hindi draft in the follow-up run. Its wording is awkward and needs editing. This verifies that a draft can be generated, without establishing that its content or target duration is suitable. The follow-up took 24.5 seconds and the largest observed llama-server RSS was 2,067 MiB, sampled every 250 ms. This excludes other processes and does not bound memory on other inputs. See [controlled output](verification/local-ai.txt).

## Asset and audio checks · 17 December

The browser found Asset Library by searching for “all assets”, filtered the gallery to text samples, downloaded the 25-entry asset archive and exported audio events. The backend compared an archived JPEG and the mixed WAV against project files byte for byte and checked the cropped PNG dimensions. The browser added an independent speaker label, confirmed it in the CSV and verified that it did not alter Full Script. Controlled signal tests covered synthetic voice groups, manual corrections, rejection of an ambiguous group, low-band dips and rising sweeps. This is not a speaker-accuracy benchmark. Color-accent changes, blur recovery, punch zoom and shake were checked on controlled measurements. Resuming a partial model file was tested with controlled HTTP responses. No live resumable transfer was required.

## Voice script checks · 17 December

Controlled tests placed Hindi, Marathi and English words around an exact minute boundary. They covered silence, a seven-second final window, standalone punctuation, estimated splits after corrections, CSV formula escaping, and exports with only a transcript available. The browser opened Full Script in one click from Transcription, Dashboard and Project History. The script contained no timestamps and the page had no player or minute rows. Copy script and Download TXT matched the entire displayed text. The separate Minute Timeline supported seeking and CSV download. A fresh import without a transcript started exactly one local transcription when Full Script was clicked and reused the saved text on the second visit. The standalone text and CSV matched their entries in the complete archive byte for byte, with 22 recognized words in each output.

## Instagram import checks · 17 December

The browser test used the Dashboard Instagram button at 1149 × 979, checked invalid links, permission reset, switching import screens and the saved-video picker, then ran the local analysis and backup workflow. Opening the import page and editing the URL triggered no transfer. The backend tests covered public URL validation, removal of query strings, redirect limits, cancellation and consent. A substitute for the network extractor supplied a real 360 × 640 test video to verify portrait dimensions, registration and duplicate recognition. A separate offline yt-dlp format selection check used controlled metadata for 1080 × 1920 MP4 with and without audio. No live Instagram post was fetched. Real availability depends on Instagram accepting the public request.

## Measurement details

The browser test server and backend tests ran under a macOS process sandbox denying outbound connections except loopback. Playwright intercepted page requests and failed the test on any non-loopback page URL. There were no such requests. The OS network adapter remained enabled. This verifies the exercised app and process paths, not a machine-wide traffic audit.

A controlled Hindi and English voice fixture alternated two installed system voices for five minutes. The first test with long chunks detected Hindi only and omitted English. Pause-aligned language detection returned both en and hi, 69 segments, and a final speech timestamp of 297.49 seconds in 89.23 seconds of processing. The English example was retained. Several Hindi words were misspelled. This measures behavior on synthetic speech, not a word error rate for real users. No Marathi speech benchmark has been run.

The following separate media tests used 640 × 360, 10 fps, two static title cards, a tone and fixed five-second sampling. They exercised metadata, scene changes, frames, OCR, color, motion, numerical sound, visual script, assets and blueprint. They excluded speech and vision models.

| Source length | Processing seconds | Saved frames | Measured cut |
|---|---:|---:|---:|
| 5 minutes | 6.59 | 62 | 150 seconds |
| 15 minutes | 16.13 | 182 | 450 seconds |
| 30 minutes | 31.38 | 362 | 900 seconds |

Peak RSS of the benchmark Python process across this run was 174,522,368 bytes. This excludes child processes, the browser, model memory and macOS. A separate 11-second CPU-only Whisper Small native check took 13.67 seconds with a peak process footprint of 837,322,144 bytes.

## Follow-up measurements

The updated Whisper reader processed the five-minute bilingual speech fixture in 120.72 seconds. It returned 69 segments, English and Hindi labels, and the same final speech time of 297.49 seconds. The Hindi spelling errors remained. A separate test constructed a Marathi word whose UTF-8 bytes straddled three token strings, checked the complete word and timing, and verified that the saved JSON could be reopened. This tests encoding only. No saved user video was used.

The updated pipeline repeated all three duration checks on the same machine. The 5, 15 and 30 minute clips took 69.67, 108.50 and 65.78 seconds respectively, excluding fixture creation. All cuts and frame counts matched the earlier results. Other workloads were active, CPU idle reached zero and the benchmark priority was reduced during the run. Times across the three lengths are unsuitable for estimating speed on a real tutorial. See [the repeat run](verification/benchmark-review.txt).

The current browser test starts in Professional mode and uses **Finish available steps** to generate skills. The test filters collected fonts, opens the second scene at 00:05.500 from saved evidence, checks subtitle timing labels, and confirms the collected status after restore. The full analysis download passed ZIP verification and had one collected row in Asset_Checklist.csv. The worker’s offline block and missing-file selection were tested with a substitute downloader. That test used no live weight transfer.

## Reproduce

1. Install dependencies and a multilingual GGML model. Keep the Homebrew whisper.cpp sample WAV available. Run bash run_tests.sh. For the duration tests run KEWAT_BENCHMARK=1 bash run_tests.sh.
2. For the optional speech stress check run .venv/bin/python tests/mixed_speech.py with installed macOS Lekha and Samantha voices and multilingual Small.
3. For a manual air-gap check, close the application, disable external network access, run bash start.sh and import a local video. Verify timestamp navigation, OCR, script evidence, a production blueprint, a skill ZIP and a Complete_Project.zip round trip.
4. With the approved Qwen pair installed, run the Model Manager test. From the project directory, run `PYTHONPATH=. .venv/bin/python tests/verify_local_ai.py` to repeat the isolated model exercise. Review sample citations against the source. Record wall time, peak process and system memory and any thermal or memory pressure.
5. Test a real authorized mixed-language tutorial and compare the transcript manually. Public YouTube, Instagram and direct URL transfers, optional Ollama and external tool compatibility still need live verification.

The target Mac has local vision installed. On another machine without the weights or sufficient memory, measured analysis continues with the vision stage marked incomplete.


## Save and delete verification

The updated browser flow cancelled a deletion, saved and verified a project ZIP, confirmed deletion, restored the saved file, verified both scenes, saved a second independent copy, and then tested direct deletion. A separate test library and backup destination were used. Backend checks covered a changed project, tampered and missing backups, a failed integrity check, an active job, and restoration of exported files, checklist, chat and project name. No live project was deleted.
