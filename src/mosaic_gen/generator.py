"""Mosaic (Shikaku-style) board generation with a guaranteed unique solution.

The player divides the board into rectangles; each rectangle must contain
exactly one clue equal to its area, covering every cell with no overlaps.

A board is carved by cutting an empty grid into random rectangles, dropping one
clue per piece, and then running a backtracking solver to confirm that the
carved tiling is the only one matching those clues. A board that is not unique
is discarded and the whole partition is regenerated.

Only the Python standard library is used.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

Rect = tuple[int, int, int, int]  # r0, c0, r1, c1
Clue = tuple[int, int, int]  # row, col, value

BIG_PIECE_THRESHOLD = 12
MAX_BIG_PIECES = 2
MIN_DIMENSION = 3
MAX_DIMENSION = 25
MIN_PIECE_SIZE = 2
DEFAULT_ROWS = 11
DEFAULT_COLS = 9
DEFAULT_MAX_PIECE_SIZE = 15
PARTITION_ATTEMPTS = 500
BOARD_ATTEMPTS = 200


class MosaicGenerationError(Exception):
    """Raised when a Mosaic board cannot be generated from the given arguments."""


@dataclass(frozen=True)
class MosaicBoardSpec:
    rows: int
    cols: int
    max_piece_size: int


def rect_area(rect: Rect) -> int:
    r0, c0, r1, c1 = rect
    return (r1 - r0 + 1) * (c1 - c0 + 1)


def _split_points(length: int, other_dim: int) -> list[int]:
    """Offsets (1..length-1) that cut ``length`` into two parts, neither
    smaller than 2 cells once multiplied by ``other_dim``."""
    if other_dim >= 2:
        return list(range(1, length))
    if length >= 4:
        return list(range(2, length - 1))
    return []


def _split_probability(area: int, max_size: int) -> float:
    return min(0.9, (area / max_size) * 0.6)


def _partition_once(
    rows: int, cols: int, max_size: int, rng: random.Random
) -> list[Rect]:
    """Cut the grid into random rectangles; raise ``ValueError`` when stuck."""
    pieces: list[Rect] = []

    def recurse(r0: int, c0: int, r1: int, c1: int) -> None:
        height = r1 - r0 + 1
        width = c1 - c0 + 1
        area = height * width
        h_points = _split_points(height, width)
        v_points = _split_points(width, height)
        must_split = area > max_size
        can_split = bool(h_points) or bool(v_points)
        want_split = must_split or (
            can_split and rng.random() < _split_probability(area, max_size)
        )
        if want_split and can_split:
            orientations = [
                orientation
                for orientation, points in (("h", h_points), ("v", v_points))
                if points
            ]
            orientation = rng.choice(orientations)
            if orientation == "h":
                k = rng.choice(h_points)
                recurse(r0, c0, r0 + k - 1, c1)
                recurse(r0 + k, c0, r1, c1)
            else:
                k = rng.choice(v_points)
                recurse(r0, c0, r1, c0 + k - 1)
                recurse(r0, c0 + k, r1, c1)
            return
        if area > max_size:
            # No valid split point is left but the piece is still oversize:
            # abandon this partition and retry with a fresh one.
            raise ValueError("stuck-oversize-piece")
        pieces.append((r0, c0, r1, c1))

    recurse(0, 0, rows - 1, cols - 1)
    return pieces


def generate_partition(
    rows: int,
    cols: int,
    max_size: int,
    rng: random.Random,
    attempts: int = PARTITION_ATTEMPTS,
) -> list[Rect]:
    for _attempt in range(attempts):
        try:
            pieces = _partition_once(rows, cols, max_size, rng)
        except ValueError:
            continue

        big_pieces = [p for p in pieces if rect_area(p) > BIG_PIECE_THRESHOLD]
        if len(big_pieces) <= MAX_BIG_PIECES:
            return pieces
    raise MosaicGenerationError(
        f"Could not partition a {rows}x{cols} board within {attempts} attempts."
    )


def _clues_inside(rect: Rect, clues: list[Clue]) -> list[int]:
    r0, c0, r1, c1 = rect
    return [
        index
        for index, clue in enumerate(clues)
        if r0 <= clue[0] <= r1 and c0 <= clue[1] <= c1
    ]


def _candidate_rects_for_clue(
    rows: int, cols: int, clues: list[Clue], index: int
) -> list[Rect]:
    row, col, value = clues[index]
    rects: list[Rect] = []
    for height in range(1, value + 1):
        if value % height:
            continue
        width = value // height
        for r0 in range(row - height + 1, row + 1):
            r1 = r0 + height - 1
            if r0 < 0 or r1 >= rows:
                continue
            for c0 in range(col - width + 1, col + 1):
                c1 = c0 + width - 1
                if c0 < 0 or c1 >= cols:
                    continue
                rect = (r0, c0, r1, c1)
                if _clues_inside(rect, clues) == [index]:
                    rects.append(rect)
    return rects


def count_solutions(
    rows: int, cols: int, clues: list[Clue], limit: int = 2
) -> list[list[Rect]]:
    """Return up to ``limit`` distinct tilings that satisfy every clue."""
    candidates = [
        _candidate_rects_for_clue(rows, cols, clues, index)
        for index in range(len(clues))
    ]
    occupied = [[False] * cols for _row in range(rows)]
    picks: list[Rect | None] = [None] * len(clues)
    solutions: list[list[Rect]] = []

    def fits(rect: Rect) -> bool:
        r0, c0, r1, c1 = rect
        return all(
            not occupied[r][c] for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)
        )

    def fill(rect: Rect, value: bool) -> None:
        r0, c0, r1, c1 = rect
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                occupied[r][c] = value

    def backtrack() -> None:
        if len(solutions) >= limit:
            return
        best_index = None
        best_options: list[Rect] | None = None
        for index in range(len(clues)):
            if picks[index] is not None:
                continue
            options = [rect for rect in candidates[index] if fits(rect)]
            if not options:
                return
            if best_options is None or len(options) < len(best_options):
                best_index, best_options = index, options
                if len(best_options) == 1:
                    break
        if best_index is None:
            solutions.append([rect for rect in picks if rect is not None])
            return
        for rect in best_options or []:
            fill(rect, True)
            picks[best_index] = rect
            backtrack()
            fill(rect, False)
            picks[best_index] = None
            if len(solutions) >= limit:
                return

    backtrack()
    return solutions


def generate_board(
    spec: MosaicBoardSpec,
    rng: random.Random,
    attempts: int = BOARD_ATTEMPTS,
) -> tuple[list[Clue], list[Rect]]:
    for _attempt in range(attempts):
        pieces = generate_partition(spec.rows, spec.cols, spec.max_piece_size, rng)
        raw_clues: list[Clue] = []
        for piece in pieces:
            r0, c0, r1, c1 = piece
            raw_clues.append(
                (rng.randint(r0, r1), rng.randint(c0, c1), rect_area(piece))
            )

        order = sorted(
            range(len(raw_clues)), key=lambda i: (raw_clues[i][0], raw_clues[i][1])
        )
        clues = [raw_clues[i] for i in order]

        solutions = count_solutions(spec.rows, spec.cols, clues, limit=2)
        if len(solutions) == 1:
            return clues, solutions[0]
    raise MosaicGenerationError(
        f"Could not generate a unique-solution {spec.rows}x{spec.cols} board."
    )


def serialize_mosaic_board(
    spec: MosaicBoardSpec, clues: list[Clue], solution: list[Rect]
) -> dict:
    """Shape consumed by the shared-games Mosaic engine (``MosaicBoard``)."""
    return {
        "rows": spec.rows,
        "cols": spec.cols,
        "clues": [
            {"row": row, "col": col, "value": value} for row, col, value in clues
        ],
        "solution": [
            {"r0": r0, "c0": c0, "r1": r1, "c1": c1} for r0, c0, r1, c1 in solution
        ],
        "placedRegions": [],
    }


def _validate_spec(rows: int, cols: int, max_piece_size: int) -> MosaicBoardSpec:
    for name, value in (
        ("rows", rows),
        ("cols", cols),
        ("max_piece_size", max_piece_size),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise MosaicGenerationError(f"{name} must be an integer.")
    for name, value in (("rows", rows), ("cols", cols)):
        if not MIN_DIMENSION <= value <= MAX_DIMENSION:
            raise MosaicGenerationError(
                f"{name} must be between {MIN_DIMENSION} and {MAX_DIMENSION}."
            )
    if max_piece_size < MIN_PIECE_SIZE:
        raise MosaicGenerationError(
            f"max_piece_size must be at least {MIN_PIECE_SIZE}."
        )
    return MosaicBoardSpec(rows=rows, cols=cols, max_piece_size=max_piece_size)


def generate_mosaic_board(
    rows: int = DEFAULT_ROWS,
    cols: int = DEFAULT_COLS,
    max_piece_size: int = DEFAULT_MAX_PIECE_SIZE,
    *,
    seed: int | None = None,
    rng: random.Random | None = None,
    difficulty: int | None = None,
) -> dict:
    """Generate a uniquely solvable board.

    Returns ``{"rows", "cols", "clues", "solution", "placedRegions"}``. Pass
    ``seed`` (or an ``rng``) for a reproducible board; ``rng`` wins when both are
    given. ``difficulty`` (0, 1 or 2, see ``rate_difficulty``) asks for a board
    rated exactly that level; leave it ``None`` for an unrated random board.
    Raises ``MosaicGenerationError`` for invalid arguments or when no unique
    board is found within the attempt limits.
    """
    spec = _validate_spec(rows, cols, max_piece_size)
    generator = rng if rng is not None else random.Random(seed)
    if difficulty is None:
        clues, solution = generate_board(spec, generator)
    else:
        # Imported here because the leveling module itself builds on this one.
        from .leveling import generate_board_at_level

        clues, solution = generate_board_at_level(spec, generator, difficulty)
    return serialize_mosaic_board(spec, clues, solution)
