"""``tesserae-shell profile``: named sets of the config's four file kinds (Config Profiles).

A profile is a folder ``<config>/profiles/<name>/`` with ``settings.tdl`` and the folders
``Shells``, ``Stylesheets`` and ``Themes``. ``apply`` checks the result on a temporary copy first
and keeps one backup; ``import`` is the untrusted path: the archive is read in memory, every
member is inspected before anything is written, and nothing that can run code is accepted.
Nothing here runs a file of a profile."""

from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import tess_dl
from tess_dl import Block, List, Property, String, Word

from tess_shell.config.paths import config_dir
from tess_shell.exit_codes import ExitCode
from tess_shell.options import Options

SETTINGS = "settings.tdl"
FOLDERS = {"shells": "Shells", "stylesheets": "Stylesheets", "themes": "Themes"}
GROUPS = ("settings", *FOLDERS)
PROFILES = "profiles"
PREVIOUS = ".previous"
NAME = re.compile(r"[A-Za-z0-9_-]{1,40}")
MAX_BYTES = 2 * 1024 * 1024  # unpacked
MAX_FILES = 200
MAX_MEMBERS = 1000  # folders included: a bound on the work, not a limit of the format
NETWORK_MODULES = ("Weather", "Monitor")  # read a network: listed on import


class ProfileError(Exception):
    """A refusal, with the words for the user; nothing was changed."""


# -- names and files ------------------------------------------------------------------------------


def check_name(name: str) -> str:
    if not NAME.fullmatch(name):
        raise ProfileError(
            f"'{name}' is not a profile name: 1 to 40 letters, digits, '_' or '-' are allowed"
        )
    return name


def parse_groups(text: str | None) -> list[str]:
    if not text:
        return list(GROUPS)
    chosen = [g.strip().lower() for g in text.split(",") if g.strip()]
    unknown = [g for g in chosen if g not in GROUPS]
    if unknown or not chosen:
        raise ProfileError(f"--only takes a comma list of {', '.join(GROUPS)}")
    return [g for g in GROUPS if g in chosen]


def group_files(root: Path, group: str) -> list[str]:
    """The files of ``group`` under ``root`` as ``/`` paths, sorted: regular ``.tdl`` files only
    (a link or any other file kind is not part of a profile)."""
    if group == "settings":
        path = root / SETTINGS
        return [SETTINGS] if path.is_file() and not path.is_symlink() else []
    folder = root / FOLDERS[group]
    if not folder.is_dir() or folder.is_symlink():
        return []
    found: list[str] = []
    for current, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not (Path(current) / d).is_symlink())
        for file in files:
            path = Path(current) / file
            if file.endswith(".tdl") and path.is_file() and not path.is_symlink():
                found.append(path.relative_to(root).as_posix())
    return sorted(found)


def profile_groups(root: Path) -> list[str]:
    return [g for g in GROUPS if group_files(root, g)]


def profiles_in(config: Path) -> list[str]:
    folder = config / PROFILES
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and NAME.fullmatch(p.name))


def profile_path(config: Path, name: str) -> Path:
    path = config / PROFILES / check_name(name)
    if not path.is_dir() or path.is_symlink():
        raise ProfileError(f"there is no profile '{name}' (see: tesserae-shell profile list)")
    return path


def _copy_file(source: Path, target: Path) -> None:
    """Copy through a temporary file in the target's folder and a rename: the target is the old
    file or the new one, never half of one."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=target.parent, prefix=".profile-")
    try:
        with os.fdopen(fd, "wb") as out, source.open("rb") as src:
            shutil.copyfileobj(src, out)
        os.replace(temp, target)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def _copy_groups(source: Path, target: Path, groups: list[str]) -> None:
    for group in groups:
        for rel in group_files(source, group):
            _copy_file(source / rel, target / rel)


def _config_copy(config: Path, into: Path) -> Path:
    """The live config without ``profiles/``, as a tree to try things on."""
    tree = into / "config"
    if config.is_dir():
        shutil.copytree(
            config,
            tree,
            symlinks=True,
            ignore=lambda d, names: [PROFILES] if Path(d) == config else [],
        )
    else:
        tree.mkdir()
    return tree


def _replace_groups(tree: Path, profile: Path, groups: list[str]) -> None:
    for group in groups:
        keep = set(group_files(profile, group))
        for rel in group_files(tree, group):
            if rel not in keep:
                (tree / rel).unlink()
        for rel in sorted(keep):
            _copy_file(profile / rel, tree / rel)


def validate(tree: Path) -> list[str]:
    """What ``check`` says about ``tree``: the errors, printed to standard error; empty when it
    would load."""
    from tess_shell.config.settings import load_settings
    from tess_shell.scanner import print_findings, scan

    settings, findings = load_settings(tree)
    if settings is not None:
        findings = scan(settings, tree).findings
    errors = [f for f in findings if f.severity == "error"]
    if errors:
        print_findings(errors, tree)
    return [f.message for f in errors]


# -- commands (each returns the lines to print, or raises ProfileError) ---------------------------


def save(config: Path, name: str, force: bool) -> str:
    check_name(name)
    if not config.is_dir():
        raise ProfileError(f"config directory does not exist: {config}")
    if not any(group_files(config, g) for g in GROUPS):
        raise ProfileError("the config holds no settings.tdl, Shells, Stylesheets or Themes file")
    target = config / PROFILES / name
    if target.exists() and not force:
        raise ProfileError(f"profile '{name}' exists (--force replaces it)")
    staging = Path(tempfile.mkdtemp(dir=_profiles_folder(config), prefix=".new-"))
    try:
        _copy_groups(config, staging, list(GROUPS))
        _put(staging, target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return f"saved profile '{name}' ({', '.join(profile_groups(target))})"


def _profiles_folder(config: Path) -> Path:
    folder = config / PROFILES
    folder.mkdir(exist_ok=True)
    return folder


def _put(staging: Path, target: Path) -> None:
    """``staging`` becomes ``target`` (an existing target goes first)."""
    if target.exists():
        old = target.with_name(f".old-{target.name}")
        shutil.rmtree(old, ignore_errors=True)
        target.rename(old)
        staging.rename(target)
        shutil.rmtree(old, ignore_errors=True)
    else:
        staging.rename(target)


def apply(config: Path, name: str, only: str | None) -> tuple[list[str], list[str]]:
    """Check the result on a copy, keep one backup, replace the files. Returns ``(notes,
    groups changed)``; raises ``ProfileError`` and changes nothing when the copy has errors."""
    source = profile_path(config, name)
    wanted = parse_groups(only)
    notes: list[str] = []
    groups: list[str] = []
    for group in wanted:
        if group_files(source, group):
            groups.append(group)
        else:
            notes.append(f"profile '{name}' has no {group}: that part is left as it is")
    if not groups:
        raise ProfileError("\n".join([*notes, "nothing to apply"]))
    with tempfile.TemporaryDirectory(prefix="tesserae-profile-") as temp:
        tree = _config_copy(config, Path(temp))
        _replace_groups(tree, source, groups)
        problems = validate(tree)
    if problems:
        raise ProfileError(
            f"profile '{name}' would not load ({len(problems)} errors); nothing was changed"
        )
    previous = _profiles_folder(config) / PREVIOUS
    shutil.rmtree(previous, ignore_errors=True)
    previous.mkdir()
    _copy_groups(config, previous, groups)
    _replace_groups(config, source, groups)
    return notes, groups


def export(config: Path, name: str, file: Path) -> str:
    source = profile_path(config, name)
    if file.exists():
        raise ProfileError(f"{file} exists; export does not overwrite")
    files = [rel for g in GROUPS for rel in group_files(source, g)]
    if not files:
        raise ProfileError(f"profile '{name}' holds no file")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for path in [name, *sorted({str(PurePosixPath(r).parent) for r in files} - {"."})]:
                _add(tar, path if path == name else f"{name}/{path}", None)
            for rel in files:
                _add(tar, f"{name}/{rel}", (source / rel).read_bytes())
    fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "wb") as out:
        out.write(buffer.getvalue())
    return f"wrote {file} ({len(files)} files)"


def _add(tar: tarfile.TarFile, path: str, data: bytes | None) -> None:
    info = tarfile.TarInfo(path)
    info.mtime = 0
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    if data is None:
        info.type, info.mode = tarfile.DIRTYPE, 0o755
        tar.addfile(info)
    else:
        info.size, info.mode = len(data), 0o644
        tar.addfile(info, io.BytesIO(data))


# -- import ---------------------------------------------------------------------------------------


@dataclass
class Archive:
    """What passed the checks: the top folder and the files (``/`` path inside it, bytes)."""

    top: str
    files: dict[str, bytes]


def _refuse(why: str) -> ProfileError:
    return ProfileError(f"import refused: {why}; nothing was written")


def read_archive(data: bytes) -> Archive:
    """Inspect every member of a ``.tar.gz`` held in memory. Raises ``ProfileError`` for the
    first thing that is wrong; nothing is extracted to disk."""
    try:
        tar = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise _refuse("it is not a .tar.gz archive") from exc
    top: str | None = None
    files: dict[str, bytes] = {}
    seen: set[str] = set()
    total = members = 0
    try:
        for member in tar:
            members += 1
            if members > MAX_MEMBERS:
                raise _refuse(f"more than {MAX_MEMBERS} members")
            parts = _parts(member.name)
            if top is None:
                top = parts[0]
            elif parts[0] != top:
                raise _refuse("more than one top folder")
            folded = "/".join(p.casefold() for p in parts)
            if folded in seen:
                raise _refuse(f"'{member.name}' is there twice")
            seen.add(folded)
            rel = parts[1:]
            if member.isdir():
                _check_path(rel, member.name, folder=True)
                continue
            if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
                raise _refuse(f"'{member.name}' is not a regular file or folder (a link or device)")
            _check_path(rel, member.name, folder=False)
            total += member.size
            if total > MAX_BYTES:
                raise _refuse("more than 2 MB unpacked")
            if len(files) >= MAX_FILES:
                raise _refuse(f"more than {MAX_FILES} files")
            handle = tar.extractfile(member)
            content = handle.read(member.size + 1) if handle else b""
            files["/".join(rel)] = content
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise _refuse("the archive is damaged") from exc
    if top is None or not files:
        raise _refuse("the archive holds no file")
    return Archive(top, files)


def _parts(name: str) -> list[str]:
    if "\0" in name or "\\" in name or name.startswith("/"):
        raise _refuse(f"'{name}' is not a safe relative path")
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or ".." in parts:
        raise _refuse(f"'{name}' is not a safe relative path")
    return parts


def _check_path(rel: list[str], name: str, *, folder: bool) -> None:
    if not rel:
        return  # the top folder itself
    if rel[0] == "Modules" or name.endswith(".py"):
        raise _refuse(f"'{name}' is code (a Modules folder or a .py file)")
    if folder:
        if rel[0] not in FOLDERS.values():
            raise _refuse(f"'{name}' is not one of settings.tdl, Shells, Stylesheets, Themes")
        return
    if rel == [SETTINGS]:
        return
    if len(rel) < 2 or rel[0] not in FOLDERS.values():
        raise _refuse(f"'{name}' is not one of settings.tdl, Shells, Stylesheets, Themes")
    if not rel[-1].endswith(".tdl"):
        raise _refuse(f"'{name}' is not a .tdl file")


def _words(value: object) -> Iterator[str]:
    if isinstance(value, Word):
        yield value.text
    elif isinstance(value, String):
        yield value.value
    elif isinstance(value, List):
        for item in value.items:
            yield from _words(item)


def _blocks(block: Block) -> Iterator[Block]:
    yield block
    for entry in block.entries:
        if isinstance(entry, Block):
            yield from _blocks(entry)


def code_in(text: str) -> tuple[str | None, set[str]]:
    """Parse ``text`` with the loader's parser. Returns ``(why it is refused or None, names of
    the blocks)``. Only parsed tokens count, so a comment or a string that says "Run" is fine."""
    try:
        result = tess_dl.parse(text)
    except tess_dl.TDLError as exc:
        return f"{exc}", set()
    if result.errors or result.document is None:
        first = result.errors[0] if result.errors else "no document"
        return f"it does not parse: {first}", set()
    names: set[str] = set()
    for block in _blocks(result.document.root):
        names.add(block.type)
        if block.type == "Run_Button":
            return "a Run_Button runs a command", names
        for entry in block.entries:
            if not isinstance(entry, Property):
                continue
            words = {w.strip().casefold() for v in _words(entry.value) for w in v.split(",")}
            if entry.key == "Action" and "run" in words:
                return "an Action: Run starts a program", names
            if entry.key == "Command":
                return "a Command key starts a program", names
            if entry.key == "Shell" and block.type == "Terminal":
                return "a Terminal Shell key selects a program", names
            if entry.key.casefold() == "providers" and "command" in words:
                return "Providers names Command, which starts programs", names
    return None, names


def check_archive(archive: Archive) -> set[str]:
    """The text checks (UTF-8, syntax, code); the names of the blocks used."""
    used: set[str] = set()
    for rel, data in sorted(archive.files.items()):
        if len(data) > MAX_BYTES:
            raise _refuse(f"'{rel}' is too large")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise _refuse(f"'{rel}' is not valid UTF-8") from exc
        why, names = code_in(text)
        if why is not None:
            raise _refuse(f"'{rel}': {why}")
        used |= names
    return used


def import_archive(config: Path, file: Path, name: str | None, force: bool) -> list[str]:
    try:
        with file.open("rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ProfileError(f"cannot read {file}: {exc.strerror}") from exc
    if len(data) > MAX_BYTES:  # a gzip of 2 MB cannot unpack to less than itself in practice
        raise _refuse("the file is larger than 2 MB")
    archive = read_archive(data)
    target_name = check_name(name or archive.top)
    used = check_archive(archive)
    target = config / PROFILES / target_name
    if target.exists() and not force:
        raise ProfileError(f"profile '{target_name}' exists (--force replaces it)")
    with tempfile.TemporaryDirectory(prefix="tesserae-profile-") as temp:
        staged = Path(temp) / "profile"
        for rel, content in archive.files.items():
            path = staged / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        tree = _config_copy(config, Path(temp))
        _replace_groups(tree, staged, profile_groups(staged))
        if validate(tree):
            raise _refuse("the profile would not load (see above)")
        folder = _profiles_folder(config)
        holder = Path(tempfile.mkdtemp(dir=folder, prefix=".new-"))
        try:
            shutil.copytree(staged, holder, dirs_exist_ok=True)
            _put(holder, target)
        except BaseException:
            shutil.rmtree(holder, ignore_errors=True)
            raise
    lines = [f"imported profile '{target_name}' ({', '.join(profile_groups(target))})"]
    network = [m for m in NETWORK_MODULES if m in used]
    if network:
        lines.append(f"this profile uses: {', '.join(network)} (they read a network)")
    lines.append(f"look at the files, then: tesserae-shell profile apply {target_name}")
    return lines


# -- the command line -----------------------------------------------------------------------------


def run(args: argparse.Namespace, options: Options) -> int:
    action = args.action
    config = config_dir(options.config_dir)
    try:
        return _run(action, args, options, config)
    except ProfileError as exc:
        print(f"tesserae-shell: {exc}", file=sys.stderr)
        return int(ExitCode.CONFIG)


def _say(options: Options, ok: bool, text: str, **extra: object) -> None:
    if options.json:
        print(json.dumps({"ok": ok, "message": text, **extra}))
    elif not options.quiet:
        print(text)


def _run(action: str, args: argparse.Namespace, options: Options, config: Path) -> int:
    name: str = getattr(args, "name", "")
    if action == "list":
        found = {n: profile_groups(config / PROFILES / n) for n in profiles_in(config)}
        if options.json:
            print(json.dumps({"ok": True, "profiles": found}))
        elif not found:
            print("no profiles (save the current config with: tesserae-shell profile save NAME)")
        else:
            for n, groups in found.items():
                print(f"{n}: {', '.join(groups) or 'empty'}")
        return int(ExitCode.OK)
    if action == "save":
        _say(options, True, save(config, name, getattr(args, "force", False)))
        return int(ExitCode.OK)
    if action == "export":
        text = export(config, name, Path(args.file))  # noqa: B009
        _say(options, True, text)
        print(
            "check the files for personal values (a location, a URL) before sharing",
            file=sys.stderr,
        )
        return int(ExitCode.OK)
    if action == "import":
        lines = import_archive(
            config,
            Path(args.file),
            getattr(args, "name", None),
            getattr(args, "force", False),  # noqa: B009
        )
        _say(options, True, "\n".join(lines))
        return int(ExitCode.OK)
    notes, groups = apply(config, name, getattr(args, "only", None))
    for note in notes:
        print(note, file=sys.stderr)
    _say(
        options,
        True,
        f"applied profile '{name}' ({', '.join(groups)}); the old files are in profiles/{PREVIOUS}",
    )
    return _reload(options)


def _reload(options: Options) -> int:
    """Ask a running shell to reload; no shell running is fine (it reads the files at start)."""
    from tess_shell.client import Failure, Shell

    try:
        shell = Shell(options.timeout)
        try:
            ok, message = shell.call("Reload")
        finally:
            shell.close()
    except Failure as failure:
        if failure.code == ExitCode.NOT_RUNNING:
            _say(options, True, "no shell is running; it starts with the new files")
            return int(ExitCode.OK)
        print(f"tesserae-shell: {failure.message}", file=sys.stderr)
        return int(failure.code)
    if not ok:
        print(message, file=sys.stderr)
    return int(ExitCode.OK if ok else ExitCode.CONFIG)
