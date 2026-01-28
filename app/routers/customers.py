from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..database import get_db
from ..models import Customer, Contract, Payment, Lot
from ..schemas import CustomerDetail, ContractSummary

router = APIRouter(
    prefix="/customers",
    tags=["customers"]
)

@router.get("/", response_model=list[CustomerDetail])
def list_customers(skip: int = 0, limit: int = 20, db: Session = Depends(get_db)):
    """ List customers with their current active contract status """
    customers = db.query(Customer).offset(skip).limit(limit).all()
    results = []
    
    for cust in customers:
        results.append(compile_customer_detail(cust, db))
        
    return results

@router.get("/{customer_id}", response_model=CustomerDetail)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    """ Get specific customer details and finance summary """
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    return compile_customer_detail(customer, db)

def compile_customer_detail(customer: Customer, db: Session) -> CustomerDetail:
    # Find active contract
    contract = db.query(Contract).filter(
        Contract.customer_id == customer.id,
        Contract.status == "active"
    ).first()
    
    contract_summary = None
    if contract:
        # Calculate Equity (Total Paid) - MATCHING SWITCH LOGIC
        total_paid_cents = db.query(func.sum(Payment.amount_cents)).filter(
            Payment.contract_id == contract.id,
            Payment.status == "completed"
        ).scalar() or 0
        
        # Count Failed Payments
        failed_count = db.query(func.count(Payment.id)).filter(
            Payment.contract_id == contract.id,
            Payment.status == "failed"
        ).scalar() or 0
        
        # Get Lot Name
        lot = db.query(Lot).filter(Lot.id == contract.lot_id).first()
        
        contract_summary = ContractSummary(
            id=contract.id,
            lot_name=lot.name if lot else "Unknown",
            lot_price=contract.original_price_cents / 100.0,
            financed_amount=contract.financed_amount_cents / 100.0,
            monthly_payment=contract.monthly_payment_cents / 100.0,
            total_paid=total_paid_cents / 100.0,
            failed_payments_count=failed_count,
            status=contract.status
        )
        
    return CustomerDetail(
        id=customer.id,
        name=f"{customer.first_name} {customer.last_name}",
        email=customer.email,
        authorize_profile_id=customer.authorize_profile_id,
        active_contract=contract_summary
    )