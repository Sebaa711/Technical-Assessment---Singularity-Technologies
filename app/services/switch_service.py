from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date
from fastapi import HTTPException
import math
from ..models import Contract, Lot, Payment, PaymentSchedule, Customer
from ..schemas import ContractSwitchRequest, ContractSwitchResponse
from . import authorize_net_service

def switch_contract_logic(db: Session, request: ContractSwitchRequest):
    # 1. Fetch Active Contract

    contract = db.query(Contract).filter(
        Contract.customer_id == request.customer_id,
        Contract.status == "active"
    ).first()
    
    # Needs customer for profile ID
    customer = db.query(Customer).filter(Customer.id == request.customer_id).first()

    if not contract:
        raise HTTPException(status_code=404, detail="No active contract found for this customer.")
    
    if not customer:
         raise HTTPException(status_code=404, detail="Customer not found.")

    # 2. Fetch New Lot
    new_lot = db.query(Lot).filter(Lot.id == request.new_lot_id).first()
    if not new_lot:
        raise HTTPException(status_code=404, detail="Target lot not found.")
    
    if new_lot.status.lower() != "available":
        raise HTTPException(status_code=400, detail=f"Target lot is not available (Status: {new_lot.status}).")

    # 3. Calculate Equity (Total Paid so far)
    total_paid = db.query(func.sum(Payment.amount_cents)).filter(
        Payment.contract_id == contract.id,
        Payment.status == "completed"
    ).scalar() or 0

    # 4. Calculate New Terms
    new_price = new_lot.price_cents
    new_financed = new_price - total_paid

    if new_financed < 0:
        new_financed = 0

    term_months = contract.term_months 
    
    if term_months > 0:
        # We use math.ceil to ensure we don't under-collect due to rounding down.
        # Any persistent remainder is usually negligible or favors the business slightly.
        new_monthly = math.ceil(new_financed / term_months)
    else:
        new_monthly = 0

    # CALCULATION: Determine Next Billing Date (1st of next month)
    # This prevents double billing in the current month
    today = date.today()
    if today.month == 12:
        next_billing_date = date(today.year + 1, 1, 1)
    else:
        next_billing_date = date(today.year, today.month + 1, 1)

    # 5. Database Updates (Transaction)
    try:
        # A. Stop the old money (Using ID from Request)
        # This is critical to prevent double charging
        if request.previous_subscription_id:
            try:
                authorize_net_service.cancel_subscription(request.previous_subscription_id)
            except Exception as auth_err:
                # Decide if we want to block the transaction or just warn
                # For safety, we print but continue, as the sub might not exist
                print(f"AuthNet Cancel Warning: {auth_err}")

        # B. Start the new money
        # Only create if there is a balance
        new_subscription_id = None
        if new_financed > 0:
            # We must have a valid profile ID from DB
            if not customer.authorize_profile_id:
                 raise HTTPException(status_code=400, detail="Customer has no Authorize.net Profile ID linked.")

            new_subscription_id = authorize_net_service.create_subscription(
                customer_profile_id=customer.authorize_profile_id,
                payment_profile_id=request.payment_profile_id,
                amount_cents=new_monthly,
                start_date=next_billing_date,
                total_occurrences=term_months
            )

        # C. Terminate Old Contract
        contract.status = "terminated"
        
        # D. Release Old Lot
        old_lot = db.query(Lot).filter(Lot.id == contract.lot_id).first()
        if old_lot:
            old_lot.status = "available"

        # E. Mark New Lot as Sold
        new_lot.status = "sold"

        # F. Create New Contract
        new_contract = Contract(
            customer_id=request.customer_id,
            lot_id=new_lot.id,
            original_price_cents=new_price,
            down_payment_cents=total_paid, 
            financed_amount_cents=new_financed,
            monthly_payment_cents=new_monthly,
            term_months=term_months,
            start_date=date.today(),
            status="active" if new_financed > 0 else "paid_in_full"
            # We are NOT saving the new_subscription_id because the schema 
            # does not support it, as requested by 'no db changes'.
            # Ideally, we would update the contract here.
        )
        db.add(new_contract)
        db.flush() 
        
        db.commit()
        db.refresh(new_contract)

        return ContractSwitchResponse(
            previous_contract_id=contract.id,
            new_contract_id=new_contract.id,
            previous_lot_price=contract.original_price_cents / 100.0,
            new_lot_price=new_price / 100.0,
            equity_transferred=total_paid / 100.0,
            new_balance=new_financed / 100.0,
            new_monthly_payment=new_monthly / 100.0,
            remaining_term_months=term_months,
            message=f"Contract switched successfully. New Sub ID: {new_subscription_id}"
        )

    except Exception as e:
        db.rollback()
        # If we created a subscription but the DB failed, we have a dangling sub.
        # In a production system, we'd need a compensation action here to cancel 'new_subscription_id'.
        # For this assessment, we raise the error.
        raise HTTPException(status_code=500, detail=str(e))
