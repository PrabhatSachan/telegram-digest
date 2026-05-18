# Run this once to generate your Telegram session string.
# Usage: python generate_session.py

import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

API_ID = 38634956
API_HASH = "d7a45b61e09305cd5b42f57366fceb1b"


async def main():
    async with TelegramClient(StringSession(), API_ID, API_HASH) as client:
        session_string = client.session.save()
        # Write directly to file — avoids any copy-paste / screenshot OCR corruption
        with open("session.txt", "w") as f:
            f.write(session_string)
        print("\nSession string saved to session.txt — do not share this file.")
        print(f"Length: {len(session_string)} characters")


if __name__ == "__main__":
    asyncio.run(main())
