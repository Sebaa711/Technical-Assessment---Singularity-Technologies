import sys
import os

# Add parent directory to path to allow importing app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.services.switch_service import switch_contract_logic
from app.schemas import ContractSwitchRequest
from app.models import Contract, Lot, Payment

def test_switch():
    db = SessionLocal()
    try:
        # User 2, from Lot 2 to Lot 21
        customer_id = 2
        new_lot_id = 21
        
        # Pre-check
        print("--- PRE-SWITCH STATE ---")
        old_contract = db.query(Contract).filter(Contract.customer_id == customer_id, Contract.status == 'active').first()
        if not old_contract:
            print("No active contract found for user 2. Skipping test.")
            return

        print(f"Old Contract ID: {old_contract.id}, Lot: {old_contract.lot_id}, Status: {old_contract.status}")
        
        # Check payments for old contract
        equity = 0
        payments = db.query(Payment).filter(Payment.contract_id == old_contract.id, Payment.status == 'completed').all()
        for p in payments:
            equity += p.amount_cents
        print(f"Calculated Equity: {equity/100:.2f}")

        request = ContractSwitchRequest(customer_id=customer_id, new_lot_id=new_lot_id)
        
        # EXECUTE SWITCH
        print("\n--- EXECUTING SWITCH ---")
        response = switch_contract_logic(db, request)
        print("Response:", response)
        
        # Post-check
        print("\n--- POST-SWITCH STATE ---")
        db.expire_all() # Refresh
        
        old_c_refreshed = db.query(Contract).filter(Contract.id == old_contract.id).first()
        print(f"Old Contract Status: {old_c_refreshed.status}")
        
        new_c = db.query(Contract).filter(Contract.id == response.new_contract_id).first()
        print(f"New Contract ID: {new_c.id}, Lot: {new_c.lot_id}, Status: {new_c.status}")
        print(f"New Financed: {new_c.financed_amount_cents/100:.2f}")
        print(f"New Monthly: {new_c.monthly_payment_cents/100:.2f}")
        
        old_lot = db.query(Lot).filter(Lot.id == 2).first()
        print(f"Old Lot (2) Status: {old_lot.status}")
        
        new_lot = db.query(Lot).filter(Lot.id == 21).first()
        print(f"New Lot (21) Status: {new_lot.status}")

    except Exception as e:
        print(f"ERROR: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    test_switch()
