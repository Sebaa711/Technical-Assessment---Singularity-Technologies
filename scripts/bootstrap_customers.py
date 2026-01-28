import os
import sys
import sqlite3
import random
import re
from authorizenet import apicontractsv1
from authorizenet.apicontrollers import createCustomerProfileController
from dotenv import load_dotenv

load_dotenv()

API_LOGIN_ID = os.getenv("AUTHORIZE_API_LOGIN_ID")
TRANSACTION_KEY = os.getenv("AUTHORIZE_TRANSACTION_KEY")

if not API_LOGIN_ID or not TRANSACTION_KEY:
    print("Error: Config not found in .env")
    print("Please set AUTHORIZE_API_LOGIN_ID and AUTHORIZE_TRANSACTION_KEY")
    sys.exit(1)

def bootstrap_profiles(limit=20):
    conn = sqlite3.connect('land_sales.db')
    cursor = conn.cursor()
    
    # Select first 'limit' customers
    cursor.execute("SELECT id, first_name, last_name, email, authorize_profile_id FROM customers LIMIT ?", (limit,))
    customers = cursor.fetchall()
    
    print(f"Bootstrapping {len(customers)} customers to Authorize.net...")
    
    merchantAuth = apicontractsv1.merchantAuthenticationType()
    merchantAuth.name = API_LOGIN_ID
    merchantAuth.transactionKey = TRANSACTION_KEY

    for cust_id, first, last, email, current_profile_id in customers:
        # Skip if they already have a valid-looking profile ID (e.g. numeric len > 6)
        # Note: We overwrite placeholders like 'PLACEHOLDER_001'
        if current_profile_id and len(current_profile_id) > 8 and "PLACEHOLDER" not in current_profile_id:
            print(f"Skipping {first} {last} (ID: {cust_id}) - Already has profile {current_profile_id}")
            continue
            
        print(f"Creating profile for {first} {last}...", end=" ")
        
        # Create Profile Object
        profile = apicontractsv1.customerProfileType()
        profile.merchantCustomerId = str(cust_id)
        profile.email = email
        profile.description = f"Imported from Land Sales DB: {first} {last}"
        
        # Add Mock Payment Profile (Credit Card)
        creditCard = apicontractsv1.creditCardType()
        creditCard.cardNumber = "4007000000027" # Visa Test Card
        creditCard.expirationDate = "2029-12"
        
        payment = apicontractsv1.paymentType()
        payment.creditCard = creditCard
        
        billTo = apicontractsv1.customerAddressType()
        billTo.firstName = first
        billTo.lastName = last
        billTo.address = "123 Test St"
        billTo.city = "Bellevue"
        billTo.state = "WA"
        billTo.zip = "98004"
        billTo.country = "USA"
        
        paymentProfile = apicontractsv1.customerPaymentProfileType()
        paymentProfile.payment = payment
        paymentProfile.billTo = billTo
        
        profile.paymentProfiles = [paymentProfile]
        
        request = apicontractsv1.createCustomerProfileRequest()
        request.merchantAuthentication = merchantAuth
        request.profile = profile
        
        controller = createCustomerProfileController(request)
        controller.execute()
        response = controller.getresponse()
        
        if response.messages.resultCode == "Ok":
            new_id = str(response.customerProfileId)
            print(f"Success -> {new_id}")
            cursor.execute("UPDATE customers SET authorize_profile_id = ? WHERE id = ?", (new_id, cust_id))
        else:
            msg = response.messages.message[0]['text'].text
            if "duplicate" in msg.lower():
                # Extract the existing ID from the error message
                # Message format: "A duplicate record with ID 12345 already exists."
                match = re.search(r"ID (\d+)", msg)
                if match:
                    existing_id = match.group(1)
                    print(f"Already exists -> Synced ID {existing_id}")
                    cursor.execute("UPDATE customers SET authorize_profile_id = ? WHERE id = ?", (existing_id, cust_id))
                else:
                    print(f"Duplicate error (could not extract ID): {msg}")
            else:
                print(f"Failed: {msg}")

    conn.commit()
    conn.close()
    print("Bootstrap complete.")

if __name__ == "__main__":
    bootstrap_profiles()
