# Catan board generator

Generates balanced boards for the base game of *Catan* (19 hexes, standard
resource and number-token counts) and renders them as PNG images. A *fair*
mode searches for boards where no resource, region or seat is clearly better
than the others. An optional Slack bot (`/catan`) serves the boards to a
workspace.

> **Unofficial fan project.** Not affiliated with, endorsed by or sponsored by
> CATAN GmbH, Catan Studio or KOSMOS. "Catan" is a trademark of CATAN GmbH and
> is used here only to describe what the tool is for. The repository contains no
> official artwork or logos; boards are drawn with plain coloured hexagons.

![A balanced board generated with `--seed 7`](docs/example-board.png)

## Run it locally

Needs Python 3.12. No cloud account or Slack app required.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python generate_board.py                                   # balanced board -> board.png
python generate_board.py --style random --seed 7 --out random.png
python generate_board.py --style competitive --scores      # also print fairness metrics
```

| Style         | What it does                                                         | Time (median) |
|---------------|----------------------------------------------------------------------|---------------|
| `random`      | Any board that satisfies the hard rules below                        | < 1 ms        |
| `balanced`    | Best of 200 valid boards by the fairness score                       | ~50 ms        |
| `competitive` | Best of 400, desert kept off the coast, extra weight on spatial balance | ~100 ms    |

Run the tests with `pip install -r requirements-dev.txt && pytest`.

## How the generator works

### Hard rules (every board)

The 19 tiles are indexed row by row, and the code keeps the adjacency list and
all 2- and 3-tile intersections (the points where settlements go) as constants.
Every generated board satisfies:

- no two adjacent tiles share a number;
- no intersection touches two red numbers (two 6s, two 8s, or a 6 and an 8);
- the pip total at any intersection (the dots under a number: 6/8 = 5, 5/9 = 4,
  …, 2/12 = 1) stays at or below a threshold (12 for fair boards, 13 for random);
- optionally, the desert is not on the coast.

### Constructive generation instead of rejection sampling

The first version shuffled the whole board and threw it away if any rule failed,
up to 100,000 times. With tight thresholds most shuffles fail, so generation
was slow and could give up.

The current generator builds a valid board directly:

1. **Terrain.** Shuffle the 19 terrains. If the desert must be inland and
   landed on the coast, swap it with a random inland tile. For fair boards, a
   short hill-climb swaps pairs of tiles while that lowers the number of
   adjacent same-resource pairs.
2. **Numbers.** Place the 18 tokens by backtracking. Tiles are filled
   most-connected first, so a conflict shows up after a few placements rather
   than at the end. A token is only tried on a tile if it breaks no rule
   given the tokens already placed. Candidate order is shuffled, so the output
   is still random.
3. If no placement exists for that terrain (in 2,000 test runs at threshold 12
   this never happened), start over with new terrain.

Each board costs one pass over the tiles plus a little backtracking, which in
practice stays shallow. A random board takes about 0.15 ms.

### Fairness score (balanced and competitive)

Because one valid board is cheap, the fair modes generate many and keep the one
with the lowest composite score (lower is fairer):

| Term              | Measures                                                                 | Weight |
|-------------------|--------------------------------------------------------------------------|--------|
| Pip spread        | Max − min of average pips per tile across the five resources: is one resource much richer? | 1.0 |
| Starved resource  | How far the poorest resource falls below 2.6 pips per tile: is any resource nearly useless? | 1.5 |
| Vertex variance   | Variance of pip totals over all 3-tile intersections: are there rich and poor regions? | 0.4 (2.0 in competitive) |
| Clustering        | Adjacent same-resource tiles, plus adjacent equal or similar-probability numbers | 0.5 |

The weights are attributes on `FairBoard` and can be overridden per request
through the HTTP API. Over 20 boards, the fair boards average well under half
the random boards' score (`tests/test_board.py` checks that they stay below 60%).

## Optional: Slack bot on Cloud Run

`main.py` is a Flask app with two routes:

- `POST /slack/events`: the `/catan` slash command opens a modal where you pick
  a style; the bot renders the board, uploads it to a Cloud Storage bucket and
  sends you the link in a DM.
- `POST /api/generate`: returns `{"image_url": ...}` for a JSON body like
  `{"board_type": "fair"}`. Requires an `X-API-Key` header.

To run it yourself:

1. Create a Slack app with a `/catan` slash command and interactivity pointed
   at `https://<your-service>/slack/events`, and the `commands` and
   `chat:write` scopes.
2. Copy `.env.example` to `.env` and fill it in. Secrets can be set directly in
   the environment, or stored in Google Secret Manager under the same names
   (then set `GCP_PROJECT_ID`).
3. Install the bot dependencies with `pip install -r requirements-bot.txt`,
   then run `python main.py` locally (for example behind `ngrok`), or deploy to
   Cloud Run with `./deploy.sh`. The script reads the project, bucket and
   service account from `.env`.

Uploaded images are made public-read so Slack can unfurl them.

## Project layout

```
app/board.py        Board + FairBoard: rules, constructive generator, fairness score, rendering
app/presets.py      The random / balanced / competitive presets
app/slack.py        Slack command and modal handlers
app/storage.py      Cloud Storage upload
generate_board.py   Local CLI
main.py             Flask app for the Slack bot and HTTP API
tests/              pytest suite (run in GitHub Actions)
```

## License

[MIT](LICENSE)
