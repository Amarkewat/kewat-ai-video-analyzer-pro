# Contributing

Contributions are welcome. Open an issue to discuss a bug or idea, or submit a pull request.

## Pull requests

Fork the repository and create a branch for your change. Follow the README and INSTALLATION.md for setup.

Run relevant tests where possible (see run_tests.sh). Describe your change, what you tested, and any limitations in the pull request.

Please do not include recordings, secrets, model weights, or other private data in contributions.

This project is licensed under the MIT License. See LICENSE.

## Local checks

- `npm test` exercises the frontend utilities. `npm run build` checks TypeScript and builds the app.
- `.venv/bin/python -m pytest -q tests/test_review.py tests/test_creator.py` covers portable analysis logic, mixed scripts, timing, reports, SEO drafts and scene prompts.
- `bash run_tests.sh` adds native macOS tests and a Chrome workflow using a separate library and loopback server on port 8874. Keep the port free and install the sample and tools listed in the [user guide](docs/USER_GUIDE.md#development).
- For changes to recognition or exports, compare the visible text with the clipboard and saved file. Use synthetic names and disposable projects. Describe any checks you could not run.

## Source layout

The interface lives in `src/`. The local API is in `backend/app.py`. Jobs run via `backend/worker.py`, with transcript processing in `backend/media.py`, paragraph and minute calculations in `backend/voice.py`, and export writers in `backend/exports.py`. Use [the architecture notes](ARCHITECTURE.md) to trace other modules.
