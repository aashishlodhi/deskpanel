# Repository setup and releases

## First-time GitHub setup (once)

The canonical project URL is `https://github.com/aashishlodhi/deskpanel`. Do not replace it with a username placeholder.

The public repository should use this description: **Turn a spare phone into a desk panel for your Mac.** Set topics to `macos`, `dashboard`, `phone`, `python`, `shortcuts`, `pomodoro`, `homelab`, and `zero-dependencies`. Enable Discussions and private vulnerability reporting in repository settings; Issues are already enabled. Upload `docs/social-preview.png` as the social preview. Protect `main` by requiring pull requests and the passing CI matrix checks, and disallow force pushes and branch deletion.

The CI workflow runs on pushes to `main` and pull requests, with Ubuntu, macOS and Windows jobs. Configure branch protection only after the workflow has run and GitHub shows its check names. The local project directory must be initialized and pushed by an authorized maintainer; no remote changes are performed by local checks.

Installers should be tested on clean operating-system installations. `setup.sh` and `setup.ps1` require a reviewed local checkout and copy only its package; neither downloads source code. Do not pipe remote scripts to a shell. The README documents cloning and running the local installer or installing the package directly.

## Cutting a release

1. Update `__version__` in `deskpanel/__init__.py` and add a matching section to `CHANGELOG.md`. Changes made after an existing tag require a new version before PyPI publication; do not republish v1.0.0.
2. Install development tools and run `make check`. Verify a local package install and build:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -e ".[dev]" build
   make check
   python -m build --sdist --wheel
   ```
3. Commit the changes. When ready and explicitly approved, create and push a version tag matching `__version__`, for example:
   ```bash
   git tag v1.0.0
   git push origin main
   git push origin v1.0.0
   ```
4. The `release` workflow runs checks, verifies the tag matches the package version, builds the sdist and wheel, and creates a GitHub Release with automatically generated notes.

## Optional: PyPI

The package is pip-installable and provides the `deskpanel` console command. For end users, recommend `pipx install deskpanel` after publication so it is isolated from system Python; do not recommend `pip install` into an OS-managed interpreter. To publish, create a PyPI project, add a Trusted Publisher for this repo, and add a `pypa/gh-action-pypi-publish` step to `release.yml`. The name `deskpanel` may be taken; check availability before announcing the install command.

## Regenerating screenshots

Run `python3 -m deskpanel --demo --port 8099` and capture with Playwright at 780x360 (see CONTRIBUTING). Update `docs/screenshots/` and `docs/demo.gif` when the UI changes.
