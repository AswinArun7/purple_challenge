from app.core.database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Boolean
from sqlalchemy.sql import func


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, index=True, nullable=False)
    track_id = Column(Integer, nullable=False)
    entry_time = Column(DateTime(timezone=True), nullable=False)
    exit_time = Column(DateTime(timezone=True), nullable=True)
    current_zone = Column(String(100), nullable=True)
    journey_path = Column(JSON, default=list)   # List of zone names visited
    total_dwell_time = Column(Float, default=0.0)  # minutes
    is_active = Column(Boolean, default=True)
    age_group = Column(String(20), nullable=True)  # e.g. "18-25", "26-35"
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Customer(customer_id={self.customer_id}, zone={self.current_zone})>"
