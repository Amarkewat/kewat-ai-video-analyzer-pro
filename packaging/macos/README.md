# Local macOS package

The installer is built for Apple Silicon on macOS 27. See [Read Me.txt](Read%20Me.txt) for the user instructions. The app opens the default browser and adds a green K to the menu bar. It never runs a script from the Desktop project, and it does not use the source installation's library.

## Build

Use the configured Python 3.13 environment, npm dependencies, Xcode Command Line Tools, and the Apple Silicon Homebrew tools used by this project. This build uses the local Python framework, FFmpeg, whisper.cpp, llama.cpp, GGML plugins, Tesseract, Deno and Pango. It requires the Hindi guide in output/pdf, the three OCR files and the installed tiny, base, vision and projector files in models. The builder checks these files against the local catalog. It does not download models.

From the project root run these commands in order.

```sh
bash packaging/macos/make_image.sh
bash packaging/macos/verify_image.sh
```

The builder creates a fresh copy of the app under .run/macos/image, rewrites Homebrew library locations in the copies, signs them locally and writes the DMG and its checksum into output/mac. Model downloads made later go to Application Support, leaving the installed bundle unchanged. A second installation of the source version can use port 8765 while the installed app selects another free local port.

Verification mounts the image read-only and launches the actual executable with browser opening disabled. It analyzes a local fixture, checks the resulting transcript and OCR, verifies a video download, generates Markdown and PDF, and tests local vision. It uses a disposable data directory under .run/macos. No online media import is performed.

This is a personal, ad hoc signed build. For external distribution, review all runtime and model license terms, provide any required sources and notices, and use a Developer ID signing and notarization workflow. The build scripts do not sign with an Apple account or submit software to Apple.
