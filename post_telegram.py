import requests
import os
import random
from dotenv import load_dotenv

load_dotenv()




def send_telegram_message(message, chat_id=os.getenv("CHATID")):
    """
    Sends a message to Telegram.
    
    Args:
        message (str): The text message to send.
        chat_id (str, optional): Telegram chat ID. If None, uses TELEGRAM_CHAT_ID env variable.
    """
    token = os.getenv("TELETOKEN")


    url = f"https://api.telegram.org/bot{token}/sendMessage" 

    if chat_id is None:
        chat_id = os.getenv("TELEGRAM_CHAT_ID")
        if not chat_id:
            raise ValueError("TELEGRAM_CHAT_ID not set in environment variables")

    # Handle threaded chats like "123456789_10"
    body = {}
    if "_" in chat_id:
        ids = chat_id.split("_")
        body = {
            "chat_id": ids[0],
            "message_thread_id": ids[1],
            "text": message
        }
    else:
        body = {
            "chat_id": chat_id,
            "text": message
        }

    response = requests.post(url, data=body)
    return response.text