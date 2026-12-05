import os
import requests

def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("Telegram not configured; alert printed to console instead.")
        print(text)
        return

    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        },
        timeout=20,
    )

    if not response.ok:
        print(f"Telegram API error: {response.status_code}")
        print(f"Telegram response: {response.text}")
        response.raise_for_status()