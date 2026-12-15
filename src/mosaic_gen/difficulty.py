"""Rate how hard a Mosaic board is to solve by hand.

The rater plays the board the way a person would, without guessing, and reports
the strongest technique it needed:

* ``0`` - direct deductions only: a clue with a single possible rectangle, or a
  cell that only one clue can still reach.
* ``1`` - also needs lookahead: discarding a rectangle because it would leave
  another clue without any rectangle, or a cell that nobody can cover.
* ``2`` - deductions alone are not enough; the player has to try a hypothesis.

Only the Python standard library is used.
"""

from __future__ import annotations

from .generator import (
    Clue,
    MosaicGenerationError,
    Rect,
    _candidate_rects_for_clue,
)

EASY = 0
MEDIUM = 1
HARD = 2
DIFFICULTY_LEVELS = (EASY, MEDIUM, HARD)


def _cells(rect: Rect) -> frozenset[tuple[int, int]]:
    r0, c0, r1, c1 = rect
    return frozenset((r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1))


class _Deductions:
    """Candidate rectangles per clue, narrowed by human-style deductions."""

    def __init__(self, rows: int, cols: int, clues: list[Clue]) -> None:
        self.rows = rows
        self.cols = cols
        self.count = len(clues)
        self.candidates: list[set[Rect]] = [
            set(_candidate_rects_for_clue(rows, cols, clues, index))
            for index in range(self.count)
        ]
        self.placed: dict[int, Rect] = {}
        self._footprint: dict[Rect, frozenset[tuple[int, int]]] = {}
        for options in self.candidates:
            for rect in options:
                self._footprint[rect] = _cells(rect)
        if any(not options for options in self.candidates):
            raise MosaicGenerationError("The clues admit no tiling.")

    def solved(self) -> bool:
        return len(self.placed) == self.count

    def unsolved(self) -> int:
        return self.count - len(self.placed)

    def _place(self, index: int, rect: Rect) -> None:
        self.placed[index] = rect
        self.candidates[index] = {rect}
        taken = self._footprint[rect]
        for other in range(self.count):
            if other in self.placed:
                continue
            self.candidates[other] = {
                option
                for option in self.candidates[other]
                if self._footprint[option].isdisjoint(taken)
            }
            if not self.candidates[other]:
                raise MosaicGenerationError("The clues admit no tiling.")

    def _covered_cells(self) -> set[tuple[int, int]]:
        covered: set[tuple[int, int]] = set()
        for rect in self.placed.values():
            covered |= self._footprint[rect]
        return covered

    def _cell_owners(self) -> dict[tuple[int, int], set[int]]:
        owners: dict[tuple[int, int], set[int]] = {}
        for index in range(self.count):
            if index in self.placed:
                continue
            for rect in self.candidates[index]:
                for cell in self._footprint[rect]:
                    owners.setdefault(cell, set()).add(index)
        return owners

    def direct_pass(self) -> bool:
        """Apply the direct deductions once; return whether anything changed."""
        changed = False
        for index in range(self.count):
            if index not in self.placed and len(self.candidates[index]) == 1:
                self._place(index, next(iter(self.candidates[index])))
                changed = True

        owners = self._cell_owners()
        covered = self._covered_cells()
        for cell, claimants in owners.items():
            if cell in covered or len(claimants) != 1:
                continue
            (index,) = claimants
            if index in self.placed:
                continue
            keep = {
                rect for rect in self.candidates[index] if cell in self._footprint[rect]
            }
            if keep != self.candidates[index]:
                self.candidates[index] = keep
                changed = True
        return changed

    def _rect_is_impossible(self, index: int, rect: Rect) -> bool:
        taken = self._footprint[rect]
        for other in range(self.count):
            if other == index or other in self.placed:
                continue
            if all(
                not self._footprint[option].isdisjoint(taken)
                for option in self.candidates[other]
            ):
                return True
        reachable: set[tuple[int, int]] = set(self._covered_cells()) | taken
        for other in range(self.count):
            if other == index or other in self.placed:
                continue
            for option in self.candidates[other]:
                if self._footprint[option].isdisjoint(taken):
                    reachable |= self._footprint[option]
        return len(reachable) < self.rows * self.cols

    def lookahead_pass(self) -> bool:
        """Discard rectangles that would break the board; return if any went."""
        changed = False
        for index in range(self.count):
            if index in self.placed:
                continue
            for rect in sorted(self.candidates[index]):
                if len(self.candidates[index]) == 1:
                    break
                if self._rect_is_impossible(index, rect):
                    self.candidates[index].discard(rect)
                    changed = True
        return changed

    def run(self, *, lookahead: bool) -> None:
        while True:
            if self.direct_pass():
                continue
            if lookahead and self.lookahead_pass():
                continue
            return


def rate_difficulty(rows: int, cols: int, clues: list[Clue]) -> int:
    """Return ``0``, ``1`` or ``2`` for how hard ``clues`` are to solve by hand.

    Raises ``MosaicGenerationError`` when the clues admit no tiling.
    """
    deductions = _Deductions(rows, cols, clues)
    deductions.run(lookahead=False)
    if deductions.solved():
        return EASY
    deductions.run(lookahead=True)
    if deductions.solved():
        return MEDIUM
    return HARD


def difficulty_score(
    rows: int, cols: int, clues: list[Clue]
) -> tuple[int, int, int]:
    """Finer-grained rating used to steer the search towards harder boards.

    Returns ``(level, unsolved_by_direct, unsolved_by_lookahead)``: the level of
    :func:`rate_difficulty` followed by how many clues each kind of deduction
    leaves undecided. Comparing tuples orders boards from easiest to hardest.
    """
    deductions = _Deductions(rows, cols, clues)
    deductions.run(lookahead=False)
    unsolved_direct = deductions.unsolved()
    if deductions.solved():
        return (EASY, 0, 0)
    deductions.run(lookahead=True)
    level = MEDIUM if deductions.solved() else HARD
    return (level, unsolved_direct, deductions.unsolved())
