import os
from decimal import Decimal
from datetime import date
from authorizenet import apicontractsv1
from authorizenet.apicontrollers import ARBCreateSubscriptionController, ARBCancelSubscriptionController

API_LOGIN_ID = os.getenv("AUTHORIZE_API_LOGIN_ID")
TRANSACTION_KEY = os.getenv("AUTHORIZE_TRANSACTION_KEY")

def create_subscription(
    customer_profile_id: str, 
    payment_profile_id: str, 
    amount_cents: int, 
    start_date: date,
    total_occurrences: int
) -> str:
    """
    Creates a new ARB subscription and returns the Subscription ID.
    Uses apicontractsv1 which is the generated class structure for the XML API.
    """
    if not API_LOGIN_ID or not TRANSACTION_KEY:
        raise Exception("Authorize.net credentials not configured.")

    merchantAuth = apicontractsv1.merchantAuthenticationType()
    merchantAuth.name = API_LOGIN_ID
    merchantAuth.transactionKey = TRANSACTION_KEY

    # Payment Schedule
    payment_schedule = apicontractsv1.paymentScheduleType()
    payment_schedule.interval = apicontractsv1.paymentScheduleTypeInterval()
    payment_schedule.interval.length = 1
    payment_schedule.interval.unit = apicontractsv1.ARBSubscriptionUnitEnum.months
    payment_schedule.startDate = start_date
    payment_schedule.totalOccurrences = total_occurrences

    # Profile Mapping
    profile = apicontractsv1.customerProfileIdType()
    profile.customerProfileId = customer_profile_id
    profile.customerPaymentProfileId = payment_profile_id

    # Join them
    subscription = apicontractsv1.ARBSubscriptionType()
    subscription.name = "Lot Purchase Installment"
    subscription.paymentSchedule = payment_schedule
    subscription.amount = Decimal(amount_cents) / 100
    subscription.profile = profile

    # Request
    request = apicontractsv1.ARBCreateSubscriptionRequest()
    request.merchantAuthentication = merchantAuth
    request.subscription = subscription

    controller = ARBCreateSubscriptionController(request)
    controller.execute()
    response = controller.getresponse()

    if response.messages.resultCode == "Ok":
        return response.subscriptionId
    else:
        # Extract error message for better debugging
        error_text = "Unknown Error"
        if response.messages.message:
            error_text = response.messages.message[0]['text'].text
        raise Exception(f"Authorize.net Error: {error_text}")

def cancel_subscription(subscription_id: str):
    """
    Cancels an existing ARB subscription.
    """
    if not subscription_id:
        return

    if not API_LOGIN_ID or not TRANSACTION_KEY:
        raise Exception("Authorize.net credentials not configured.")

    merchantAuth = apicontractsv1.merchantAuthenticationType()
    merchantAuth.name = API_LOGIN_ID
    merchantAuth.transactionKey = TRANSACTION_KEY

    request = apicontractsv1.ARBCancelSubscriptionRequest()
    request.merchantAuthentication = merchantAuth
    request.subscriptionId = subscription_id

    controller = ARBCancelSubscriptionController(request)
    controller.execute()
    response = controller.getresponse()

    if response.messages.resultCode != "Ok":
        # We assume if it failed, it might be already cancelled or invalid, 
        # but we log it to console/stdout for now.
        error_text = "Unknown Error"
        if response.messages.message:
            error_text = response.messages.message[0]['text'].text
        print(f"Warning: Failed to cancel subscription {subscription_id}. Reason: {error_text}")
