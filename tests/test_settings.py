from pathlib import Path

import pytest

from tess_shell.config.settings import Settings, load_settings
from tess_shell.schema.findings import Finding

HEAD = "---\nTDL: 0.2\nName: Settings\n---\n"


def write(cfg: Path, body: str) -> None:
    (cfg / "settings.tdl").write_text(HEAD + body, encoding="utf-8")


def load_ok(cfg: Path) -> Settings:
    settings, findings = load_settings(cfg)
    assert findings == []
    assert settings is not None
    return settings


def load_bad(cfg: Path) -> list[Finding]:
    settings, findings = load_settings(cfg)
    assert settings is None
    assert findings
    return findings


def test_no_file_gives_defaults(tmp_path: Path) -> None:
    s = load_ok(tmp_path)
    assert (s.logging.level, s.logging.format, s.logging.console) == ("INFO", "TEXT", True)
    assert s.main_shell == "Main_Shell.tdl" and s.main_shell_path is None
    assert s.registry == tmp_path / "registry.json"
    assert s.validation_enabled is True


def test_every_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    for d in ("a", "b", "Shells"):
        (tmp_path / d).mkdir()
    (tmp_path / "Shells" / "Mine_Shell.tdl").write_text("x")
    write(
        tmp_path,
        f"""Settings {{
    Main_Shell: Mine_Shell.tdl
    Registry: "{tmp_path}/reg.json"
    Directories {{
        Shells: [~/a, "$HOME/b"]
        Themes: ~/a
    }}
    Logging {{
        Level: DEBUG
        Directory: ~/logs
        Retention: 7
        Format: JSON
        Diagnose: true
        Console: false
        Capture_Stderr: false
    }}
    Validation {{ Enabled: false }}
}}
""",
    )
    s = load_ok(tmp_path)
    assert s.directories["Shells"] == (tmp_path / "a", tmp_path / "b", tmp_path / "Shells")
    assert s.directories["Themes"] == (tmp_path / "a",)
    assert s.main_shell_path == tmp_path / "Shells" / "Mine_Shell.tdl"
    assert s.registry == tmp_path / "reg.json"
    lg = s.logging
    assert (lg.level, lg.format, lg.retention) == ("DEBUG", "JSON", 7)
    assert lg.directory == tmp_path / "logs"
    assert (lg.diagnose, lg.console, lg.capture_stderr) == (True, False, False)
    assert s.validation_enabled is False


def test_control_defaults_to_true_takes_a_boolean_and_refuses_a_word(tmp_path: Path) -> None:
    assert load_ok(tmp_path).control is True
    write(tmp_path, "Settings { Control: false }\n")
    assert load_ok(tmp_path).control is False
    write(tmp_path, "Settings { Control: true }\n")
    assert load_ok(tmp_path).control is True
    write(tmp_path, "Settings { Control: maybe }\n")
    settings, findings = load_settings(tmp_path)
    assert settings is None and any("Control" in f.message for f in findings)


def test_unknown_key_suggests_nearest(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Logging {\n        Levl: INFO\n    }\n}\n")
    (f,) = load_bad(tmp_path)
    assert (f.rule, f.line, f.column) == ("unknown-key", 7, 9)
    assert "Level" in f.hint


def test_lowercase_enum_says_upper_case(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Logging { Level: info }\n}\n")
    (f,) = load_bad(tmp_path)
    assert f.rule == "bad-value" and "write INFO" in f.hint


def test_bad_bool_and_retention(tmp_path: Path) -> None:
    write(
        tmp_path,
        "Settings {\n    Logging {\n        Console: yes\n        Retention: -1\n    }\n}\n",
    )
    assert [f.line for f in load_bad(tmp_path)] == [7, 8]


def test_relative_path(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Directories { Shells: some/dir }\n}\n")
    (f,) = load_bad(tmp_path)
    assert f.rule == "relative-path"


def test_unset_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TESS_UNSET_VAR", raising=False)
    write(tmp_path, "Settings {\n    Directories { Shells: $TESS_UNSET_VAR/x }\n}\n")
    (f,) = load_bad(tmp_path)
    assert f.rule == "unresolved-path" and "TESS_UNSET_VAR" in f.message


def test_missing_directory(tmp_path: Path) -> None:
    write(tmp_path, f'Settings {{\n    Directories {{ Shells: "{tmp_path}/nope" }}\n}}\n')
    (f,) = load_bad(tmp_path)
    assert f.rule == "missing-directory"


def test_explicit_main_shell_missing_lists_directories(tmp_path: Path) -> None:
    (tmp_path / "Shells").mkdir()
    write(tmp_path, "Settings {\n    Main_Shell: Gone.tdl\n}\n")
    (f,) = load_bad(tmp_path)
    assert f.rule == "main-shell-not-found" and str(tmp_path / "Shells") in f.message


def test_wrong_root_block(tmp_path: Path) -> None:
    write(tmp_path, "Shell {\n}\n")
    (f,) = load_bad(tmp_path)
    assert f.rule == "settings-root" and "Settings { }" in f.hint


def test_syntax_error_reported_alone_with_position(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Bogus: 1\n")
    (f,) = load_bad(tmp_path)
    assert (f.file, f.rule, f.line) == ("settings.tdl", "tdl-unclosed-block", 5)


def test_block_written_as_property_is_one_error(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Directories: x\n}\n")
    findings = load_bad(tmp_path)
    assert [f.rule for f in findings] == ["bad-value"]


def test_configured_directory_listed_before_default(tmp_path: Path) -> None:
    (tmp_path / "Styles").mkdir()
    (tmp_path / "extra").mkdir()
    write(tmp_path, f'Settings {{\n    Directories {{ Styles: "{tmp_path}/extra" }}\n}}\n')
    assert load_ok(tmp_path).directories["Styles"] == (tmp_path / "extra", tmp_path / "Styles")


def test_multiple_problems_all_collected(tmp_path: Path) -> None:
    write(tmp_path, "Settings {\n    Nope: 1\n    Logging { Level: x }\n}\n")
    assert len(load_bad(tmp_path)) == 2


def test_debug_panel_hide_defaults_to_keep_and_takes_close(tmp_path: Path) -> None:
    from tess_shell.config.settings import DebugSettings

    (tmp_path / "settings.tdl").write_text(
        "---\nTDL: 0.2\nName: S\n---\nSettings { Debug { Panel_Hide: CLOSE } }\n"
    )
    settings, findings = load_settings(tmp_path)
    assert findings == [] and settings is not None
    assert settings.debug == DebugSettings(panel_hide="CLOSE")
    assert load_settings(tmp_path / "none")[0].debug.panel_hide == "KEEP"  # type: ignore[union-attr]


def test_debug_panel_hide_refuses_another_word_and_a_misspelt_key(tmp_path: Path) -> None:
    for text, needle in (("Panel_Hide: KEPT", "KEEP"), ("Panel_Hid: KEEP", "Panel_Hide")):
        (tmp_path / "settings.tdl").write_text(
            f"---\nTDL: 0.2\nName: S\n---\nSettings {{ Debug {{ {text} }} }}\n"
        )
        settings, findings = load_settings(tmp_path)
        assert settings is None and needle in findings[0].message + findings[0].hint


def test_debug_frame_join_defaults_to_param_and_takes_each_option(tmp_path: Path) -> None:
    from tess_shell.config.settings import DebugSettings
    from tess_shell.surfaces.join import JOINS

    assert load_settings(tmp_path / "none")[0].debug.frame_join == "PARAM"  # type: ignore[union-attr]
    for word in JOINS:
        (tmp_path / "settings.tdl").write_text(
            f"---\nTDL: 0.2\nName: S\n---\nSettings {{ Debug {{ Frame_Join: {word} }} }}\n"
        )
        settings, findings = load_settings(tmp_path)
        assert findings == [] and settings is not None
        assert settings.debug == DebugSettings(frame_join=word)


def test_debug_frame_blend_defaults_to_linear_and_takes_srgb(tmp_path: Path) -> None:
    from tess_shell.config.settings import DebugSettings

    assert load_settings(tmp_path / "none")[0].debug.frame_blend == "LINEAR"  # type: ignore[union-attr]
    for word in ("SRGB", "LINEAR"):
        (tmp_path / "settings.tdl").write_text(
            f"---\nTDL: 0.2\nName: S\n---\nSettings {{ Debug {{ Frame_Blend: {word} }} }}\n"
        )
        settings, findings = load_settings(tmp_path)
        assert findings == [] and settings is not None
        assert settings.debug == DebugSettings(frame_blend=word)
        assert settings.debug.frame_join == "PARAM" and settings.debug.panel_hide == "KEEP"


def test_debug_frame_blend_goes_with_the_other_debug_keys(tmp_path: Path) -> None:
    from tess_shell.config.settings import DebugSettings

    (tmp_path / "settings.tdl").write_text(
        "---\nTDL: 0.2\nName: S\n---\n"
        "Settings { Debug { Panel_Hide: CLOSE, Frame_Join: SMIL, Frame_Blend: LINEAR } }\n"
    )
    settings, findings = load_settings(tmp_path)
    assert findings == [] and settings is not None
    assert settings.debug == DebugSettings("CLOSE", "SMIL", "LINEAR")


def test_debug_frame_blend_refuses_another_word_and_a_lower_case_one(tmp_path: Path) -> None:
    for text, needle in (
        ("Frame_Blend: GAMMA", "SRGB"),
        ("Frame_Blend: linear", "upper case, write LINEAR"),
        ("Frame_Blends: LINEAR", "Frame_Blend"),
    ):
        (tmp_path / "settings.tdl").write_text(
            f"---\nTDL: 0.2\nName: S\n---\nSettings {{ Debug {{ {text} }} }}\n"
        )
        settings, findings = load_settings(tmp_path)
        assert settings is None and needle in findings[0].message + findings[0].hint


def test_debug_takes_panel_hide_and_frame_join_together(tmp_path: Path) -> None:
    from tess_shell.config.settings import DebugSettings

    (tmp_path / "settings.tdl").write_text(
        "---\nTDL: 0.2\nName: S\n---\n"
        "Settings { Debug { Panel_Hide: CLOSE, Frame_Join: SHADER } }\n"
    )
    settings, findings = load_settings(tmp_path)
    assert findings == [] and settings is not None
    assert settings.debug == DebugSettings(panel_hide="CLOSE", frame_join="SHADER")


def test_debug_frame_join_refuses_another_word_and_a_lower_case_one(tmp_path: Path) -> None:
    for text, needle in (
        ("Frame_Join: MORPH", "SMIL"),
        ("Frame_Join: shader", "upper case, write SHADER"),
        ("Frame_Joins: SMIL", "Frame_Join"),
    ):
        (tmp_path / "settings.tdl").write_text(
            f"---\nTDL: 0.2\nName: S\n---\nSettings {{ Debug {{ {text} }} }}\n"
        )
        settings, findings = load_settings(tmp_path)
        assert settings is None and needle in findings[0].message + findings[0].hint


def test_density_is_compact_unless_the_file_says_otherwise(tmp_path: Path) -> None:
    assert load_ok(tmp_path).appearance.density == "COMPACT"
    write(tmp_path, "Settings { Appearance { Density: DENSE } }")
    assert load_ok(tmp_path).appearance.density == "DENSE"


def test_a_density_that_is_no_level_is_refused_naming_the_levels(tmp_path: Path) -> None:
    write(tmp_path, "Settings { Appearance { Density: ROOMY } }")
    (finding,) = load_bad(tmp_path)
    assert finding.rule == "bad-value" and "DEFAULT, COMPACT, DENSE" in finding.message


def test_scheme_is_default_unless_the_file_says_light_or_dark(tmp_path: Path) -> None:
    assert load_ok(tmp_path).appearance.scheme == "DEFAULT"
    write(tmp_path, "Settings { Appearance { Scheme: DARK } }")
    assert load_ok(tmp_path).appearance.scheme == "DARK"
    write(tmp_path, "Settings { Appearance { Scheme: BLUE } }")
    (finding,) = load_bad(tmp_path)
    assert finding.rule == "bad-value" and "DEFAULT, LIGHT, DARK" in finding.message


def test_primary_from_accent_is_a_boolean_default_false(tmp_path: Path) -> None:
    assert load_ok(tmp_path).appearance.primary_from_accent is False
    write(tmp_path, "Settings { Appearance { Primary_From_Accent: true } }")
    assert load_ok(tmp_path).appearance.primary_from_accent is True
    write(tmp_path, "Settings { Appearance { Primary_From_Accent: MAYBE } }")
    assert load_bad(tmp_path)
