"""Slack bot + HTTP API for the board generator (optional cloud deployment).

The board generator itself lives in app/board.py and runs without any of this;
see generate_board.py for the local CLI.
"""
import hmac
import os
import uuid
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler

from app.board import Board, FairBoard
from app.slack import register_handlers
from app.storage import StorageClient

load_dotenv()


def get_secret(secret_id):
    """Read a secret from the environment, falling back to Google Secret Manager.

    Set the secret directly as an environment variable (e.g. in .env for local
    development), or set GCP_PROJECT_ID to read it from Secret Manager in that
    project.
    """
    value = os.environ.get(secret_id)
    if value:
        return value

    project_id = os.environ.get("GCP_PROJECT_ID")
    if not project_id:
        raise RuntimeError(
            f"{secret_id} is not set. Set it as an environment variable, or set "
            "GCP_PROJECT_ID to read it from Google Secret Manager.")

    from google.cloud import secretmanager
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")


flask_app = Flask(__name__)
slack_app = App(
    token=get_secret("CATAN_SLACK_BOT_TOKEN"),
    signing_secret=get_secret("CATAN_SLACK_BOT_SIGNING_SECRET")
)
handler = SlackRequestHandler(slack_app)
API_KEY = get_secret("CATAN_API_KEY")

# Register all Slack handlers
register_handlers(slack_app)


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-Key")
        if not key or not hmac.compare_digest(key, API_KEY):
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    return handler.handle(request)


@flask_app.route("/api/generate", methods=["POST"])
@require_api_key
def api_generate():
    data = request.get_json(silent=True) or {}
    board_type = data.get("board_type", "random")
    allow_desert_edge = data.get("allow_desert_edge", False)
    max_intersection = data.get("max_intersection", 13)

    # Optional fairness tuning for "fair" boards (cast defensively).
    FAIR_OVERRIDES = {
        "w_pip_spread": float, "w_starved": float, "w_spatial": float,
        "w_clustering": float, "fair_candidates": int,
        "max_intersection_probability": int,
    }

    try:
        if board_type == "fair":
            board = FairBoard(max_attempts=100000)
            if "allow_desert_edge" in data:
                board.allow_desert_edge = bool(data["allow_desert_edge"])
            for key, cast in FAIR_OVERRIDES.items():
                if key in data:
                    setattr(board, key, cast(data[key]))
            board.generate_fair_board()
        else:
            board = Board(
                max_attempts=100000,
                allow_desert_edge=allow_desert_edge,
                max_intersection_probability=int(max_intersection),
            )
            board.generate_random_board()

        image_buffer = board.visualize_board()
        filename = f"catan/boards/{uuid.uuid4()}.png"
        storage_client = StorageClient()
        public_url = storage_client.upload_from_memory(image_buffer, filename)
        return jsonify({"image_url": public_url})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    flask_app.run(host="0.0.0.0", port=port)
