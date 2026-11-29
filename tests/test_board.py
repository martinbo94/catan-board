"""Tests for the constructive board generator and the fairness objective.

Replaces the old app/test_fair_board.py script (which printed and plotted
stats) with assertions that run in CI.
"""
import random
import statistics
from collections import Counter

import pytest

from app.board import Board, FairBoard, _fair_score_arrays
from app.presets import PRESETS, build_board

EXPECTED_TERRAIN = {'Wood': 4, 'Brick': 3, 'Sheep': 4, 'Wheat': 4, 'Ore': 3, 'Desert': 1}
EXPECTED_NUMBERS = Counter([2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12])


@pytest.fixture(autouse=True)
def seeded():
    random.seed(1234)


def assert_well_formed(board):
    assert len(board.tiles) == 19
    assert Counter(t.terrain for t in board.tiles) == EXPECTED_TERRAIN
    assert Counter(t.number for t in board.tiles if t.number is not None) == EXPECTED_NUMBERS
    desert = [t for t in board.tiles if t.terrain == 'Desert']
    assert desert[0].number is None


@pytest.mark.parametrize("max_inter", [12, 13])
@pytest.mark.parametrize("allow_desert_edge", [True, False])
def test_random_boards_satisfy_all_constraints(max_inter, allow_desert_edge):
    for _ in range(200):
        board = Board(allow_desert_edge=allow_desert_edge, max_intersection_probability=max_inter)
        board.generate_random_board()
        assert_well_formed(board)
        assert board.is_valid()


@pytest.mark.parametrize("preset", list(PRESETS))
def test_presets_produce_valid_boards(preset):
    board = build_board(preset)
    assert_well_formed(board)
    assert board.is_valid()
    if preset == "competitive":
        desert = next(i for i, t in enumerate(board.tiles) if t.terrain == 'Desert')
        assert desert not in Board.EDGE_TILES


def test_fair_boards_score_better_than_random_boards():
    weights = FairBoard()._weights

    def score(board):
        return _fair_score_arrays([t.terrain for t in board.tiles],
                                  [t.number for t in board.tiles], weights)

    random_scores, fair_scores = [], []
    for _ in range(20):
        rb = Board(max_intersection_probability=12)
        rb.generate_random_board()
        random_scores.append(score(rb))

        fb = FairBoard()
        fb.fair_candidates = 50
        fb.generate_fair_board()
        fair_scores.append(score(fb))

    assert statistics.mean(fair_scores) < 0.6 * statistics.mean(random_scores)


def test_same_seed_gives_same_board():
    random.seed(42)
    a = build_board("balanced")
    random.seed(42)
    b = build_board("balanced")
    assert a.tiles == b.tiles


def test_visualize_returns_png():
    board = build_board("random")
    data = board.visualize_board().getvalue()
    assert data.startswith(b"\x89PNG")
