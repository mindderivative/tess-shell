# Install from the local Forgejo

!!! warning "Local installation, not for public users"
    This page is for the owner's workstation and the homelab. It names a server on the local network that nobody else can reach. Everyone else: use [Install and start](install.md) (PyPI).

## What this page is

The local Forgejo (in a browser: `http://forgejo.home.arpa`) keeps two things PyPI does not have yet: the **tagged releases** with their files, and **dev builds** (`X.Y.Z.devN`) of the shell and of the packages it needs, published from `main` before a release. Forgejo asks for a login for everything, so you give your user name and a token to the shell you install from, [for that shell only](#log-in-for-one-terminal). Everything below uses `uv`; `pip` is not covered (it finds no version at the registry index with the same login: `from versions: none`).

Last checked on clean environments with uv 0.13: tesserae-shell 0.3.6.dev1 with tesserae-engine 0.6.18.dev9, tesserae-el 0.2.1.dev3, tesserae-dl 0.2.2.dev10, tesserae-utils 0.2.3.dev1, and tesserae-shell-config 0.1.3.dev2 (with tesserae-ui 0.6.6.dev6). Newer builds may be there when you read this: see [Check what you got](#check-what-you-got).

## One-time setup

1. **Make one token.** In Forgejo: your avatar, **Settings**, **Applications**, **Generate New Token**. Name it `read-only install` and tick **`read:package`** and **`read:repository`**, nothing else. You need both: see the [troubleshooting table](#troubleshooting).
2. **Keep it in your password manager.** A token is a password: never in a script, never on a command line (it would stay in your shell history), never in a page of this documentation.
3. **Never put `192.168.4.202` in `~/.netrc`.**

    !!! danger "A `~/.netrc` entry for this host breaks git pushes"
        `git` reads `~/.netrc` too, and uses the entry for every remote on that host that has no login of its own. With a read-only token there, `git push` answers `403`. If you added such a line, delete it.

4. The registry's address in the commands is `http://192.168.4.202:3000`, the same server as `forgejo.home.arpa`: the registry links its files with that address, so the commands use it everywhere. The server speaks plain `http` on the local network, which is why `uv` is told `--allow-insecure-host`.
5. **Where the environments go.** The shared environment for the shell and the libraries is a folder of its own; on the owner's workstation it is `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv` (an example path, the owner's layout: use any folder you like, but always one of its own). Do not use `~/.venv` in your home folder and do not install into the global Python or the `global-base` environment: a separate folder can be deleted without touching anything else. The configuration app does not go in it: it is a `uv tool` environment of its own (it is installed below, and `uv` puts its command in `~/.local/bin`, which must be on your `PATH`).

## Log in for one terminal

`uv` reads the login of the index named `tesserae` from two environment variables. Set them in the terminal you install or upgrade from, before the `uv` command. The token is typed or pasted at a prompt, so it is in no file and not in the history.

In fish:

```fish
read -g -x -P 'Forgejo user: ' UV_INDEX_TESSERAE_USERNAME
read -g -x -s -P 'Read token: ' UV_INDEX_TESSERAE_PASSWORD
```

In bash or zsh, type `read -r UV_INDEX_TESSERAE_USERNAME`, then `read -rs UV_INDEX_TESSERAE_PASSWORD`, then `export UV_INDEX_TESSERAE_USERNAME UV_INDEX_TESSERAE_PASSWORD`.

When you are done, clear both (closing the terminal does it too):

```fish
set -e UV_INDEX_TESSERAE_USERNAME
set -e UV_INDEX_TESSERAE_PASSWORD
```

(In bash or zsh: `unset UV_INDEX_TESSERAE_USERNAME UV_INDEX_TESSERAE_PASSWORD`.)

## Install a tagged release

Every release has a wheel and a source file at `http://forgejo.home.arpa/phil/tess-shell/releases`. Download the wheel and install the file; its dependencies come from PyPI. `curl` asks for a password: give it the token. Put your Forgejo user name in place of `YOUR_USER`:

```sh
uv venv --python 3.14+gil /home/phil/Projects/pyDev/pyEnvs/tesserae-venv
curl -fLO -u YOUR_USER http://192.168.4.202:3000/phil/tess-shell/releases/download/v0.3.5/tesserae_shell-0.3.5-py3-none-any.whl
uv pip install --python /home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python ./tesserae_shell-0.3.5-py3-none-any.whl
```

Use the name of the release you want in the URL (`v0.3.5` and `0.3.5` twice). `--python 3.14+gil` asks for the normal build of Python 3.14: see the troubleshooting table.

## Install the latest dev build

[Log in](#log-in-for-one-terminal) first. One command then installs the shell and the latest dev builds of the other packages it needs (`tesserae-engine`, `tesserae-el`, `tesserae-dl`, `tesserae-utils`) from the registry; the packages that are only on PyPI (`pillow`, `loguru` and so on) come from there:

```sh
uv venv --python 3.14+gil /home/phil/Projects/pyDev/pyEnvs/tesserae-venv
uv pip install --python /home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell
```

To pin one build, name it: `tesserae-shell==0.3.6.dev1`. A dev build sorts below its release, so `0.3.6.dev1` is older than `0.3.6`. The configuration app is a separate package, `tesserae-shell-config`, from the same registry. **Give it an environment of its own**, as a tool: its toolkit `tesserae-ui` pins release versions of `tesserae-el` and the engine, so installing it next to the shell would replace the shell's dev `tesserae-el` and `tesserae-engine` with those releases.

```sh
uv tool install --python 3.14+gil \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell-config
```

(It depends on `tesserae-shell` and on the UI toolkit `tesserae-ui`, and takes both from the registry too, so its tool environment holds its own copy of the shell. The command `tesserae-shell-config` is put in `~/.local/bin`.) Do not make the registry the only index with `--default-index`: it has no `pillow` or `loguru`.

## Check what you got

```sh
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell version
uv pip list --python /home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python | grep -i tesserae
uv tool list
```

The first prints the shell, the engine (`tess_re`), `tess_el`, `tess_dl` and Python. A library there shows its release number even for a dev build; the second command shows the exact version with its `.devN`. The newest version number that is published is on the registry's package page, in a browser: `http://forgejo.home.arpa/phil/-/packages` (sign in first). A published dev version can never be overwritten, so a build you installed under a number stays what it was; a new build has a new `N`.

## First run

### The shell

```sh
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell doctor
```

lists what the machine has and what each missing piece switches off (Bluetooth without `bluez`, and so on); a `missing` line without `required` is fine. Then write the Default Desktop into an empty configuration folder, check it, and start the shell:

```sh
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell init
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell check
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell run
```

`init` refuses a folder that already has files, so an existing configuration is never touched; `run` stays in the foreground and logs to the terminal. **Keep your Plasma panel**: the shell runs beside it, takes none of its names and touches none of its panels, and you remove the Plasma panel yourself, in Plasma, when you want to. Stop the shell with `Ctrl+C` in its terminal or `tesserae-shell quit` from another one. [The first run](install.md#the-first-run) says more.

### The configuration app

```sh
tesserae-shell-config
```

opens the configuration folder the shell uses (`--config-dir PATH` opens another, `--theme light|dark|system` picks the look). `tesserae-shell-config --help` lists the rest. Close its window to stop it.

### The libraries

The engine and the two languages are Python packages in the same environment:

```sh
/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python -c "import tess_re, tess_el, tess_dl, tess_shell; print(tess_shell.__version__)"
```

### Walkthrough: from nothing to a bar and back

1. Do the [one-time setup](#one-time-setup) and the [dev install](#install-the-latest-dev-build) above: the shell in the shared environment, the configuration app as a tool.
2. `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell doctor`: read the `missing` lines once.
3. `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell init`, then `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell check`: the first prints the files it wrote in `~/.config/tesserae-shell`, the second says `ok: ... files checked`.
4. `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell run` in a terminal: a bar appears at the bottom of the screen, above your Plasma panel if you have one.
5. In another terminal: `tesserae-shell-config`. It opens the same folder. Change a value, save, and the shell reloads on its own ([hot reload](hot-reload.md)). Close the app.
6. `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell quit`: the bar goes away and the Plasma panel was never touched.
7. To remove it all, see [Uninstall](#uninstall).

## Upgrade

[Log in](#log-in-for-one-terminal), then run the same install line with `--upgrade` added (it replaces the shell and the packages it needs with the newest build in the registry), for the shell's environment, and with `uv tool install --upgrade` (the same options as the install above) for the configuration app:

```sh
uv pip install --python /home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python --upgrade \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell
```

Then restart the shell (`tesserae-shell quit`, then `tesserae-shell run` again). For a release wheel, download the new file and install it the same way.

## Go back to PyPI

Reinstall the packages without the registry. The newest *release* on PyPI replaces the dev builds:

```sh
uv pip install --python /home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/python --reinstall \
    tesserae-engine tesserae-el tesserae-dl tesserae-utils tesserae-shell
```

`--reinstall` is what makes it choose the release although a dev build of a later version is installed. Without `--prerelease allow` the resolver never takes a `.devN`. The configuration app is only on the registry, not on PyPI: when you go back, remove it with `uv tool uninstall tesserae-shell-config`.

## Uninstall

1. `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell quit` (if it runs) and, if you ever ran `tesserae-shell install-session --enable`, `/home/phil/Projects/pyDev/pyEnvs/tesserae-venv/bin/tesserae-shell install-session --remove` first.
2. Remove the configuration app: `uv tool uninstall tesserae-shell-config`.
3. Print the folder you are about to delete and read it: `echo "/home/phil/Projects/pyDev/pyEnvs/tesserae-venv"`. It must be exactly the environment you made, an **absolute** path that ends in `/tesserae-venv`.
4. Delete it by that absolute path, in quotes: `rm -rf "/home/phil/Projects/pyDev/pyEnvs/tesserae-venv"`. Never use `rm -rf ~/*`, a relative path, or a variable that might be empty.

Your configuration stays in `~/.config/tesserae-shell` (and its state in `~/.local/state/tesserae-shell`): the uninstall does not touch it, so a later install finds your files. Delete those two folders yourself only when you want to start from nothing.

## Troubleshooting

| Symptom (the text you see) | Cause and fix |
|---|---|
| `has no wheels with a free-threading compatible ABI tag` (`You require free-threaded CPython 3.14 (cp314t)`) | A plain `uv venv --python 3.14` can pick the free-threaded build, for which the engine has no wheel. Make the environment with `uv venv --python 3.14+gil /home/phil/Projects/pyDev/pyEnvs/tesserae-venv`. |
| `An index URL (http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/) could not be queried due to a lack of valid authentication credentials (401 Unauthorized)` | `UV_INDEX_TESSERAE_USERNAME` and `UV_INDEX_TESSERAE_PASSWORD` are not set in this terminal or are wrong ([log in](#log-in-for-one-terminal)), or the token has no `read:package`. |
| `... depend on tesserae-el==0.2.0 ... `tesserae-el` was found on http://192.168.4.202:3000/... but not at the requested version ... A compatible version may be available on a subsequent index` | The package is on PyPI too, and without `--index-strategy unsafe-best-match` `uv` considers only the first index that has the name (here the registry, which has only dev builds of it) and never looks at PyPI. This happens with `tesserae-shell-config`, whose `tesserae-ui` pins a release of `tesserae-el`. Add the option, as in the commands above. |
| `uv` installs the PyPI releases without any error although the registry has newer builds | The downside of `--index-strategy unsafe-best-match`: it skips an index it cannot read, so a `401` is hidden. Run the install again with `--no-cache -v`, or without the option for the shell alone, which turns it into the `401` error above. Check the result with `uv pip list`. |
| `uv` installs the release `0.3.5`, not `0.3.6.dev1`, although the login works | `--prerelease allow` is missing: without it `uv` never takes a `.devN`. A pin (`tesserae-shell==0.3.6.dev1`) is taken without it, but the packages it needs are then still releases. |
| `Failed to fetch: http://192.168.4.202:3000/...` with `401 Unauthorized` on a file | The index was given by name (`forgejo.home.arpa`): the registry links its files on `192.168.4.202`, and `uv` sends the login only to the host of the index URL. Give the index by the IP form of the address everywhere, as on this page. |
| An error that the host is insecure or about certificates | The server is plain `http` on the local network. Add `--allow-insecure-host 192.168.4.202` (the commands here have it; with uv 0.13 an install also worked without it, so this is a precaution). |
| `from versions: none` from `pip install --index-url http://192.168.4.202:3000/...` | `pip` is not covered here: use `uv`. |
| `curl: (22) The requested URL returned error: 403` for a release file, or a downloaded file of 18 bytes named `scopedAccessCheck` | The token has only `read:package`. Release files need `read:repository` too: make a token with both. |
| `401` from the registry with a token that has only `read:repository` | The registry needs `read:package`. Make a token with both. |
| `git push` answers `403` after you set up this install | A `~/.netrc` entry for `192.168.4.202` makes `git` use the read-only token. Delete that line. |
| A new dev build is not found or not newer | A published version is never overwritten: look for a higher `N` on the [package page](#check-what-you-got) and pin it (`tesserae-shell==0.3.6.dev2`). |
| `tesserae-shell version` shows a release number for `tess_dl` although you installed a dev build | A library shows its release number only; `uv pip list ... \| grep -i tesserae` shows the `.devN`. |

## For maintainers: publishing a dev build

A dev build is published by the workflow `.forgejo/workflows/dev-publish.yml` (Forgejo **Actions**, **Dev publish**, **Run workflow**, or `fj actions dispatch dev-publish.yml main -r phil/tess-shell -I version=0.3.6.devN`). It takes a branch and a version `X.Y.Z.devN` on the current minor line, builds, checks the wheel and uploads it. It never tags or publishes to PyPI. Take a new `N` each time. The steps are in [Contributing](../contributing.md#publishing-a-dev-build); the packages the shell needs are published by their own projects the same way.
