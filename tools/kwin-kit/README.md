# Tools for a self-verifying attended kit

An attended kit (a staged folder the owner runs on a real KWin, see the owner rule in the build log)
once ran for a whole retest on a stale configuration-app wheel: the wheel was built before the fix
had merged, and the toolkit came from PyPI. The retest tested nothing new. A kit therefore verifies
itself.

* `build-wheels.fish` builds the wheels from a clean `git archive` of `origin/main` of each
  repository the kit tests (never a working tree) and writes `wheel/BUILT_FROM.txt`: the commits and
  the sha256 of each wheel. Edit the repository paths and the list of wheels for your kit.
* `versions.py` runs in the kit's venv (`fish ctl.fish versions`): it checks that the wheels are the
  recorded files, that the venv was installed from them (`venv/BUILT_FROM.txt`, copied by
  `setup.fish`) and that the installed code has the symbols of the fixes the run is about. It exits 1
  with `STALE KIT: ...` otherwise. List your kit's own symbols in it.
* In the kit: `setup.fish` deletes the venv and installs with `uv pip install --no-cache --reinstall`
  (a wheel with the same version number is otherwise skipped), copies `BUILT_FROM.txt` into the venv
  and runs the check; `run.fish` runs the check first and refuses to start when it fails.
* A screenshot of a window of the app can be drawn offscreen (no compositor) with the app's own
  window API: build the app, call `window.advance(40)` a few dozen times, then `window.snapshot()`.
  Look at it before handing the kit over.

Use fish with `--no-config` when a script drives it from a tool that has no terminal (a user's
`config.fish` may print terminal queries and cut the script's output).
