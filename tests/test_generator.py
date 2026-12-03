import random
import unittest

from mosaic_gen import (
    DEFAULT_COLS,
    DEFAULT_MAX_PIECE_SIZE,
    DEFAULT_ROWS,
    MosaicBoardSpec,
    MosaicGenerationError,
    count_solutions,
    generate_board,
    generate_mosaic_board,
)


def _cells(rect):
    return {
        (row, col)
        for row in range(rect["r0"], rect["r1"] + 1)
        for col in range(rect["c0"], rect["c1"] + 1)
    }


class MosaicGeneratorTests(unittest.TestCase):
    def test_board_has_the_shared_games_shape(self):
        board = generate_mosaic_board(rows=6, cols=5, max_piece_size=8, seed=1)
        self.assertEqual(
            set(board), {"rows", "cols", "clues", "solution", "placedRegions"}
        )
        self.assertEqual((board["rows"], board["cols"]), (6, 5))
        self.assertEqual(board["placedRegions"], [])
        self.assertEqual(len(board["clues"]), len(board["solution"]))
        self.assertEqual(set(board["clues"][0]), {"row", "col", "value"})
        self.assertEqual(set(board["solution"][0]), {"r0", "c0", "r1", "c1"})

    def test_solution_tiles_the_board_and_matches_every_clue(self):
        board = generate_mosaic_board(rows=8, cols=7, max_piece_size=10, seed=2)
        covered = set()
        for clue, rect in zip(board["clues"], board["solution"]):
            cells = _cells(rect)
            self.assertEqual(len(cells), clue["value"])
            self.assertIn((clue["row"], clue["col"]), cells)
            self.assertTrue(covered.isdisjoint(cells), "rectangles overlap")
            covered |= cells
        self.assertEqual(len(covered), board["rows"] * board["cols"])

    def test_a_clue_value_of_one_is_never_generated(self):
        board = generate_mosaic_board(rows=7, cols=7, max_piece_size=9, seed=3)
        self.assertGreaterEqual(min(clue["value"] for clue in board["clues"]), 2)

    def test_the_solution_is_unique(self):
        spec = MosaicBoardSpec(rows=6, cols=6, max_piece_size=8)
        clues, solution = generate_board(spec, random.Random(7))
        solutions = count_solutions(6, 6, clues, limit=2)
        self.assertEqual(len(solutions), 1)
        self.assertEqual(sorted(solutions[0]), sorted(solution))

    def test_count_solutions_detects_an_ambiguous_clue_set(self):
        # Two clues of 2 on a 2x2 board can be tiled by rows or by columns.
        ambiguous = count_solutions(2, 2, [(0, 0, 2), (1, 1, 2)], limit=3)
        self.assertEqual(len(ambiguous), 2)
        # Clues of 2 at both ends of a 1x4 board force a single tiling.
        unique = count_solutions(1, 4, [(0, 0, 2), (0, 3, 2)], limit=2)
        self.assertEqual(len(unique), 1)

    def test_a_seed_or_rng_makes_boards_reproducible(self):
        first = generate_mosaic_board(rows=6, cols=6, max_piece_size=8, seed=11)
        self.assertEqual(
            first, generate_mosaic_board(rows=6, cols=6, max_piece_size=8, seed=11)
        )
        self.assertEqual(
            first,
            generate_mosaic_board(
                rows=6, cols=6, max_piece_size=8, rng=random.Random(11)
            ),
        )

    def test_defaults_match_the_reference_board_size(self):
        self.assertEqual(
            (DEFAULT_ROWS, DEFAULT_COLS, DEFAULT_MAX_PIECE_SIZE), (11, 9, 15)
        )
        board = generate_mosaic_board(seed=5)
        self.assertEqual((board["rows"], board["cols"]), (11, 9))

    def test_invalid_arguments_are_rejected(self):
        for kwargs in (
            {"rows": 2},
            {"cols": 100},
            {"rows": True},
            {"rows": "5"},
            {"max_piece_size": 1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(MosaicGenerationError):
                generate_mosaic_board(**kwargs)


if __name__ == "__main__":
    unittest.main()
