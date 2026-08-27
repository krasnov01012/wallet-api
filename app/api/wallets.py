from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.schemas.wallet import WalletOperation, WalletResponse
from app.service.wallet_service import (
    InsufficientFundsError,
    get_wallet,
    perform_operation,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


router = APIRouter(
    prefix="/api/v1/wallets",
    tags=["wallets"],
)


@router.get(
    "/{wallet_uuid}",
    response_model=WalletResponse,
)
async def read_wallet(
    wallet_uuid: UUID,
    session: SessionDep
) -> WalletResponse:
    wallet = await get_wallet(session, wallet_uuid)

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found",
        )

    return WalletResponse(
        wallet_uuid=wallet.id,
        balance=wallet.balance,
    )


@router.post(
    "/{wallet_uuid}/operation",
    response_model=WalletResponse,
)
async def operate_wallet(
    wallet_uuid: UUID,
    operation: WalletOperation,
    session: SessionDep,
) -> WalletResponse:
    try:
        wallet = await perform_operation(
            session=session,
            wallet_uuid=wallet_uuid,
            operation_type=operation.operation_type,
            amount=operation.amount,
        )
    except InsufficientFundsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Insufficient funds",
        ) from exc

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found",
        )

    return WalletResponse(
        wallet_uuid=wallet.id,
        balance=wallet.balance,
    )