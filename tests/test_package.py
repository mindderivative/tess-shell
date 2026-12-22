from importlib.metadata import version

import tess_shell


def test_version_matches_metadata() -> None:
    assert tess_shell.__version__ == version("tesserae-shell")


def test_engine_version_matches_metadata() -> None:
    from tess_shell.engine_version import engine_version

    assert engine_version() == version("tesserae-engine")
