# Install from the local Forgejo

!!! warning "Local installation, not for public users"
    This page is for the owner's workstation and the homelab. It names a server on the local network that nobody else can reach. Everyone else: use [Install and start](install.md) (PyPI).

The local Forgejo (in a browser: `http://forgejo.home.arpa`) keeps two things PyPI does not have yet: the **tagged releases** with their files, and **dev builds** (`X.Y.Z.devN`) of the shell and of the packages it needs, published from `main` before a release. Forgejo asks for a login for everything, so the commands below read your login from `~/.netrc`.

Last checked on a clean environment: tesserae-shell 0.3.6.dev1 with `tesserae-engine 0.6.18.dev9`, `tesserae-el 0.2.1.dev3`, `tesserae-dl 0.2.2.dev10` and `tesserae-utils 0.2.3.dev1`, all from the registry below. Newer builds may be there when you read this.

## One time: a read-only token and `~/.netrc`

1. In Forgejo: your avatar, **Settings**, **Applications**, **Generate New Token**. Name it `read-only install`; give it **`read:package`** and **`read:repository`** and nothing else.
2. Put the login in `~/.netrc` (then `chmod 600 ~/.netrc`). Use the address of the registry, with your user name and the token in place of the two placeholders:

```
machine 192.168.4.202 login <your Forgejo user> password <the token>
```

A token is a password: keep it in that file only, never in a script, a shell history or a page of this documentation. `curl` (with `--netrc`) and `uv` both read the file. The registry's own address in the commands is `http://192.168.4.202:3000`, the same server as `forgejo.home.arpa`: the registry links its files with that address, so the commands use it everywhere and one `.netrc` line is enough. The server is plain `http` on the local network, which is why `uv` is told `--allow-insecure-host`.

## Tagged releases (a wheel from a Forgejo release)

Every release has a wheel and a source file at `http://forgejo.home.arpa/phil/tess-shell/releases`. Download the wheel and install the file; its dependencies come from PyPI:

```sh
uv venv --python 3.14+gil ~/tesserae-venv
curl -fLO --netrc http://192.168.4.202:3000/phil/tess-shell/releases/download/v0.3.5/tesserae_shell-0.3.5-py3-none-any.whl
uv pip install --python ~/tesserae-venv/bin/python ./tesserae_shell-0.3.5-py3-none-any.whl
```

Use the name of the release you want in the URL (`v0.3.5` and `0.3.5` twice).

## The latest dev build, with everything it needs

One command installs the shell and the latest dev builds of its other packages (`tesserae-engine`, `tesserae-el`, `tesserae-dl`, `tesserae-utils`) from the registry; the packages that are only on PyPI (`pillow`, `loguru` and so on) come from there:

```sh
uv venv --python 3.14+gil ~/tesserae-venv
uv pip install --python ~/tesserae-venv/bin/python \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell
```

* `--python 3.14+gil` asks for the normal build of Python 3.14. A plain `--python 3.14` can pick the *free-threaded* build, for which the engine has no wheel (`has no wheels with a free-threading compatible ABI tag`).
* `--prerelease allow` lets the resolver take `.devN` versions; `--index-strategy unsafe-best-match` lets it take the best version from either PyPI or the registry (the default stops at the first index that has the name). Both are needed to get the dev builds.
* To pin one build, name it: `tesserae-shell==0.3.6.dev1`. A dev build sorts below its release, so `0.3.6.dev1` is older than `0.3.6`.
* Do not use the registry as the only index with `--default-index`: it has no `pillow` or `loguru`.

## The configuration app

The window for editing the configuration is the package `tesserae-shell-config` (it depends on `tesserae-shell` and the UI toolkit `tesserae-ui`). Add it to the same environment with the same options and start it:

```sh
uv pip install --python ~/tesserae-venv/bin/python \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell-config
~/tesserae-venv/bin/tesserae-shell-config
```

`tesserae-shell-config --help` lists its options (`--config-dir`, `--theme`).

## Check what is installed

```sh
~/tesserae-venv/bin/tesserae-shell version
```

prints the version of the shell and of the engine and libraries it runs on (`tess_re` is the engine, `tess_el` and `tess_dl` the languages). The package versions, with the `.devN` that the program itself does not show for a library, are in:

```sh
uv pip list --python ~/tesserae-venv/bin/python | grep -i tesserae
```

`tesserae-shell doctor` says what is missing on the machine.

## Upgrade

Run the same install line with `--upgrade` added (it replaces the shell and the packages it needs with the newest build in the registry or on PyPI):

```sh
uv pip install --python ~/tesserae-venv/bin/python --upgrade \
    --allow-insecure-host 192.168.4.202 \
    --index tesserae=http://192.168.4.202:3000/api/packages/tesserae/pypi/simple/ \
    --index-strategy unsafe-best-match --prerelease allow \
    tesserae-shell
```

Then restart the shell (`tesserae-shell quit`, then start it again). For a release wheel, download the new file and install it the same way.

## Go back to PyPI

Reinstall the packages without the registry. The newest *release* on PyPI replaces the dev builds:

```sh
uv pip install --python ~/tesserae-venv/bin/python --reinstall \
    tesserae-engine tesserae-el tesserae-dl tesserae-utils tesserae-shell
```

(`--reinstall` is what makes it choose the release even though a dev build of a later version is installed.) Without `--prerelease allow` the resolver never takes a `.devN`.

## Publishing a dev build (for the project)

How a new dev build gets into the registry is in [Contributing](../contributing.md#publishing-a-dev-build).
