import random
import unittest

from mosaic_gen import (
    DIFFICULTY_LEVELS,
    MosaicBoardSpec,
    MosaicGenerationError,
    count_solutions,
    generate_board,
    generate_mosaic_board,
    rate_difficulty,
)


class RateDifficultyTests(unittest.TestCase):
    def test_levels_are_zero_one_two(self):
        self.assertEqual(DIFFICULTY_LEVELS, (0, 1, 2))

    def test_forced_clues_rate_easy(self):
        # Clues of 2 at both ends of a 1x4 board each have a single rectangle.
        self.assertEqual(rate_difficulty(1, 4, [(0, 0, 2), (0, 3, 2)]), 0)

    def test_every_generated_board_gets_a_valid_level(self):
        for seed in range(15):
            spec = MosaicBoardSpec(rows=7, cols=7, max_piece_size=9)
            clues, _solution = generate_board(spec, random.Random(seed))
            with self.subTest(seed=seed):
                self.assertIn(rate_difficulty(7, 7, clues), DIFFICULTY_LEVELS)

    def test_rating_is_deterministic(self):
        spec = MosaicBoardSpec(rows=8, cols=7, max_piece_size=10)
        clues, _solution = generate_board(spec, random.Random(4))
        self.assertEqual(
            rate_difficulty(8, 7, clues), rate_difficulty(8, 7, list(clues))
        )

    def test_clue_sets_without_a_tiling_are_rejected(self):
        # A single clue of 3 cannot cover a 2x2 board.
        with self.assertRaises(MosaicGenerationError):
            rate_difficulty(2, 2, [(0, 0, 3)])

    def test_harder_ratings_need_at_least_one_ambiguous_board(self):
        # The rater must not call everything easy: scan seeds for a board that
        # direct deductions cannot finish, and check it is still unique.
        spec = MosaicBoardSpec(rows=11, cols=9, max_piece_size=15)
        for seed in range(300):
            clues, _solution = generate_board(spec, random.Random(seed))
            if rate_difficulty(11, 9, clues) > 0:
                self.assertEqual(len(count_solutions(11, 9, clues, limit=2)), 1)
                return
        self.fail("no board above level 0 found in 300 seeds")


class DifficultyGenerationTests(unittest.TestCase):
    def test_each_level_is_generated_unique_and_rated_exactly(self):
        for level in DIFFICULTY_LEVELS:
            board = generate_mosaic_board(
                rows=8, cols=7, max_piece_size=10, seed=level, difficulty=level
            )
            clues = [(c["row"], c["col"], c["value"]) for c in board["clues"]]
            with self.subTest(level=level):
                self.assertEqual(rate_difficulty(8, 7, clues), level)
                self.assertEqual(len(count_solutions(8, 7, clues, limit=2)), 1)

    def test_leveled_boards_keep_the_shared_games_shape(self):
        board = generate_mosaic_board(rows=7, cols=7, difficulty=2, seed=9)
        covered = set()
        for clue, rect in zip(board["clues"], board["solution"]):
            cells = {
                (r, c)
                for r in range(rect["r0"], rect["r1"] + 1)
                for c in range(rect["c0"], rect["c1"] + 1)
            }
            self.assertEqual(len(cells), clue["value"])
            self.assertIn((clue["row"], clue["col"]), cells)
            self.assertTrue(covered.isdisjoint(cells))
            covered |= cells
        self.assertEqual(len(covered), 49)

    def test_leveled_boards_are_reproducible(self):
        first = generate_mosaic_board(rows=7, cols=7, difficulty=1, seed=3)
        self.assertEqual(
            first, generate_mosaic_board(rows=7, cols=7, difficulty=1, seed=3)
        )

    def test_invalid_difficulty_is_rejected(self):
        for value in (3, -1, True, "1"):
            with self.subTest(value=value), self.assertRaises(MosaicGenerationError):
                generate_mosaic_board(rows=6, cols=6, difficulty=value)

    def test_difficulty_none_keeps_the_unrated_boards_unchanged(self):
        self.assertEqual(
            generate_mosaic_board(rows=6, cols=6, max_piece_size=8, seed=11),
            generate_mosaic_board(
                rows=6, cols=6, max_piece_size=8, seed=11, difficulty=None
            ),
        )


if __name__ == "__main__":
    unittest.main()
