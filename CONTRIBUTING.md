# Contributing to LaunchCut

Thanks for contributing to `launchcut`.

## Local setup & testing
1. Fork the repository and branch from `main`.
2. Ensure Python 3.10+, Pillow, NumPy, SciPy, and FFmpeg are available in your environment.
3. Run the test suite before submitting a PR:
   ```bash
   python3 -m unittest discover -s tests
   ```
4. Keep demo outputs and temporary renders out of git commits.

## Pull requests
- Describe the visual, audio, or storyboard change clearly.
- If adding a new preset or SFX generator, include deterministic unit tests.
