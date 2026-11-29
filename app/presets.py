"""Board style presets shared by the CLI, the Slack modal and the HTTP API."""
from app.board import Board, FairBoard

PRESETS = {
    "random": {
        "label": "🎲 Random",
        "description": "Pure luck — anything goes, desert anywhere.",
    },
    "balanced": {
        "label": "⚖️ Balanced",
        "description": "Fair resources & numbers, even economy.",
    },
    "competitive": {
        "label": "🏆 Competitive",
        "description": "Tournament-even map, no wasted center.",
    },
}


def build_board(preset: str) -> Board:
    """Construct and generate a board for the given preset key."""
    if preset == "balanced":
        board = FairBoard(max_attempts=100000)
        board.generate_fair_board()
        return board

    if preset == "competitive":
        board = FairBoard(max_attempts=100000)
        board.allow_desert_edge = False     # don't waste the central vertices
        board.w_spatial = 2.0               # strongly even out rich/poor regions
        board.fair_candidates = 400         # search a bit harder
        board.generate_fair_board()
        return board

    # Default: pure random.
    board = Board(allow_desert_edge=True, max_intersection_probability=13)
    board.generate_random_board()
    return board
