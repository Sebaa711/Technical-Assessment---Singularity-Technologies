from pydantic import BaseModel
from typing import Optional
from datetime import date

class ContractSwitchRequest(BaseModel):
    customer_id: int
    new_lot_id: int
    payment_profile_id: str
    previous_subscription_id: Optional[str] = None

class ContractSwitchResponse(BaseModel):
    previous_contract_id: int
    new_contract_id: int
    previous_lot_price: float
    new_lot_price: float
    equity_transferred: float
    new_balance: float
    new_monthly_payment: float
    remaining_term_months: int
    message: str

class LotBase(BaseModel):
    id: int
    name: str
    price_cents: int
    status: str

    class Config:
        from_attributes = True

class ContractSummary(BaseModel):
    id: int
    lot_name: str
    lot_price: float
    financed_amount: float
    monthly_payment: float
    total_paid: float
    failed_payments_count: int
    status: str

class CustomerDetail(BaseModel):
    id: int
    name: str
    email: str
    authorize_profile_id: Optional[str]
    active_contract: Optional[ContractSummary]

    class Config:
        from_attributes = True

class CustomerBase(BaseModel):
    id: int
    first_name: str
    last_name: str
    authorize_profile_id: Optional[str]

    class Config:
        from_attributes = True
