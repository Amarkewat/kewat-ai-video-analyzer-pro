# Kewat AI Video Analyzer Pro user guide

[Overview](../README.md) · [Installation](../INSTALLATION.md) · [Troubleshooting](../TROUBLESHOOTING.md) · [हिंदी](../README.hi.md) · [हिंदी गाइड (PDF)](../output/pdf/Kewat-AI-Mac-User-Guide-Hindi.pdf)

## Find a tool

Select **Find tools** in the header or press **⌘ K**. Search for a feature such as “download all assets”, “speaker”, “waveform” or “स्क्रिप्ट”. Open a project to use analysis tools with that recording.

## Analyze a reference

1. Choose a local file on Dashboard. Select one or several MP4, MOV, MKV, AVI, WebM, M4V, MP3, WAV or M4A files. Each unique file gets a project. Project History also accepts complete project ZIPs.
2. Select a speech model and mode. **Quick** samples lightly. **Professional** adds measured motion, audio, asset lists and a blueprint. **Deep** increases sampling and also writes skill folders. **Custom** selects modules independently. Start with adaptive sampling.
3. Open **Review steps** in Visual Script to see which project files are complete, available or waiting for setup. **Finish available steps** includes all supported modules for this file, even after a Quick analysis. It reuses completed measurements, fills gaps with the selected settings and updates dependent reports. Choose **Resume analysis** to run only the selected mode. Use individual modules in settings to intentionally regenerate existing results.
4. Use the Visual Script player, scene list and read-only timeline. Click time markers, inspect frames, correct detected boundaries, edit a note, and review source evidence. Use Transcription to search, correct and regenerate segments. Copy the original or cleaned text, or generate an English translation with multilingual Whisper.
5. Enter a new topic and script in Recreation Blueprint. Import a new voiceover as a separate project and transcribe it first for measured timing. Without one, timing is estimated. The local model can draft a short original script when explicitly selected. A topic alone otherwise produces a short outline.
6. Choose a software guide, review suggested layers, copy prompts and mark collected assets. Export Center builds real documents and archives on demand. A complete project contains private originals, chat and derived data. Review all files before sharing.

## Read progress

The top bar shows the percentage complete and remaining for the current stage whenever its total is known. Local vision counts saved scenes, including reusable results. Retrying a single scene counts just that scene. The percentage changes to the next stage as work advances. Stages without a measured total show their name and a spinner. The separate **Review steps** bar counts completed analysis steps for the project. Neither percentage predicts elapsed time.

## Publishing and scene prompts

### YouTube SEO Generator

1. Open **SEO Generator** on the Dashboard or under **Production**. With a video open, it uses the edited transcript, falling back to scene notes, visual descriptions or OCR. If the project has no text, enter a video topic and any important keywords. Without a project you can still make a temporary topic draft.
2. Enter comma-separated **Focus keywords** if you need specific names or terms. **Quick draft** uses local templates and keeps excerpts in their original language. Choose **Local AI** for a rewrite in the selected language. This uses the configured llama.cpp or Ollama model and may take longer. No external search, upload or live ranking data is involved.
3. Select **Generate SEO**. Review all three title options, the description, comma-separated tags and hashtags. Each section has its own copy control. Edit any field and choose **Save changes** to update the project. **Regenerate SEO** replaces the last draft after generation succeeds.
4. Use **Copy all** or **TXT** to take the current text, including unsaved edits. The saved project version is also available in **Export Center** as `YouTube_SEO.md`. For a temporary draft, copy or download the text before leaving the page.

### Scene to AI Prompt

1. Choose a video and open **Scene to AI Prompt**. If the project has no scenes, **Analyze scenes** detects cuts and extracts frames, color, OCR and motion. **Analyze with local vision** adds descriptions when an installed visual model is available.
2. Pick a scene by thumbnail, search by scene ID or wording, or open the tool from the current playhead in **Visual Script**. Review the source badge. A frame reference prompt needs the scene image or a more specific description. Use **Analyze this scene** when available to add detail with local vision.
3. The image prompt describes the composition. The video prompt adds duration, action and camera direction. Adjust **Visual style**, **Aspect ratio** or **Creative direction** and select **Apply to all**. These settings are saved in the project. The prompts are instructions for an image or video generator. They do not create or upload media.
4. Copy one prompt, both prompts or the full set. **Download all MD** exports `Scene_AI_Prompts.md`. The Markdown analysis and complete analysis ZIP include the prompts and any saved SEO draft. A single scene excerpt excludes project-wide SEO.

## Export a report or a single scene

Open **Export Center** and choose **Download MD** for one readable `Complete_Video_Analysis.md` file. It starts with the untimed voice script when available. After visual analysis it adds style, each numbered scene with its time range, example prompts by category and any saved recreation blueprint. The script uses the saved transcription and corrections. Export does not run recognition or translate speech.

Use **Preview & copy** to read or copy the Markdown. Choose a scene from **Full report** to copy or download just that scene and any matching blueprint clips. Preview and scene downloads use saved local data. During another job, **Download MD** also uses the saved data directly so you can read it without waiting for the queue.

Choose **Download ZIP** for the Markdown report, detailed scene and asset files, and editing skills. **Include PDFs** starts off and is remembered in this browser. The illustrated Visual Script PDF summarizes each scene, with selected text and motion findings. Use `Visual_Script.json` for all measurements and `Asset_Prompts.md` for the entire prompt list. Other packages and standalone PDF downloads remain available. Use **Save all** for a restorable project backup.

## Voice script and words by minute

Click **Full Script** beside a video on the Dashboard or in Project History. The same button appears in Visual Script, Transcription and the Analysis sidebar. The entire script opens as plain paragraphs in the spoken language, including saved corrections. **Copy script** and **Download TXT** give you the same text without timestamps. Use **Transcription** to check or edit individual passages.

If the project has no transcript yet, opening Full Script starts local speech recognition once when the selected Whisper model is installed and the worker is free. The text appears automatically when recognition finishes. If the recording has no speech or a job stops, check the settings and use **Transcribe speech** to retry.

Open **Minute Timeline** separately to see word counts and play each minute. Select a range to seek, read or copy that minute. CSV includes start, end, seconds, word count, allocation and text for each range. Both files are available in Export Center and the complete analysis ZIP.

Counts use whitespace-separated tokens containing letters or digits. A timed word belongs to the minute in which it starts. If a segment crosses a minute boundary and lacks matching word times, its words are spread evenly over its duration and affected rows are marked **Estimated**. Empty minutes have zero recognized words. The last partial minute shows its count without extrapolation. The overall rate includes pauses. Accuracy depends on speech recognition and timestamp quality.

### Hindi in Devanagari

Leave **Speech language** on **auto** and **Hindi (Devanagari)** on for mixed recordings. For predominantly Hindi audio, select **hi**. If Whisper writes Hindi or Urdu speech in Urdu script, the app retries affected passages in Hindi from local audio. The retry can use an already installed multilingual **small** model in place of **base** or **tiny**. Installing small is recommended for Hindi. No model is downloaded during transcription.

For older recordings that still show Urdu text, choose **Full Script → हिंदी में लिखें**. This runs speech recognition again. Save a backup first if you have manual corrections. You will be asked before replacing edited text. For corrected groups, the first segment holds the previous wording under **Transcription → Original recognition**. The raw recognition cache stays inside the project.

The goal is readable Devanagari for spoken Hindi and Hindustani. This does not translate arbitrary languages into Hindi. **AI report language** controls generated notes separately. If the retry is inconclusive, check the speech model or turn off **Hindi (Devanagari)** and transcribe again to keep the original script. Review names, numbers, overlapping speakers and fast speech against the recording.

## Voice Studio

Open **Voice Studio** from the Dashboard or the Production menu. From **Full Script**, choose **Voice Studio** to start with the current transcript. Review names and numbers before recording. The original transcript stays unchanged when you edit the narration.

1. Select an existing voice, or choose **Add voice**. Record in a quiet room or choose an audio file up to 32 MB. Use your own voice or a voice you have permission to use.
2. Choose 3 to 20 seconds of one speaker. Play the selection, type the words exactly as spoken, name the profile and confirm permission. Choose **Save voice**. The browser trims the recording before saving it. Only the selected sample and its reference text are needed for new scripts.
3. Write the narration in the language you want to hear. Select Hindi, English or Marathi. Start with a single sentence. Listen for pronunciation and speaker similarity. Try a different reference if the accent or delivery sounds wrong. Language selection guides speech and does not translate the script.
4. Set **Speed**, **Pitch** in semitones and **Line pause** in milliseconds. Each new line adds a pause. **Generate voiceover** queues the text for local synthesis. Long scripts are processed in sections. Use **System Monitor** to cancel or inspect progress.
5. Select a saved recording under **Voiceovers**. Play it, choose **Download MP3** or **Download WAV**, or choose **Reuse script** to revise the text and settings. A draft stays in memory until the tab reloads. A finished recording retains its own copy of the script.

### Local voice setup

The optional engine runs in a separate Python process. This installation checks for an existing VoiceStudio Pro or VoiceStudio Python environment on macOS and a local `k2-fsa/OmniVoice` snapshot with its `audio_tokenizer` subfolder. The normal website setup does not install this optional stack. No voice models are downloaded automatically.

For a different compatible installation, set `KEWAT_VOICE_PYTHON` to the absolute path of its Python executable and `KEWAT_OMNIVOICE_MODEL` to the local model directory in your terminal before launching the server. The environment needs OmniVoice with voice clone prompt support, PyTorch and SoundFile. The app uses FFmpeg to encode the final files. Restart the server after changing the environment.

The private library is under `voice-studio` in the local data directory. It is separate from project backups and report exports. **Delete voice** removes the saved reference and reference text. **Delete audio** removes one generated take, its script and both encoded files. Neither action deletes the original recording or independent downloads. Keep private recordings out of public repositories.

## Speaker review and mixed speech

In **Settings**, supply up to 240 characters of names and terms in **Speech vocabulary** for the next transcription. For example, enter “MPSC, महाराष्ट्र, भूगोल”. Hints can introduce incorrect words. Compare against playback. **Clean** filters repeated words and common fillers, with a separate **Clean TXT** download. The original recognition remains available.

**Transcription → Speaker labels** offers an optional comparison of two voice groups using pitch and timbre. Use it for recordings with at least six clear passages. The tool can decline to assign uncertain groups. Use the microphone beside a segment to enter, correct or clear its speaker label. Manual entries take priority. **Speaker CSV** contains the time, speaker, label method, stereo channel if available and text. Overlapping voices, changes in delivery and background music can confuse the grouping.

## Download the video

Choose **Download video** in Recent projects, Project History, Visual Script, Export Center or beside a completed video import. On narrow screens, look for the download icon in Recent projects. Your browser saves the video from the local project in its imported format and quality. This works before analysis finishes and leaves the project intact. The save location follows your browser's download settings.

## Download all assets

Open **Asset Library** to browse scene previews, sampled frames and text regions. Filter by scene, time, color or visible text. Click an image to inspect it or select **Save frame**. Use **Extract missing assets** if the measurement steps are incomplete.

**Download all assets** builds a separate ZIP from available results. It can include sampled JPEGs, detected text regions as PNGs, the 16 kHz mono mix, captions, plain script, speaker labels, minute counts, audio events, scene colors, prompts, a checklist and an index of source times and coordinates. No analysis is fabricated for unavailable tracks. These samples contain source material. Review your permissions before use. Text crops retain their background. Editable layers, isolated voices, separate music tracks and font files cannot be recovered this way. For a restorable backup including the original video use **Save all**.

## Review picture and sound

- **Audio Analysis** has a seekable peak chart, sound category filter and **Audio events CSV**. Speech overlap is marked. Low-frequency dips during speech, isolated sweeps and pulse timing are candidates for listening review.
- **Visual Effects** highlights rapid blur changes, direction reversals and punch zoom candidates. **Typography** includes sampled word colors, approximate stroke width, a weight suggestion and moving highlight candidates when repeated frames support them.
- **AI Assistant** links new replies to the selected scene. Check model statements against OCR and the original frames. In **Recreation Blueprint**, drafts have copy, save and edit controls. Review generated wording and facts before recording.

## Instagram videos

Choose **Instagram** on the Dashboard or **Instagram Import** in the sidebar. Paste the HTTPS link to a public Reel or single video post you have permission to use. The app accepts Reel, post and TV permalinks and can resolve Instagram share links when they redirect to one of these pages.

Select the permission checkbox and choose **Import locally**. **Check metadata** is optional and needs separate confirmation. A successful import opens the local project. Choose **Analyze reference** to process it offline. The importer prefers a compatible MP4, preserves portrait dimensions and can import silent Reels.

For a saved file, choose **Choose saved video**. This path works offline. Use it when Instagram requires login, a post contains multiple items or the public link is unavailable. The importer does not access browser cookies.

## Reviewing evidence

- **AI Assistant → Saved evidence** works without model weights. Search by spoken phrase, visible text, scene ID or a time such as `01:13.250`. Open the result to seek the player. Generated answers require a configured local model.
- **Transcription → Subtitle-ready** uses the same cue boundaries as SRT and VTT. Long passages split only when word timing covers the full text. Review long lines and edited segments manually. Original recognition remains available in edited rows.
- **Typography** shows possible word, phrase and progressive reveal captions with timing and placement. **Motion Graphics** compares linear and easing curves over sustained motion. **Audio Analysis** shows the level range, possible ramps, speech rate and gaps. Check suggestions against the reference before applying them.
- **Asset Prompts** filters collected and pending items by category. Export the checklist as CSV or download the prompt package as a ZIP. Audio prompts are optional suggestions based on pulse estimates and accents near visible changes. The prompts do not include replacement media or grant any rights.

## Save material and reclaim space

Open **Save all & delete** in the analysis workspace or Export Center, or choose **Storage** in Project History. Review the size of the imported media, frames, audio, analysis and saved exports.

- **Save all** writes and checks one restorable ZIP outside the library, keeping the project in place.
- **Save all & delete** saves the same archive and asks for a final confirmation. **Keep project** leaves both copies in place. The app refuses the verified deletion if the archive has changed or disappeared, or the project changed after the snapshot.
- **Delete only** permanently removes the local project after confirmation without creating a backup. Use it when you have already saved what you need. The application leaves source files outside its library, independent backups, previous downloads and installed models untouched.

The default destination is **~/Downloads/Kewat Backups**. A ZIP on the same drive takes up space. For more savings, set KEWAT_BACKUPS in .env to a folder on another mounted drive before launching. The backup contains the existing project files and previously generated exports. It does not purchase, generate or fetch replacement assets. Use **Project History → Import project → Restore project** to restore the ZIP as a separate project.

## Privacy and accuracy

Online transfers require an explicit action. Only import authorized public material. No login, browser cookie export, cloud inference, external analytics or runtime CDN is used. Reusable skills and production briefs are instructions for external use. The application does not connect to Codex or Claude.

Timing precision depends on frame, audio and speech sampling. Candidate motion, lighting, font matches, sound types, easing and layered reconstructions require editorial judgment. Treat automated speech as a draft. Exact source layers, plugins, LUTs, viewer analytics and song names cannot be recovered reliably from flattened media.

## Development

Run `bash run_tests.sh` on a configured Mac with Chrome, whisper.cpp, the bundled English sample WAV from Homebrew and multilingual Base or Small. Set `KEWAT_BENCHMARK=1` to include controlled 5, 15 and 30 minute tests. Run `npm run dev` alongside the local backend on port 8765 for hot reload. Never expose the development server to a LAN.
