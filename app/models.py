from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Boolean, Date
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Customer(Base):
    __tablename__ = "customers"
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String)
    last_name = Column(String)
    email = Column(String)
    phone = Column(String)
    authorize_profile_id = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    contracts = relationship("Contract", back_populates="customer")

class Lot(Base):
    __tablename__ = "lots"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    tier = Column(Integer)
    price_cents = Column(Integer)
    acreage = Column(Float)
    location = Column(String)
    status = Column(String) # 'available', 'sold', etc.

class Contract(Base):
    __tablename__ = "contracts"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    lot_id = Column(Integer, ForeignKey("lots.id"))
    original_price_cents = Column(Integer)
    down_payment_cents = Column(Integer)
    financed_amount_cents = Column(Integer)
    monthly_payment_cents = Column(Integer)
    term_months = Column(Integer)
    start_date = Column(DateTime)
    status = Column(String) # 'active', 'terminated', 'completed'
    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("Customer", back_populates="contracts")
    lot = relationship("Lot")
    payments = relationship("Payment", back_populates="contract")
    payment_schedules = relationship("PaymentSchedule", back_populates="contract")

class Payment(Base):
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("contracts.id"))
    amount_cents = Column(Integer)
    payment_type = Column(String)
    status = Column(String) # 'completed', 'failed'
    authorize_transaction_id = Column(String)
    processed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    contract = relationship("Contract", back_populates="payments")

class PaymentSchedule(Base):
    __tablename__ = "payment_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(Integer, ForeignKey("contracts.id"))
    due_date = Column(DateTime)
    amount_cents = Column(Integer)
    status = Column(String) # 'pending', 'paid', 'cancelled'

    contract = relationship("Contract", back_populates="payment_schedules")
