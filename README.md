# Contract Switch Engine

A robust, FastAPI-based service designed to handle complex land contract modifications, upgrades, and downgrades while keeping billing in sync with Authorize.net.

## 🚀 Quick Start

Get the system running in under 2 minutes.

### 1. Prerequisites
- Docker & Docker Compose (or just Docker)
- Python 3.10+ (for running the local test script)

### 2. Setup Environment
Copy the example environment file.
```bash
cp .env.example .env
```
*(The repo comes with a pre-configured `.env` for the Sandbox environment)*

### 3. Run the Service
Use Docker to spin up the API and Database in an isolated container.

```bash
docker build -t fastapi-app .
docker run -p 8000:8000 -v ${PWD}:/app --env-file .env --name contract-engine fastapi-app
```

The API is now live at `http://localhost:8000`.

### 4. Run the Demo Scenarios
This script validates the entire workflow by running 3 distinct scenarios (Upgrade, Failed Payments, Downgrade).

```bash
python tests/demo_scenarios.py
```

*(Note: If you are using a fresh database or need to re-sync Authorize.net profiles, run `python scripts/bootstrap_customers.py` first.)*

---

## 🏗️ Architecture & Decisions

### Billing & Equity Calculation
When a user switches lots, we follow a strict "Safety First" financial model:

1.  **Equity Check**: We calculate the customer's *actual* equity by summing only `completed` payments for the current contract. Failed or pending payments are ignored.
2.  **New Financed Amount**: `New Lot Price - Equity Transferred`.
3.  **New Terms**: We maintain the original term length to keep the math predictable, simply recalculating the monthly payment: `New Financed / Remaining Months`.
4.  **Billing Cycle**: To prevent double-billing, the **new subscription always starts on the 1st of the next month**.

### "No Schema Change" Strategy
A key constraint was **not modifying the provided database schema**.
- **Challenge**: The `contracts` table has no column for `subscription_id`.
- **Solution**: The API is designed to be **stateless regarding the subscription ID**. The client (frontend/CRM) must provide the `previous_subscription_id` in the switch request. The API returns the `new_subscription_id` in the response JSON.

---

## ❓ Technical Assessment Q&A

### How do you calculate credit and new terms?
We query the `payments` table for the current `contract_id` filtering for `status='completed'`. This sum is the "Equity".
```python
new_financed_amount = new_lot_price - total_equity_paid
new_monthly_payment = new_financed_amount / original_term_months
```

### How do you prevent double-charging or lost payments during a switch?
1.  **Atomic Transaction**: The switch logic is wrapped in a generic `try/except` block. If any step (DB update or API call) fails, we rollback the database state.
2.  **Order of Operations**:
    *   **Step 1**: Cancel the *old* subscription immediately (prevents future charges).
    *   **Step 2**: Create the *new* subscription scheduled for the **1st of the next month**.
    *   **Result**: The customer never pays for two lots in the same month.

### What happens if Authorize.net fails mid-switch?
If the call to `create_subscription` fails (e.g., API outage, invalid card), the system catches the exception and triggers a `db.rollback()`.
- The old contract remains `active`.
- The new lot remains `available`.
- The user receives a clear `500` error explaining the failure.
*Note: If the cancellation succeeds but the creation fails, we currently rollback the DB, but the old subscription remains cancelled (a known trade-off handled by manual intervention in this MVP).*

### Where are API credentials stored?
All sensitive keys (`API_LOGIN_ID`, `TRANSACTION_KEY`) are stored in the `.env` file, which is excluded from version control. The application loads these securely at runtime using Python's `os` module or Pydantic settings.

### What edge cases did you handle?
- **Failed Payments**: Customers with `failed` payments don't get credit for checks that bounced.
- **Downgrades**: If a customer moves to a cheaper lot where `Equity > New Price`, the system handles the negative/zero balance gracefully.
- **Race Conditions**: We check `Lot.status` atomically before assigning it to ensure two people don't grab the same lot.

### What would you add with more time?
1.  **Compensating Transactions**: If the DB commit fails *after* a successful Authorize.net call, we need a background worker to cancel the "dangling" subscription.
2.  **Webhooks**: Listening for Authorize.net webhooks to automatically update payment status instead of relying on synchronous calls.
3.  **Deeper Documentation Review**: As a first-time user of the Authorize.net platform, I would spend more time exploring the documentation to fully uncover all the possibilities and features available in the SDK.
