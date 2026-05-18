# One-time setup — generates session string and writes it directly into .env.
# Run: python setup.py

import asyncio
import os
import re
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

API_ID = 38634956
API_HASH = "d7a45b61e09305cd5b42f57366fceb1b"
ENV_FILE = Path(__file__).parent / ".env"


async def main():
    print("Connecting to Telegram...")
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()

    if not await client.is_user_authorized():
        phone = input("Enter your phone number (with country code, e.g. +919876543210): ").strip()
        await client.send_code_request(phone)
        otp = input("Enter the OTP Telegram sent you: ").strip()
        await client.sign_in(phone, otp)

    session_string = client.session.save()
    await client.disconnect()

    print(f"\nSession generated. Length: {len(session_string)} chars.")

    # Read current .env, replace session line
    if ENV_FILE.exists():
        env_text = ENV_FILE.read_text(encoding="utf-8")
        if "TELEGRAM_SESSION_STRING=" in env_text:
            env_text = re.sub(
                r"TELEGRAM_SESSION_STRING=.*",
                f"TELEGRAM_SESSION_STRING={session_string}",
                env_text,
            )
        else:
            env_text += f"\nTELEGRAM_SESSION_STRING={session_string}\n"
        ENV_FILE.write_text(env_text, encoding="utf-8")
        print(".env updated with fresh session string.")
    else:
        print(f"WARNING: .env not found at {ENV_FILE}. Copy .env.example to .env first.")

    print("\nSetup complete. Run: python -m src.main")


if __name__ == "__main__":
    asyncio.run(main())
