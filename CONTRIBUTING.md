# Contributing

The macOS and Linux runtime uses only the Python standard library. Windows additionally needs the `tzdata` package because Python does not ship an IANA time-zone database there; keep other runtime dependencies out.

Install the local package and the development-only linter in an isolated environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows, create the environment with `py -3 -m venv .venv`, activate it with `.venv\Scripts\Activate.ps1`, and install with `python -m pip install -e ".[dev]"`.

```bash
make check                                    # lint, tests and syntax checks (macOS/Linux)
python -m unittest discover -s tests -v        # tests on any platform
python -m ruff check deskpanel tests           # lint on any platform
python -m deskpanel --demo                     # try the UI with fake data
```

Pull requests: keep them small, add a test for behaviour changes, and describe what you could and could not test on a real Mac. Open a PR against `main`; the CI workflow runs on Ubuntu, macOS and Windows.

## Screenshots

Capture the UI from `--demo` with Playwright at 780x360 (landscape phone). Keep `docs/screenshots/` and `docs/demo.gif` current when the UI changes.

## Responsive check

The UI must work in landscape (e.g. 844x390, 667x375, 568x320) and portrait (390x844, 360x640). In portrait the page must never be taller than the screen: `#main` needs `min-height: 0`.

## Testing on other operating systems

CI runs the tests on Ubuntu, macOS and Windows, but the OS-specific behaviour needs real hardware. If you can, run `python3 -m deskpanel --demo`, then a real run, and press each key; report results with `--doctor` output.

For bugs and feature requests use [Issues](https://github.com/aashishlodhi/deskpanel/issues); use [Discussions](https://github.com/aashishlodhi/deskpanel/discussions) for questions and ideas. Security issues should be sent privately as described in [SECURITY.md](SECURITY.md).
