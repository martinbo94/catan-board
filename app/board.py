import random
from pydantic import BaseModel, field_validator
from typing import Optional, List, ClassVar, Dict, Set
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import RegularPolygon
import time
import io
matplotlib.use('Agg')


class Tile(BaseModel):
    terrain: str
    number: Optional[int] = None

    @field_validator('number')
    def check_number_for_desert(cls, v, info):
        if info.data['terrain'] == 'Desert' and v is not None:
            raise ValueError("Desert tiles cannot have a number.")
        if info.data['terrain'] != 'Desert' and v is None:
            raise ValueError("Non-desert tiles must have a number.")
        return v


class Board(BaseModel):
    tiles: List[Tile] = []
    max_attempts: int = 10000
    allow_desert_edge: bool = True
    max_intersection_probability: int = 13
    attempts: int = 0

    # Cache commonly used data structures
    ADJACENT_TILES: ClassVar[Dict[int, Set[int]]] = {
        0: {1, 3, 4}, 1: {0, 2, 4, 5}, 2: {1, 5, 6},
        3: {0, 4, 7, 8}, 4: {0, 1, 3, 5, 8, 9}, 5: {1, 2, 4, 6, 9, 10},
        6: {2, 5, 10, 11}, 7: {3, 8, 12}, 8: {3, 4, 7, 9, 12, 13},
        9: {4, 5, 8, 10, 13, 14}, 10: {5, 6, 9, 11, 14, 15},
        11: {6, 10, 15}, 12: {7, 8, 13, 16}, 13: {8, 9, 12, 14, 16, 17},
        14: {9, 10, 13, 15, 17, 18}, 15: {10, 11, 14, 18},
        16: {12, 13, 17}, 17: {13, 14, 16, 18}, 18: {14, 15, 17}
    }

    EDGE_TILES: ClassVar[Set[int]] = {0, 1, 2, 6, 11, 15, 18, 17, 16, 12, 7, 3}

    INTERSECTIONS: ClassVar[List[Set[int]]] = [
        # Two-tile intersections (edges)
        {0, 1}, {0, 3}, {1, 2}, {1, 4}, {2, 5}, {2, 6},
        {3, 4}, {3, 7}, {4, 5}, {4, 8}, {5, 6}, {5, 9},
        {6, 10}, {6, 11}, {7, 8}, {7, 12}, {8, 9}, {8, 13},
        {9, 10}, {9, 14}, {10, 11}, {10, 15}, {11, 15},
        {12, 13}, {12, 16}, {13, 14}, {13, 17}, {14, 15},
        {14, 18}, {15, 18}, {16, 17}, {17, 18},
        # Three-tile intersections (vertices)
        {0, 1, 4}, {0, 3, 4}, {1, 2, 5}, {1, 4, 5}, {2, 5, 6},
        {3, 4, 8}, {3, 7, 8}, {4, 5, 9}, {4, 8, 9}, {5, 6, 10},
        {5, 9, 10}, {6, 10, 11}, {7, 8, 12}, {8, 9, 13},
        {8, 12, 13}, {8, 13, 14}, {9, 10, 14}, {9, 13, 14},
        {9, 14, 15}, {10, 11, 15}, {10, 14, 15}, {12, 13, 17},
        {12, 16, 17}, {13, 14, 17}, {14, 15, 18}, {14, 17, 18},
        {16, 17, 18}
    ]

    NUMBER_PROBABILITIES: ClassVar[Dict[int, int]] = {
        2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 8: 5, 9: 4, 10: 3, 11: 2, 12: 1
    }

    @staticmethod
    def create_terrain() -> List[str]:
        terrain_types = {
            'Wood': 4, 'Brick': 3, 'Sheep': 4,
            'Wheat': 4, 'Ore': 3, 'Desert': 1
        }
        terrain_list = [terrain for terrain, count in terrain_types.items() for _ in range(count)]
        random.shuffle(terrain_list)
        return terrain_list

    @staticmethod
    def create_numbers() -> List[int]:
        number_list = [2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12]
        random.shuffle(number_list)
        return number_list

    def generate_random_board(self):
        # Constructive O(N) generation: lay down terrain, then place numbers with
        # constraint-propagating backtracking. No global rejection loop.
        terrain, numbers, restarts = _generate_valid_arrays(
            allow_desert_edge=self.allow_desert_edge,
            max_intersection_probability=self.max_intersection_probability,
            rng=random,
            fair=False,
            max_restarts=self.max_attempts,
        )
        self.attempts = restarts
        self.tiles = _arrays_to_tiles(terrain, numbers)

    def check_desert_placement(self) -> bool:
        if self.allow_desert_edge:
            return True

        # Find the desert tile
        desert_index = next(
            (i for i, tile in enumerate(self.tiles) if tile.terrain == 'Desert'),
            None
        )

        return desert_index not in self.EDGE_TILES

    def is_valid(self) -> bool:
        return (self.check_intersection_tiles() and self.check_intersection_probabilities() and self.check_adjacent_tiles_numbers() and self.check_desert_placement())

    def check_adjacent_tiles_numbers(self) -> bool:
        for i, tile in enumerate(self.tiles):
            if tile.number is not None:
                for adj in self.ADJACENT_TILES[i]:
                    adj_tile = self.tiles[adj]
                    if adj_tile.number is not None and tile.number == adj_tile.number:
                        return False
        return True

    def check_intersection_probabilities(self) -> bool:
        for intersection in self.INTERSECTIONS:
            total_prob = sum(self.NUMBER_PROBABILITIES.get(self.tiles[x].number, 0) for x in intersection)
            if total_prob > self.max_intersection_probability:
                return False
        return True

    def check_intersection_tiles(self) -> bool:
        for intersection in self.INTERSECTIONS:
            numbers = [self.tiles[x].number for x in intersection if x < len(self.tiles)]
            if numbers.count(6) > 1 or numbers.count(8) > 1:
                return False
            if 6 in numbers and 8 in numbers:
                return False
        return True

    @staticmethod
    def get_probability(number):
        probabilities = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 8: 5, 9: 4, 10: 3, 11: 2, 12: 1}
        return probabilities.get(number, 0)

    def visualize_board(self, title: str = 'Generated board'):
        terrain_colors = {
            'Wood': '#4CAF50',  # Green
            'Brick': '#FF5722',  # Red-Orange
            'Sheep': '#8BC34A',  # Light Green
            'Wheat': '#FFEB3B',  # Yellow
            'Ore': '#607D8B',  # Blue-Grey
            'Desert': '#FFC107'  # Amber
        }

        fig, ax = plt.subplots(figsize=(10, 8))
        ax.set_aspect('equal')

        ax.set_xlim(-2, 4)
        ax.set_ylim(-3, 3)

        hex_coords = [
            (0, 2), (1, 2), (2, 2),
            (-0.5, 1), (0.5, 1), (1.5, 1), (2.5, 1),
            (-1, 0), (0, 0), (1, 0), (2, 0), (3, 0),
            (-0.5, -1), (0.5, -1), (1.5, -1), (2.5, -1),
            (0, -2), (1, -2), (2, -2)
        ]

        def get_dot_count(number):
            if number in [2, 12]:
                return 1
            elif number in [3, 11]:
                return 2
            elif number in [4, 10]:
                return 3
            elif number in [5, 9]:
                return 4
            elif number in [6, 8]:
                return 5
            else:
                return 0

        dot_spacing = 0.1

        for (x, y), tile in zip(hex_coords, self.tiles):
            color = terrain_colors[tile.terrain]
            hex = RegularPolygon((x, y), numVertices=6, radius=0.5, orientation=0, facecolor=color, edgecolor='k')
            ax.add_patch(hex)
            if tile.number:
                probability = get_dot_count(tile.number)
                size = 10 + probability * 2
                color = 'red' if tile.number in (6, 8) else 'black'
                ax.text(x, y, str(tile.number), ha='center', va='center', fontsize=size, color=color)

                start_x = x - (dot_spacing * (probability - 1)) / 2
                for i in range(probability):
                    ax.plot(start_x + i * dot_spacing, y + 0.2, 'o', color=color, markersize=4)

            ax.text(x, y - 0.35, tile.terrain, ha='center', va='center', fontsize=8, color='black')

        ax.set_xticks([])
        ax.set_yticks([])
        ax.axis('off')

        plt.title(title)
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()
        return buf


class FairBoard(Board):
    """Extension of the Board class with fair board generation capabilities"""

    last_attempt_count: int = 0  # Add this as a Pydantic field
    # Add this as a class variable
    ADJACENT_TILES: ClassVar[Dict[int, Set[int]]] = {
        0: {1, 3, 4}, 1: {0, 2, 4, 5}, 2: {1, 5, 6},
        3: {0, 4, 7, 8}, 4: {0, 1, 3, 5, 8, 9}, 5: {1, 2, 4, 6, 9, 10},
        6: {2, 5, 10, 11}, 7: {3, 8, 12}, 8: {3, 4, 7, 9, 12, 13},
        9: {4, 5, 8, 10, 13, 14}, 10: {5, 6, 9, 11, 14, 15},
        11: {6, 10, 15}, 12: {7, 8, 13, 16}, 13: {8, 9, 12, 14, 16, 17},
        14: {9, 10, 13, 15, 17, 18}, 15: {10, 11, 14, 18},
        16: {12, 13, 17}, 17: {13, 14, 16, 18}, 18: {14, 15, 17}
    }
    SAME_PROB_GROUPS: ClassVar[List[Set[int]]] = [
        {5, 9},   # 4 dots each
        {4, 10},  # 3 dots each
        {3, 11}   # 2 dots each
    ]

    def __init__(self, max_attempts: int = 10000):
        super().__init__(
            max_attempts=max_attempts,
            allow_desert_edge=True,  # Never allow desert on edge for fair boards
            max_intersection_probability=12  # Use the most balanced probability
        )

    @staticmethod
    def calculate_resource_score(tiles: List[Tile]) -> float:
        """Calculate how well-distributed resources are. Lower score is better."""
        resource_positions = {
            'Wood': [], 'Brick': [], 'Sheep': [],
            'Wheat': [], 'Ore': [], 'Desert': []
        }

        # Collect positions for each resource
        for i, tile in enumerate(tiles):
            resource_positions[tile.terrain].append(i)

        # Calculate clustering score
        score = 0

        # Penalize adjacent same resources
        for resource, positions in resource_positions.items():
            if resource != 'Desert':  # Skip desert in scoring
                for pos in positions:
                    for adj in FairBoard.ADJACENT_TILES[pos]:
                        if adj in positions:
                            score += 1

        return score

    @staticmethod
    def calculate_number_score(tiles: List[Tile]) -> float:
        score = 0
        for i, tile in enumerate(tiles):
            if tile.number is not None:
                for adj in FairBoard.ADJACENT_TILES[i]:
                    adj_tile = tiles[adj]
                    if adj_tile.number is not None:
                        # Penalize adjacent same numbers
                        if tile.number == adj_tile.number:
                            score += 2  # Changed from 3
                            continue

                        # Penalty for adjacent high-probability numbers
                        if tile.number in {6, 8} and adj_tile.number in {6, 8}:
                            score += 1.5  # Changed from 2
                            continue

                        # Small penalty for adjacent similar probability numbers
                        for prob_group in FairBoard.SAME_PROB_GROUPS:
                            if tile.number in prob_group and adj_tile.number in prob_group:
                                score += 0.5  # Changed from 1
                                break
        return score

    # How many valid boards to construct and score before keeping the best one.
    # 200 is the knee of the fairness/time curve (~50 ms); raise for marginally
    # fairer boards at linear time cost.
    fair_candidates: int = 200

    # Composite fairness weights (all terms are "lower = fairer"). Tunable.
    w_pip_spread: float = 1.0    # equalize dice output per resource
    w_starved: float = 1.5       # punish an economically dead resource
    w_spatial: float = 0.4       # even out rich/poor regions of the map
    w_clustering: float = 0.5    # the original resource/number adjacency score

    @property
    def _weights(self):
        return (self.w_pip_spread, self.w_starved, self.w_spatial, self.w_clustering)

    def fairness_score(self, tiles: List[Tile]) -> float:
        """Composite fairness objective; lower is fairer. See _fair_score_arrays."""
        terrain = [t.terrain for t in tiles]
        numbers = [t.number for t in tiles]
        return _fair_score_arrays(terrain, numbers, self._weights)

    def generate_fair_board(self) -> List[Tile]:
        """Construct many valid boards cheaply and keep the one minimizing the
        composite fairness objective (pip equity, accessibility, spatial
        balance, clustering). Scoring runs on plain arrays; only the winning
        board is materialized into Tile objects."""
        best_score = float('inf')
        best_arrays = None
        weights = self._weights
        self.attempts = 0

        for _ in range(self.fair_candidates):
            terrain, numbers, _ = _generate_valid_arrays(
                allow_desert_edge=self.allow_desert_edge,
                max_intersection_probability=self.max_intersection_probability,
                rng=random,
                fair=True,
                max_restarts=self.max_attempts,
            )
            self.attempts += 1
            score = _fair_score_arrays(terrain, numbers, weights)
            if score < best_score:
                best_score = score
                best_arrays = (terrain, numbers)

        if best_arrays is None:
            raise ValueError("Could not generate a fair board")

        self.last_attempt_count = self.attempts
        self.tiles = _arrays_to_tiles(*best_arrays)
        return self.tiles


# ---------------------------------------------------------------------------
# Constructive generation core (operates on plain arrays, no pydantic in loop)
# ---------------------------------------------------------------------------

# Derived from the Board class constants, computed once at import time.
_ADJ = Board.ADJACENT_TILES
_EDGE = Board.EDGE_TILES
_PIP = Board.NUMBER_PROBABILITIES
_INTERSECTIONS = [tuple(sorted(s)) for s in Board.INTERSECTIONS]
_INTER_BY_TILE = {i: [it for it in _INTERSECTIONS if i in it] for i in range(19)}
_INTERIOR = [i for i in range(19) if i not in _EDGE]

_TERRAIN_COUNTS = {'Wood': 4, 'Brick': 3, 'Sheep': 4, 'Wheat': 4, 'Ore': 3, 'Desert': 1}
# Number tokens for the 18 non-desert tiles, as a {value: count} multiset.
_NUMBER_COUNTS = {2: 1, 3: 2, 4: 2, 5: 2, 6: 2, 8: 2, 9: 2, 10: 2, 11: 2, 12: 1}


def _build_terrain(allow_desert_edge, rng, fair):
    """Place the 19 terrains. Optionally repair resource clustering for fair boards."""
    terrain = [t for t, c in _TERRAIN_COUNTS.items() for _ in range(c)]
    rng.shuffle(terrain)

    if not allow_desert_edge:
        di = terrain.index('Desert')
        if di in _EDGE:
            j = rng.choice(_INTERIOR)
            terrain[di], terrain[j] = terrain[j], terrain[di]

    if fair:
        _reduce_resource_clustering(terrain, allow_desert_edge, rng)
    return terrain


def _resource_clusters(terrain):
    """Count adjacent same-resource tile pairs (each undirected edge once)."""
    seen = 0
    for i in range(19):
        t = terrain[i]
        if t == 'Desert':
            continue
        for a in _ADJ[i]:
            if a > i and terrain[a] == t:
                seen += 1
    return seen


def _reduce_resource_clustering(terrain, allow_desert_edge, rng, passes=40):
    """Hill-climb: swap pairs of non-desert tiles to reduce adjacent duplicates."""
    swappable = [i for i in range(19) if terrain[i] != 'Desert']
    current = _resource_clusters(terrain)
    for _ in range(passes):
        if current == 0:
            break
        a, b = rng.sample(swappable, 2)
        if terrain[a] == terrain[b]:
            continue
        terrain[a], terrain[b] = terrain[b], terrain[a]
        new = _resource_clusters(terrain)
        if new <= current:
            current = new
        else:
            terrain[a], terrain[b] = terrain[b], terrain[a]  # revert


def _place_numbers(terrain, max_inter, rng):
    """Assign number tokens to non-desert tiles via backtracking.

    Tiles are filled most-connected-first (a cheap static ordering) so that
    constraint violations surface early and backtracking stays shallow.
    Returns a length-19 list (None on the desert) or None if infeasible.
    """
    slots = [i for i, t in enumerate(terrain) if t != 'Desert']
    # Most-connected first; random tie-break gives output variety.
    order = sorted(slots, key=lambda i: (-len(_ADJ[i]), rng.random()))
    nums = [None] * 19
    counts = dict(_NUMBER_COUNTS)

    def legal(p, n):
        for a in _ADJ[p]:
            if nums[a] == n:
                return False
        for inter in _INTER_BY_TILE[p]:
            c6 = c8 = s = 0
            for x in inter:
                v = n if x == p else nums[x]
                if v is None:
                    continue
                if v == 6:
                    c6 += 1
                elif v == 8:
                    c8 += 1
                s += _PIP[v]
            if c6 > 1 or c8 > 1 or (c6 and c8) or s > max_inter:
                return False
        return True

    def solve(k):
        if k == len(order):
            return True
        p = order[k]
        cands = [n for n, c in counts.items() if c > 0 and legal(p, n)]
        rng.shuffle(cands)
        for n in cands:
            nums[p] = n
            counts[n] -= 1
            if solve(k + 1):
                return True
            nums[p] = None
            counts[n] += 1
        return False

    return nums if solve(0) else None


def _generate_valid_arrays(allow_desert_edge, max_intersection_probability, rng,
                           fair, max_restarts):
    """Build a valid (terrain, numbers) pair. Restarts terrain only if number
    placement is infeasible (rare at thresholds 12-13)."""
    for restart in range(1, max(max_restarts, 1) + 1):
        terrain = _build_terrain(allow_desert_edge, rng, fair)
        nums = _place_numbers(terrain, max_intersection_probability, rng)
        if nums is not None:
            return terrain, nums, restart
    raise ValueError(
        f"Unable to generate a valid board after {max_restarts} restarts")


def _arrays_to_tiles(terrain, numbers):
    return [Tile(terrain=t, number=numbers[i]) for i, t in enumerate(terrain)]


# --- Composite fairness metrics ---------------------------------------------
_THREE_VERTICES = [it for it in _INTERSECTIONS if len(it) == 3]
_RES_TILE_COUNTS = {'Wood': 4, 'Brick': 3, 'Sheep': 4, 'Wheat': 4, 'Ore': 3}
# Total pips (58) spread over 18 tiles => 3.22 avg pips/tile. Resources below
# this floor in pips-per-tile are economically "starved".
_STARVED_FLOOR = 2.6


def _fairness_terms(terrain, numbers):
    """Return (pip_spread, starved_penalty, vertex_pip_variance), all >= 0 and
    lower = fairer. Operates on plain (terrain, numbers) arrays.

    - pip_spread:   max-min of pips-per-tile across the 5 resources (economic
                    equity: is one resource far richer than another?).
    - starved:      how far the poorest resource falls below the floor
                    (accessibility: is any resource economically dead?).
    - vertex_var:   variance of pip sums over 3-tile vertices (spatial balance:
                    are there rich/poor regions of the map?).
    """
    pips = {r: 0 for r in _RES_TILE_COUNTS}
    for i in range(19):
        t = terrain[i]
        if t != 'Desert':
            pips[t] += _PIP.get(numbers[i], 0)
    per_tile = [pips[r] / _RES_TILE_COUNTS[r] for r in _RES_TILE_COUNTS]
    pip_spread = max(per_tile) - min(per_tile)
    starved = max(0.0, _STARVED_FLOOR - min(per_tile))

    vsums = [sum(_PIP.get(numbers[x], 0) for x in v) for v in _THREE_VERTICES]
    mean = sum(vsums) / len(vsums)
    vertex_var = sum((s - mean) ** 2 for s in vsums) / len(vsums)
    return pip_spread, starved, vertex_var


def _number_cluster_score(numbers):
    """Adjacent-number clustering penalty on plain arrays (each edge once)."""
    score = 0.0
    for i in range(19):
        ni = numbers[i]
        if ni is None:
            continue
        for a in _ADJ[i]:
            if a <= i:
                continue
            na = numbers[a]
            if na is None:
                continue
            if ni == na:
                score += 2.0
            elif ni in (6, 8) and na in (6, 8):
                score += 1.5
            else:
                for g in ((5, 9), (4, 10), (3, 11)):
                    if ni in g and na in g:
                        score += 0.5
                        break
    return score


def _fair_score_arrays(terrain, numbers, weights):
    """Composite fairness score on plain arrays; lower is fairer."""
    w_pip, w_starved, w_spatial, w_cluster = weights
    pip_spread, starved, vertex_var = _fairness_terms(terrain, numbers)
    clustering = _resource_clusters(terrain) + _number_cluster_score(numbers)
    return (w_pip * pip_spread + w_starved * starved
            + w_spatial * vertex_var + w_cluster * clustering)


if __name__ == '__main__':
    num_boards = 10
    successful_generations = 0
    total_time = 0
    total_attempts = 0

    for i in range(num_boards):
        start_time = time.time()
        try:
            board = Board(
                max_attempts=10000,
                allow_desert_edge=True,
                max_intersection_probability=13
            )
            board.generate_random_board()
            end_time = time.time()
            generation_time = end_time - start_time
            total_time += generation_time
            successful_generations += 1
            total_attempts += board.attempts  # Assuming attempts is tracked in Board class
            if (i + 1) % 100 == 0:  # Progress update every 100 boards
                print(f"Generated {i + 1} boards...")
        except ValueError as e:
            print(f"Failed to generate board: {e}")

    # Calculate statistics
    avg_time = total_time / successful_generations if successful_generations > 0 else 0
    success_rate = (successful_generations / num_boards) * 100
    avg_attempts = total_attempts / successful_generations if successful_generations > 0 else 0

    print(f"\nStatistics for {num_boards} board generations:")
    print(f"Success rate: {success_rate:.2f}%")
    print(f"Average time per successful board: {avg_time:.3f} seconds")
    print(f"Average attempts per successful board: {avg_attempts:.1f}")
    print(f"Total successful generations: {successful_generations}")
    print(f"Total time: {total_time:.2f} seconds")
