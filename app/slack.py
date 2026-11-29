from app.presets import PRESETS, build_board
from app.storage import StorageClient
import uuid
import logging


def _preset_option(key: str):
    p = PRESETS[key]
    return {
        "text": {"type": "plain_text", "text": p["label"]},
        "value": key,
        "description": {"type": "plain_text", "text": p["description"]},
    }


def register_handlers(app):
    @app.command("/catan")
    def handle_catan_command(ack, body, client):
        ack()

        client.views_open(
            trigger_id=body["trigger_id"],
            view={
                "type": "modal",
                "callback_id": "catan_config_modal",
                "title": {"type": "plain_text", "text": "Catan Board Generator"},
                "submit": {"type": "plain_text", "text": "Generate"},
                "blocks": [
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": "Pick a board style:"},
                    },
                    {
                        "type": "input",
                        "block_id": "board_style",
                        "element": {
                            "type": "radio_buttons",
                            "action_id": "board_style_input",
                            "options": [_preset_option(k) for k in PRESETS],
                            "initial_option": _preset_option("balanced"),
                        },
                        "label": {"type": "plain_text", "text": "Board style"},
                    },
                ],
            },
        )

    @app.view("catan_config_modal")
    def handle_config_submission(ack, body, client, view):
        # Acknowledge immediately (Slack requires a response within 3s), then do
        # the slow work of generating, rendering and uploading the board.
        ack()
        user_id = body["user"]["id"]

        try:
            preset = view["state"]["values"]["board_style"]["board_style_input"]["selected_option"]["value"]
            board = build_board(preset)

            image_buffer = board.visualize_board()
            filename = f"catan/boards/{uuid.uuid4()}.png"
            storage_client = StorageClient()
            public_url = storage_client.upload_from_memory(image_buffer, filename)

            label = PRESETS.get(preset, PRESETS["random"])["label"]
            client.chat_postMessage(
                channel=user_id,
                text=f"Here's your {label} Catan board!\n\n<{public_url}|View Board>",
                unfurl_links=True,
                unfurl_media=True,
            )
        except Exception as e:
            logging.error(f"Failed to generate board: {str(e)}")
            client.chat_postMessage(
                channel=user_id,
                text=f"Sorry, there was an error generating your board: {str(e)}",
            )
