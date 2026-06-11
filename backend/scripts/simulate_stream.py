import asyncio
import random
import json
import time
import sys
from pathlib import Path

# Add parent directory to path so we can import app
sys.path.insert(0, str(Path(__file__).parent.parent))

import httpx


async def main():
    data_file = "email-data-advanced.json"

    with open(data_file, "r", encoding="utf-8") as f:
        emails = json.load(f)

    print(f"Loaded {len(emails)} emails from {data_file}")
    print("Starting stream simulation...\n")

    async with httpx.AsyncClient() as client:
        for i, email in enumerate(emails, start=1):
            delay = random.uniform(0.5, 2.0)
            await asyncio.sleep(delay)

            try:
                resp = await client.post(
                    "http://localhost:8000/api/ingest",
                    json=email,
                    timeout=10.0,
                )
                print(
                    f"[{i:02d}/{len(emails)}] {email['message_id']:12s} | "
                    f"{email['thread_id']:30s} | "
                    f"HTTP {resp.status_code}"
                )
            except httpx.RequestError as exc:
                print(
                    f"[{i:02d}/{len(emails)}] {email['message_id']:12s} | "
                    f"{email['thread_id']:30s} | "
                    f"FAILED: {exc}"
                )

    print("\nStream simulation finished.")


if __name__ == "__main__":
    asyncio.run(main())
