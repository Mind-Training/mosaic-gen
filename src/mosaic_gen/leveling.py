"""Generate boards of a requested difficulty level.

A random board is almost always easy, so harder boards are searched for: start
from a uniquely solvable board and repeatedly nudge it (move a boundary between
two neighbouring rectangles, or move a clue inside its rectangle). A nudge is
kept when the board stays uniquely solvable, does not overshoot the requested
level and is not easier than before, as measured by ``difficulty_score``.

Only the Python standard library is used.
"""

from __future__ import annotations

import random

from .difficulty import DIFFICULTY_LEVELS, difficulty_score
from .generator import (
    BIG_PIECE_THRESHOLD,
    MAX_BIG_PIECES,
    MIN_PIECE_SIZE,
    Clue,
    MosaicBoardSpec,
    MosaicGenerationError,
    Rect,
    count_solutions,
    generate_board,
    rect_area,
)

SEARCH_STEPS = 400
LEVEL_ATTEMPTS = 20
CLUE_MOVE_PROBABILITY = 0.3

Piece = tuple[Rect, Clue]


def _random_clue(rect: Rect, rng: random.Random) -> Clue:
    r0, c0, r1, c1 = rect
    return (rng.randint(r0, r1), rng.randint(c0, c1), rect_area(rect))


def _keep_or_reroll_clue(rect: Rect, old: Clue, rng: random.Random) -> Clue:
    r0, c0, r1, c1 = rect
    if r0 <= old[0] <= r1 and c0 <= old[1] <= c1:
        return (old[0], old[1], rect_area(rect))
    return _random_clue(rect, rng)


def _sorted_pieces(pieces: list[Piece]) -> list[Piece]:
    return sorted(pieces, key=lambda piece: (piece[1][0], piece[1][1]))


def _pieces_are_valid(pieces: list[Piece], max_piece_size: int) -> bool:
    areas = [rect_area(rect) for rect, _clue in pieces]
    if any(not MIN_PIECE_SIZE <= area <= max_piece_size for area in areas):
        return False
    return sum(area > BIG_PIECE_THRESHOLD for area in areas) <= MAX_BIG_PIECES


def _neighbour_pairs(pieces: list[Piece]) -> list[tuple[int, int, str]]:
    """Pairs of rectangles that share a whole edge, so a boundary can slide."""
    pairs: list[tuple[int, int, str]] = []
    for i, (a, _clue_a) in enumerate(pieces):
        for j, (b, _clue_b) in enumerate(pieces):
            if i == j:
                continue
            if a[0] == b[0] and a[2] == b[2] and a[3] + 1 == b[1]:
                pairs.append((i, j, "h"))
            elif a[1] == b[1] and a[3] == b[3] and a[2] + 1 == b[0]:
                pairs.append((i, j, "v"))
    return pairs


def _shift_boundary(
    pieces: list[Piece], rng: random.Random
) -> list[Piece] | None:
    pairs = _neighbour_pairs(pieces)
    if not pairs:
        return None
    i, j, orientation = rng.choice(pairs)
    (a, clue_a), (b, clue_b) = pieces[i], pieces[j]
    if orientation == "h":
        lo, hi, current = a[1], b[3], a[3]
    else:
        lo, hi, current = a[0], b[2], a[2]
    options = [cut for cut in range(lo, hi) if cut != current]
    if not options:
        return None
    cut = rng.choice(options)
    if orientation == "h":
        new_a, new_b = (a[0], a[1], a[2], cut), (b[0], cut + 1, b[2], b[3])
    else:
        new_a, new_b = (a[0], a[1], cut, a[3]), (cut + 1, b[1], b[2], b[3])
    result = list(pieces)
    result[i] = (new_a, _keep_or_reroll_clue(new_a, clue_a, rng))
    result[j] = (new_b, _keep_or_reroll_clue(new_b, clue_b, rng))
    return result


def _move_clue(pieces: list[Piece], rng: random.Random) -> list[Piece] | None:
    index = rng.randrange(len(pieces))
    rect, clue = pieces[index]
    new_clue = _random_clue(rect, rng)
    if new_clue == clue:
        return None
    result = list(pieces)
    result[index] = (rect, new_clue)
    return result


def _neighbour(
    pieces: list[Piece], max_piece_size: int, rng: random.Random
) -> list[Piece] | None:
    if rng.random() < CLUE_MOVE_PROBABILITY:
        candidate = _move_clue(pieces, rng)
    else:
        candidate = _shift_boundary(pieces, rng)
    if candidate is None or not _pieces_are_valid(candidate, max_piece_size):
        return None
    return _sorted_pieces(candidate)


def _search(
    spec: MosaicBoardSpec,
    pieces: list[Piece],
    target: int,
    steps: int,
    rng: random.Random,
) -> list[Piece] | None:
    score = difficulty_score(spec.rows, spec.cols, [c for _r, c in pieces])
    for _step in range(steps):
        if score[0] == target:
            return pieces
        candidate = _neighbour(pieces, spec.max_piece_size, rng)
        if candidate is None:
            continue
        clues = [clue for _rect, clue in candidate]
        if len(count_solutions(spec.rows, spec.cols, clues, limit=2)) != 1:
            continue
        new_score = difficulty_score(spec.rows, spec.cols, clues)
        if new_score[0] > target or new_score < score:
            continue
        pieces, score = candidate, new_score
    return pieces if score[0] == target else None


def generate_board_at_level(
    spec: MosaicBoardSpec,
    rng: random.Random,
    difficulty: int,
    attempts: int = LEVEL_ATTEMPTS,
    steps: int = SEARCH_STEPS,
) -> tuple[list[Clue], list[Rect]]:
    """Return ``(clues, solution)`` of a unique board rated exactly ``difficulty``."""
    if isinstance(difficulty, bool) or difficulty not in DIFFICULTY_LEVELS:
        raise MosaicGenerationError(
            f"difficulty must be one of {', '.join(map(str, DIFFICULTY_LEVELS))}."
        )
    for _attempt in range(attempts):
        clues, solution = generate_board(spec, rng)
        pieces = _sorted_pieces(list(zip(solution, clues)))
        found = _search(spec, pieces, difficulty, steps, rng)
        if found is not None:
            return [clue for _rect, clue in found], [rect for rect, _clue in found]
    raise MosaicGenerationError(
        f"Could not generate a difficulty {difficulty} board of "
        f"{spec.rows}x{spec.cols}."
    )
