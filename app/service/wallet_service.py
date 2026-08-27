from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.wallet import Wallet
from app.schemas.wallet import OperationType


class InsufficientFundsError(Exception):
    pass


async def get_wallet(
    session: AsyncSession,
    wallet_uuid: UUID,
) -> Wallet | None:
    return await session.get(Wallet, wallet_uuid)


async def perform_operation(
    session: AsyncSession,
    wallet_uuid: UUID,
    operation_type: OperationType,
    amount: int,
) -> Wallet | None:
    async with session.begin():
        statement = (
            select(Wallet)
            .where(Wallet.id == wallet_uuid)
            .with_for_update()
        )

        result = await session.execute(statement)
        wallet = result.scalar_one_or_none()

        if wallet is None:
            return None

        if operation_type == OperationType.WITHDRAW:
            if wallet.balance < amount:
                raise InsufficientFundsError

            wallet.balance -= amount
        else:
            wallet.balance += amount

    return wallet