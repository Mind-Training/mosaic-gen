# Mindtraining Mosaic Generator

Generate Mosaic (Shikaku-style) boards with a guaranteed unique solution, using
only the Python standard library.

```python
from mosaic_gen import generate_mosaic_board

board = generate_mosaic_board(rows=11, cols=9, max_piece_size=15, seed=42)
# {"rows": 11, "cols": 9, "clues": [...], "solution": [...], "placedRegions": []}
```

The player divides the board into rectangles: each rectangle must contain
exactly one clue equal to its area, and the rectangles must cover every cell
without overlapping. The returned dictionary has the shape of `MosaicBoard` in
`@mind-training/shared-games-game-mosaic`:

- `clues`: `{"row", "col", "value"}` entries, sorted in reading order.
- `solution`: the unique tiling as `{"r0", "c0", "r1", "c1"}` rectangles, one per
  clue and in the same order.
- `placedRegions`: always an empty list, ready for the player's regions.

Rows and columns accept 3 through 25 and `max_piece_size` at least 2, so a
generated clue is never 1. Pass `seed` or a `random.Random` instance as `rng`
for reproducible boards. Invalid arguments, or a board that cannot be made unique
within the attempt limits, raise `MosaicGenerationError`.

`count_solutions(rows, cols, clues, limit=2)` is also exported to check the
uniqueness of any clue set.

Run the tests with `PYTHONPATH=src python -m unittest discover -s tests`.
