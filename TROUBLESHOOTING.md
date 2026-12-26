# Troubleshooting

| Symptom | Recovery |
|---|---|
| Dashboard cannot connect | Run bash stop.sh and bash start.sh, then use the new printed address. Inspect .run/server.log for native dependency errors. |
| Setup cannot find Python or npm | Use a native Apple Silicon terminal with Homebrew tools on PATH. Run bash check_dependencies.sh. |
| Missing speech model | Select an installed multilingual GGML model. Run bash download_models.sh base or small if needed. An MLX or PyTorch checkpoint cannot be read by whisper.cpp. |
| Mixed speech is wrong | Try automatic language detection first. For a difficult segment choose hi, mr or en in settings and regenerate only that segment. Listen and correct the text before exporting. |
| Missing Hindi or Marathi text | Verify eng, hin and mar with bash check_dependencies.sh. Re-run setup to restore missing dictionaries. Inspect a sharper reference or sample more frequently. |
| Vision unavailable | Use Model Manager → Set up Qwen3-VL to review both missing files. Run the local image test after installation. Saved evidence search and measured outputs work without this pair. |
| UTF-8 error from a previous Whisper job | Refresh the app, reopen the project and choose Finish available steps. This retries missing chunks with the updated token reader. Check uncertain words against the recording. |
| YouTube access denied | Use a permitted public URL, or upload an authorized local copy. Private, restricted, encrypted and unavailable sources are unsupported. A platform change may require an explicitly installed yt-dlp update. |
| Instagram link unavailable | Open a public Reel or single video post and copy its full URL. If Instagram requires login, blocks a transfer or shows a carousel, use **Choose saved video** with an authorized copy. For a second action after checking metadata, confirm permission again. |
| Import rejected | Check that the link is public HTTPS and points at one video. Confirm sufficient disk space. Direct media links must return a supported media type or a binary stream with a recognized filename. A web page or login screen cannot be imported as a direct video. |
| Unsupported browser codec | The UI uses sampled preview frames when native video playback fails. Run audio extraction for the separate PCM playback clock. Use a browser with native codec support where possible. |
| Analysis interrupted | Reopen the project and use Resume analysis. A partial status lists failed modules. Regenerate only the affected stages. Cancel from System Monitor. |
| Disk space low | Dense frame extraction and project ZIPs can be large. Prefer adaptive sampling or a 5-second interval. Copy important projects before deleting them. |
| Unreadable PDF | Run setup to restore local fonts. Verify Pango and HarfBuzz are available, then retry. Some PDF text extractors reorder combining characters. Inspect the rendered document. |
| No subtitles to export | Verify speech was present and the recognizer completed. No subtitle file is generated from an empty transcript. |
| Model server fails to start | Update its local executable with explicit approval. The default runtime requires a compatible llama-server with multimodal GGUF support. Use an installed Ollama model only with the optional runtime. |

The app shows a system-wide CPU and RAM snapshot and the resident memory of native model processes where visible. Those readings do not measure GPU utilization. Runtime estimates are not supplied for analysis. A quota cannot guarantee completion when other applications consume disk or memory.

