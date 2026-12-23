"""The Launcher's grid layout (Launcher Extras > Files, Categories and Grid): fixed-column rows.
The engine's selection is one dimensional, so Python chunks the cells into rows ``columns`` wide
and does the two-dimensional index math the keys need over the flat list of cells. Pure functions,
standard library only; the module imports this file only when ``layout`` is ``GRID``."""

from __future__ import annotations

from collections.abc import Sequence


def chunk[T](cells: Sequence[T], columns: int) -> list[list[T]]:
    """``cells`` in rows ``columns`` wide; the last row may be shorter."""
    width = max(columns, 1)
    return [list(cells[i : i + width]) for i in range(0, len(cells), width)]


def step(index: int, count: int, key: str, columns: int) -> int:
    """The selected cell after ``key`` (``arrow_left``, ``arrow_right``, ``arrow_up``,
    ``arrow_down``, ``home`` or ``end``) among ``count`` cells in rows ``columns`` wide. Left and
    Right move one cell and cross to the neighboring row at an end of a row; Up and Down move by
    ``columns`` and stop at the first and the last row (no wrap), Down from above a shorter last
    row landing on its last cell; Home and End go to the first and the last cell."""
    if count <= 0:
        return 0
    last = count - 1
    if key == "arrow_left":
        return max(index - 1, 0)
    if key == "arrow_right":
        return min(index + 1, last)
    if key == "arrow_up":
        return index - columns if index >= columns else index
    if key == "arrow_down":
        if index + columns <= last:
            return index + columns
        # a shorter last row: only a cell above it is moved down to its last cell
        return last if index // columns < last // columns else index
    if key == "home":
        return 0
    if key == "end":
        return last
    return index
