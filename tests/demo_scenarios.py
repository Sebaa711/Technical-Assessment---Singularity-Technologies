import os
import sys
import requests
import json
import sqlite3

# Configuration
API_URL = "http://localhost:8000"
DB_PATH = "land_sales.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def find_candidate_standard_upgrade():
    conn = get_db_connection()
    # Find a user with active contract, no failed payments, healthy equity
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.id, c.first_name, c.authorize_profile_id, ct.id as contract_id, ct.lot_id
        FROM customers c
        JOIN contracts ct ON c.id = ct.customer_id
        WHERE ct.status = 'active'
          AND c.authorize_profile_id IS NOT NULL
          AND c.authorize_profile_id NOT LIKE 'PLACEHOLDER%'
          AND length(c.authorize_profile_id) > 6
        LIMIT 1
    """)
    candidate = cursor.fetchone()
    conn.close()
    return dict(candidate) if candidate else None

def find_candidate_with_failed_payments():
    conn = get_db_connection()
    # Find a user who has at least one failed payment
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT c.id, c.first_name, c.authorize_profile_id, ct.id as contract_id, ct.lot_id
        FROM customers c
        JOIN contracts ct ON c.id = ct.customer_id
        JOIN payments p ON ct.id = p.contract_id
        WHERE p.status = 'failed' 
          AND ct.status = 'active'
          AND c.authorize_profile_id IS NOT NULL
          AND c.authorize_profile_id NOT LIKE 'PLACEHOLDER%'
          AND length(c.authorize_profile_id) > 6
        LIMIT 1
    """)
    candidate = cursor.fetchone()
    conn.close()
    return dict(candidate) if candidate else None

def find_candidate_high_equity_downgrade():
    conn = get_db_connection()
    # Find a user who has paid a lot (e.g. > 50% term)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.id, c.first_name, c.authorize_profile_id, ct.id as contract_id, ct.lot_id
        FROM customers c
        JOIN contracts ct ON c.id = ct.customer_id
        JOIN payments p ON ct.id = p.contract_id
        WHERE c.authorize_profile_id NOT LIKE 'PLACEHOLDER%'
          AND length(c.authorize_profile_id) > 6
          AND ct.status = 'active'
          AND c.authorize_profile_id IS NOT NULL
          AND p.status = 'completed'
        GROUP BY c.id
        HAVING COUNT(p.id) > 5
        LIMIT 1
    """)
    candidate = cursor.fetchone()
    conn.close()
    return dict(candidate) if candidate else None

def get_available_lot(exclude_lot_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "SELECT id, name, price_cents FROM lots WHERE status = 'available'"
    if exclude_lot_id:
        query += f" AND id != {exclude_lot_id}"
    query += " LIMIT 1"
    
    cursor.execute(query)
    lot = cursor.fetchone()
    conn.close()
    return dict(lot) if lot else None

def get_payment_profile_id_mock(auth_profile_id):
    # In a real app we would query the API. 
    # Since our bootstrap script creating them consistently, 
    # we know they exist. But we don't have the ID stored locally in DB.
    # We will fetch it from Authorize.net using the SDK helper logic or just mock it if we can't.
    # WAIT: The API *requires* a valid Payment Profile ID to create a sub.
    # Our bootstrap script didn't save the Payment Profile ID!
    # We need to fetch it dynamically.
    
    # Quick fix: fetch from API
    from authorizenet import apicontractsv1
    from authorizenet.apicontrollers import getCustomerProfileController
    from dotenv import load_dotenv
    load_dotenv()
    
    merchantAuth = apicontractsv1.merchantAuthenticationType()
    merchantAuth.name = os.getenv("AUTHORIZE_API_LOGIN_ID")
    merchantAuth.transactionKey = os.getenv("AUTHORIZE_TRANSACTION_KEY")
    
    request = apicontractsv1.getCustomerProfileRequest()
    request.merchantAuthentication = merchantAuth
    request.customerProfileId = auth_profile_id
    
    controller = getCustomerProfileController(request)
    controller.execute()
    response = controller.getresponse()
    
    if response.messages.resultCode == "Ok":
        if hasattr(response.profile, 'paymentProfiles') and len(response.profile.paymentProfiles) > 0:
            return response.profile.paymentProfiles[0].customerPaymentProfileId
            
    print(f"Warning: Could not fetch Payment Profile for {auth_profile_id}")
    return "999999" # Fallback that will likely fail API validation if real check is done

def run_test(scenario_name, candidate, is_downgrade=False):
    if not candidate:
        print(f"Skipping {scenario_name}: No candidate found.")
        return

    print(f"\n=== Running Scenario: {scenario_name} ===")
    print(f"Candidate: {candidate['first_name']} (ID: {candidate['id']})")
    
    # 1. Find target lot
    # Ideally find one more expensive for upgrade, cheaper for downgrade
    # For simplicity, we just pick *any* available lot that isn't their current one.
    target_lot = get_available_lot(candidate['lot_id'])
    
    if not target_lot:
        print("Error: No available lots to switch to.")
        return

    print(f"Switching from Lot {candidate['lot_id']} to Lot {target_lot['id']} ({target_lot['name']})")

    # 2. Get Payment Profile
    payment_profile_id = get_payment_profile_id_mock(candidate['authorize_profile_id'])
    print(f"Using Payment Profile ID: {payment_profile_id}")

    # 3. Call API
    payload = {
        "customer_id": candidate['id'],
        "new_lot_id": target_lot['id'],
        "payment_profile_id": str(payment_profile_id),
        "previous_subscription_id": None # We assume null for demo as we don't have one tracked yet
    }
    
    try:
        response = requests.post(f"{API_URL}/contracts/switch", json=payload)
        if response.status_code == 200:
            print("SUCCESS! Response:")
            print(json.dumps(response.json(), indent=2))
        else:
            print(f"FAILED ({response.status_code}):")
            print(response.text)
    except Exception as e:
        print(f"Request Error: {e}")

if __name__ == "__main__":
    print("Gathering Test Candidates...")
    
    c1 = find_candidate_standard_upgrade()
    run_test("1. Standard Upgrade", c1)
    
    c2 = find_candidate_with_failed_payments()
    run_test("2. Customer with Failed Payments", c2)
    
    c3 = find_candidate_high_equity_downgrade()
    run_test("3. High Equity Downgrade", c3)
