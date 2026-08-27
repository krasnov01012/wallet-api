import asyncio
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.wallet import Wallet

TEST_WALLET_UUID = UUID("11111111-1111-1111-1111-111111111111")


@pytest.mark.asyncio
async def test_get_wallet(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/wallets/{TEST_WALLET_UUID}"
    )

    assert response.status_code == 200
    assert response.json() == {
        "wallet_uuid": str(TEST_WALLET_UUID),
        "balance": 1000,
    }


@pytest.mark.asyncio
async def test_deposit(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
        json={
            "operation_type": "DEPOSIT",
            "amount": 500,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "wallet_uuid": str(TEST_WALLET_UUID),
        "balance": 1500,
    }


@pytest.mark.asyncio
async def test_withdraw(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
        json={
            "operation_type": "WITHDRAW",
            "amount": 300,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "wallet_uuid": str(TEST_WALLET_UUID),
        "balance": 700,
    }


@pytest.mark.asyncio
async def test_withdraw_insufficient_funds(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
        json={
            "operation_type": "WITHDRAW",
            "amount": 1500,
        },
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Insufficient funds",
    }


@pytest.mark.asyncio
async def test_wallet_not_found(
    client: AsyncClient,
) -> None:
    unknown_wallet_uuid = UUID(
        "22222222-2222-2222-2222-222222222222"
    )

    response = await client.get(
        f"/api/v1/wallets/{unknown_wallet_uuid}"
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Wallet not found",
    }


@pytest.mark.asyncio
async def test_negative_amount(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
        json={
            "operation_type": "DEPOSIT",
            "amount": -100,
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_operation_type(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
        json={
            "operation_type": "INVALID",
            "amount": 100,
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_concurrent_withdraw(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    wallet = Wallet(
        id=TEST_WALLET_UUID,
        balance=1000,
    )

    db_session.add(wallet)
    await db_session.commit()

    async def withdraw():
        return await client.post(
            f"/api/v1/wallets/{TEST_WALLET_UUID}/operation",
            json={
                "operation_type": "WITHDRAW",
                "amount": 800,
            },
        )

    first_response, second_response = await asyncio.gather(
        withdraw(),
        withdraw(),
    )

    status_codes = sorted(
        [
            first_response.status_code,
            second_response.status_code,
        ]
    )

    assert status_codes == [200,409]

    response = await client.get(
        f"/api/v1/wallets/{TEST_WALLET_UUID}"
    )

    assert response.status_code == 200
    assert response.json()["balance"] == 200