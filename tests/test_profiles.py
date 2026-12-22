"""Config profiles (Config Profiles): apply checks first and keeps one backup, export and import
round-trip, and import refuses everything that can run code or escape the folder. Nothing runs."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from tess_shell import init_command, profiles
from tess_shell.options import Options

STYLE = "---\nTDL: 0.2\nName: Extra_Stylesheet\n---\n"


@pytest.fixture
def config(tmp_path: Path) -> Path:
    folder = tmp_path / "cfg"
    assert init_command.run(Options(config_dir=folder), known=set()) == 0
    return folder


def snapshot(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file() and "profiles" not in p.relative_to(folder).parts
    }


def archive(members: dict[str, bytes | None], extra: list[tarfile.TarInfo] | None = None) -> Path:
    """A .tar.gz in memory: ``None`` is a folder."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            if data is None:
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        for info in extra or []:
            tar.addfile(info)
    return buffer.getvalue()  # type: ignore[return-value]


def stylesheet(body: str = "") -> bytes:
    return (STYLE + body).encode()


def refused(config: Path, tmp_path: Path, data: bytes, match: str = "") -> None:
    file = tmp_path / "in.tar.gz"
    file.write_bytes(data)
    before = snapshot(config)
    with pytest.raises(profiles.ProfileError, match=match):
        profiles.import_archive(config, file, None, False)
    assert not (config / "profiles").exists() or profiles.profiles_in(config) == []
    assert snapshot(config) == before


def test_apply_a_group_changes_only_it_and_keeps_the_old_files(config: Path) -> None:
    profiles.save(config, "work", False)
    (config / "Stylesheets" / "Desktop_Stylesheet.tdl").write_text(
        (config / "Stylesheets" / "Desktop_Stylesheet.tdl").read_text() + "\n# edited\n"
    )
    edited = snapshot(config)
    (config / "Shells" / "Main_Shell.tdl").write_text(
        (config / "Shells" / "Main_Shell.tdl").read_text() + "\n# also edited\n"
    )
    shells_edited = (config / "Shells" / "Main_Shell.tdl").read_bytes()
    notes, groups = profiles.apply(config, "work", "stylesheets")
    assert groups == ["stylesheets"] and notes == []
    after = snapshot(config)
    assert after["Shells/Main_Shell.tdl"] == shells_edited  # not a part of the apply
    assert (
        after["Stylesheets/Desktop_Stylesheet.tdl"] != edited["Stylesheets/Desktop_Stylesheet.tdl"]
    )
    previous = config / "profiles" / ".previous"
    assert (previous / "Stylesheets" / "Desktop_Stylesheet.tdl").read_bytes() == edited[
        "Stylesheets/Desktop_Stylesheet.tdl"
    ]
    assert not (previous / "Shells").exists()


def test_a_profile_that_would_not_load_changes_nothing(config: Path) -> None:
    profiles.save(config, "good", False)
    bad = config / "profiles" / "bad"
    (bad / "Shells").mkdir(parents=True)
    (bad / "Shells" / "Main_Shell.tdl").write_text(
        "---\nTDL: 0.2\nName: Main_Shell\n---\nBroken {\n"
    )
    before = snapshot(config)
    with pytest.raises(profiles.ProfileError, match="nothing was changed"):
        profiles.apply(config, "bad", None)
    assert snapshot(config) == before
    assert not (config / "profiles" / ".previous").exists()


def test_a_missing_group_is_said_and_left_alone(config: Path) -> None:
    profiles.save(config, "p", False)
    notes, groups = profiles.apply(config, "p", "themes,settings")
    assert groups == ["settings"] and "no themes" in notes[0]
    with pytest.raises(profiles.ProfileError, match="nothing to apply"):
        profiles.apply(config, "p", "themes")


def test_names_are_checked_and_existing_ones_need_force(config: Path) -> None:
    for bad in ("", "a b", "../x", "x" * 41, ".previous"):
        with pytest.raises(profiles.ProfileError):
            profiles.save(config, bad, False)
    profiles.save(config, "one", False)
    with pytest.raises(profiles.ProfileError, match="exists"):
        profiles.save(config, "one", False)
    profiles.save(config, "one", True)


def test_export_then_import_round_trips_byte_for_byte(config: Path, tmp_path: Path) -> None:
    profiles.save(config, "a", False)
    file = tmp_path / "a.tar.gz"
    profiles.export(config, "a", file)
    first = file.read_bytes()
    file.unlink()
    profiles.export(config, "a", file)
    assert file.read_bytes() == first  # fixed times and owners: the same bytes again
    before = snapshot(config)
    profiles.import_archive(config, file, "x", False)
    assert snapshot(config) == before  # import never touches the live config
    a, x = config / "profiles" / "a", config / "profiles" / "x"
    assert {p.relative_to(a): p.read_bytes() for p in a.rglob("*") if p.is_file()} == {
        p.relative_to(x): p.read_bytes() for p in x.rglob("*") if p.is_file()
    }
    with pytest.raises(profiles.ProfileError, match="exists"):
        profiles.import_archive(config, file, "x", False)
    with pytest.raises(profiles.ProfileError, match="does not overwrite"):
        profiles.export(config, "a", file)


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ("A { On_Click { Action: Run, Command: [a] } }", "Action: Run|Command"),
        ("A { On_Click { Action: Run } }", "Action: Run"),
        ("Run_Button { Label: x }", "Run_Button"),
        ("A { Command: x }", "Command key"),
        ("Terminal { Shell: x }", "Shell"),
        ('A { providers: "Applications, Command" }', "Providers"),
        ("A { Providers: [Applications, Command] }", "Providers"),
    ],
)
def test_code_in_a_file_is_refused_by_token(
    config: Path, tmp_path: Path, body: str, why: str
) -> None:
    data = archive(
        {"p": None, "p/Stylesheets": None, "p/Stylesheets/X_Stylesheet.tdl": stylesheet(body)}
    )
    refused(config, tmp_path, data, why)


def test_a_comment_or_string_that_says_run_is_not_refused(config: Path, tmp_path: Path) -> None:
    profiles.save(config, "p", False)
    shell = config / "profiles" / "p" / "Shells" / "Main_Shell.tdl"
    shell.write_text(shell.read_text() + "\n# Run the Command Run_Button\n")
    file = tmp_path / "ok.tar.gz"
    profiles.export(config, "p", file)
    assert profiles.import_archive(config, file, "q", False)[0].startswith("imported profile 'q'")
    why, names = profiles.code_in(STYLE + 'A { Label: "Run a Command", Note: Running }\n')
    assert why is None and names == {"A"}


def own(name: str, kind: bytes = tarfile.SYMTYPE) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.type, info.linkname = kind, "/etc/passwd"
    return info


GOOD = stylesheet()


@pytest.mark.parametrize(
    ("members", "extra", "why"),
    [
        ({"p/Modules/M_Module.tdl": GOOD}, None, "code"),
        ({"p/Modules/x.py": b"print(1)"}, None, "code"),
        ({"p/Stylesheets/x.py": b"print(1)"}, None, "code"),
        ({"/p/Stylesheets/X_Stylesheet.tdl": GOOD}, None, "safe relative"),
        ({"p/Stylesheets/../../x/X_Stylesheet.tdl": GOOD}, None, "safe relative"),
        ({"p\\Stylesheets\\X_Stylesheet.tdl": GOOD}, None, "safe relative"),
        ({"p/Icons/a.png": b"x"}, None, "not one of"),
        ({"p/notes.txt": b"x"}, None, "not one of"),
        ({"p/Stylesheets/a.txt": b"x"}, None, ".tdl"),
        ({"p/Stylesheets/X_Stylesheet.tdl": GOOD, "q/x": b""}, None, "top folder"),
        (
            {"p/Stylesheets/X_Stylesheet.tdl": GOOD, "p/stylesheets/x_stylesheet.tdl": GOOD},
            None,
            "not one of|twice",
        ),
        (
            {"p/Stylesheets/A_Stylesheet.tdl": GOOD, "p/Stylesheets/a_stylesheet.tdl": GOOD},
            None,
            "twice",
        ),
        ({"p/Stylesheets/X_Stylesheet.tdl": b"\xff\xfe"}, None, "UTF-8"),
        ({"p/Stylesheets/X_Stylesheet.tdl": b"A {"}, None, "parse|metadata"),
        ({}, [own("p/Stylesheets/L_Stylesheet.tdl")], "link"),
        ({}, [own("p/Stylesheets/L_Stylesheet.tdl", tarfile.LNKTYPE)], "link"),
        ({}, [own("p/Stylesheets/L_Stylesheet.tdl", tarfile.FIFOTYPE)], "link or device"),
    ],
)
def test_an_unsafe_archive_writes_nothing(
    config: Path,
    tmp_path: Path,
    members: dict[str, bytes | None],
    extra: list[tarfile.TarInfo] | None,
    why: str,
) -> None:
    refused(config, tmp_path, archive(members, extra), why)


def test_the_size_limits_are_exact(config: Path, tmp_path: Path) -> None:
    files = {f"p/Stylesheets/S{i}_Stylesheet.tdl": b"" for i in range(201)}
    refused(config, tmp_path, archive(files), "200 files")
    ok = {f"p/Stylesheets/S{i}_Stylesheet.tdl": b"" for i in range(200)}
    assert profiles.read_archive(archive(ok)).top == "p"  # 200 is allowed by the reader
    big = archive({"p/settings.tdl": b"#" * (2 * 1024 * 1024 + 1)})
    refused(config, tmp_path, big, "2 MB")
    one = archive(
        {
            "p/Stylesheets/A_Stylesheet.tdl": b"a" * (1024 * 1024 + 1),
            "p/Stylesheets/B_Stylesheet.tdl": b"b" * 1024 * 1024,
        }
    )
    refused(config, tmp_path, one, "2 MB")


def test_a_file_that_is_not_an_archive_is_refused(config: Path, tmp_path: Path) -> None:
    refused(config, tmp_path, b"plain text", "not a .tar.gz")


def test_import_lists_the_modules_that_read_a_network() -> None:
    body = "Row { Children { Weather { Latitude: 1 }, Monitor { Url: x } } }"
    data = archive({"p/Shells/W_Shell.tdl": stylesheet(body)})
    assert profiles.check_archive(profiles.read_archive(data)) >= {"Weather", "Monitor"}
