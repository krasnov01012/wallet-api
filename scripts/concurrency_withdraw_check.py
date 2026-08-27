import asyncio

import httpx

WALLET_UUID = "11111111-1111-1111-1111-111111111111"
BASE_URL = "http://127.0.0.1:8000"


async def withdraw(client: httpx.AsyncClient, amount: int) -> None:
    response = await client.post(
        f"{BASE_URL}/api/v1/wallets/{WALLET_UUID}/operation",
        json={
            "operation_type": "WITHDRAW",
            "amount": amount,
        },
    )

    print(
        f"WITHDRAW {amount}: "
        f"status={response.status_code}, "
        f"body={response.json()}"
    )


async def main() -> None:
    async with httpx.AsyncClient() as client:
        await asyncio.gather(
            withdraw(client, 800),
            withdraw(client, 800),
        )

        response = await client.get(
            f"{BASE_URL}/api/v1/wallets/{WALLET_UUID}"
        )

        print("Final balance:", response.json())


asyncio.run(main())