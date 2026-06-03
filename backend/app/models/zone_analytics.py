from app.core.database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from sqlalchemy.sql import func


class ZoneAnalytics(Base):
    __tablename__ = "zone_analytics"

    id = Column(Integer, primary_key=True, index=True)
    zone_name = Column(String(100), index=True, nullable=False)
    date = Column(DateTime(timezone=True), nullable=False)
    visit_count = Column(Integer, default=0)
    avg_dwell_time = Column(Float, default=0.0)      # minutes
    peak_hour = Column(Integer, nullable=True)         # hour of day 0-23
    peak_count = Column(Integer, default=0)
    engagement_score = Column(Float, default=0.0)     # 0-100
    conversion_rate = Column(Float, default=0.0)      # % who proceeded to billing
    heatmap_matrix = Column(JSON, nullable=True)       # 2D density matrix
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<ZoneAnalytics(zone={self.zone_name}, visits={self.visit_count})>"
