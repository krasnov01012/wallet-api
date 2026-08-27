from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class OperationType(str, Enum):
    Deposit = "DEPOSIT"
    WITHDRAW = "WITHDRAW"


class WalletOperation(BaseModel):
    operation_type: OperationType
    amount: int=Field(gt=0)


class WalletResponse(BaseModel):
    wallet_uuid: UUID
    balance: int