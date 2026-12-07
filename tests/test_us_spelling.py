"""US English only (owner rule 2026-12-04): prose, comments, docstrings, user-visible strings and
the generated documentation use US spellings. The words a British spelling would be (colour,
behaviour, centre, grey, neighbour, licence, labelled, -ise verbs...) are looked for in the text of
the repository, not in identifiers: only comments and strings of Python files, and the text of
markdown, TDL and JavaScript files. The changelog and the upgrade notes are history and are left as
they were written."""

from __future__ import annotations

import io
import re
import subprocess
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# the British stems and their US form (the stem is the start of a word: colour, colours, coloured)
BRITISH = (
    "colour behaviour centre grey neighbour favour honour licence labelled labelling artefact "
    "judgement minimis maximis recognis organis initialis serialis normalis customis catalogue "
    "cancelled cancelling"
).split()
WORD = re.compile(
    r"(?<![\w.`])(" + "|".join(BRITISH) + r")([A-Za-z]*)(?![\w`(])",
    re.IGNORECASE,
)
HISTORY = {"CHANGELOG.md", "docs/upgrading.md"}
SKIP_DIRS = {".git", "__pycache__", "graphify-out", ".venv", "node_modules", "site", "fixtures"}
THIS = "tests/test_us_spelling.py"


def files() -> list[Path]:
    """The files of the repository: the tracked ones when git can say, else what is on disk (the
    CI job also clones a helper of the engine next to them, which is not ours)."""
    found: list[Path] = []
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.split()
    paths = [ROOT / name for name in tracked] if tracked else sorted(ROOT.rglob("*"))
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file() or SKIP_DIRS & set(path.relative_to(ROOT).parts):
            continue
        if rel in HISTORY or rel == THIS:
            continue
        if path.suffix in (".py", ".md", ".tdl", ".js"):
            found.append(path)
    return found


def prose_of(path: Path) -> list[tuple[int, str]]:
    """(line, text) of what a reader sees: a Python file's comments and strings, or the whole text
    of any other file."""
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".py":
        return list(enumerate(text.splitlines(), 1))
    out: list[tuple[int, str]] = []
    middle = getattr(tokenize, "FSTRING_MIDDLE", -1)
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type in (tokenize.COMMENT, tokenize.STRING, middle):
            for n, line in enumerate(token.string.splitlines(), token.start[0]):
                out.append((n, line))
    return out


def british(path: Path) -> list[str]:
    found = []
    for n, line in prose_of(path):
        for m in WORD.finditer(line):
            if m.group(2).lower().startswith("error"):  # CancelledError, asyncio's own class
                continue
            found.append(f"{path.relative_to(ROOT)}:{n}: {m.group(0)}")
    return found


def test_the_repository_is_written_in_us_english() -> None:
    problems = [p for path in files() for p in british(path)]
    assert not problems, f"{len(problems)} British spellings; first: {problems[:10]}"


@pytest.mark.parametrize(
    ("text", "flagged"),
    [
        ("the colour of it", True),
        ("Behaviour of a block", True),
        ("centred", True),
        ("the color of it", False),
        ("centre_y is an identifier", False),
        ("asyncio.CancelledError", False),
        ("a future.cancelled() call", False),
        ("``cancelled`` the attribute", False),
    ],
)
def test_the_check_finds_the_words_and_leaves_identifiers_alone(text: str, flagged: bool) -> None:
    hits = [m for m in WORD.finditer(text) if not m.group(2).lower().startswith("error")]
    assert bool(hits) is flagged
