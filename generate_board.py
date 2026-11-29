"""Generate a board locally and save it as a PNG. No cloud services needed.

    python generate_board.py                        # balanced board -> board.png
    python generate_board.py --style random --seed 7 --out random.png
    python generate_board.py --style competitive --scores
"""
import argparse
import random
import time

from app.board import FairBoard, _fairness_terms
from app.presets import PRESETS, build_board


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--style", choices=PRESETS, default="balanced",
                        help="board style (default: balanced)")
    parser.add_argument("--seed", type=int, help="random seed for a reproducible board")
    parser.add_argument("--out", default="board.png", help="output PNG path (default: board.png)")
    parser.add_argument("--scores", action="store_true", help="print the fairness metrics")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    start = time.perf_counter()
    board = build_board(args.style)
    elapsed_ms = (time.perf_counter() - start) * 1000

    title = f"{args.style.capitalize()} board" + (f" (seed {args.seed})" if args.seed is not None else "")
    with open(args.out, "wb") as f:
        f.write(board.visualize_board(title=title).getvalue())
    print(f"Generated {args.style} board in {elapsed_ms:.0f} ms -> {args.out}")

    if args.scores:
        terrain = [t.terrain for t in board.tiles]
        numbers = [t.number for t in board.tiles]
        pip_spread, starved, vertex_var = _fairness_terms(terrain, numbers)
        print(f"  pip spread per resource:  {pip_spread:.2f}  (lower = more even economy)")
        print(f"  starved-resource penalty: {starved:.2f}  (0 = every resource is viable)")
        print(f"  vertex pip variance:      {vertex_var:.2f}  (lower = no rich/poor regions)")
        print(f"  composite fairness score: {FairBoard().fairness_score(board.tiles):.2f}")


if __name__ == "__main__":
    main()
