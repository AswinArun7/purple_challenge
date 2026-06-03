from app.core.database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.sql import func


class FootfallMetrics(Base):
    __tablename__ = "footfall_metrics"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    hour = Column(Integer, nullable=False)            # 0-23
    count = Column(Integer, default=0)                # footfall count for this hour
    zone = Column(String(100), nullable=True)         # None = store-wide
    cumulative_daily = Column(Integer, default=0)
    entries = Column(Integer, default=0)
    exits = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<FootfallMetrics(hour={self.hour}, count={self.count})>"
