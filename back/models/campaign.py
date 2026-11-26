from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, func
from database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    keitaro_id = Column(Integer, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    alias = Column(String, nullable=True)
    state = Column(String, default="active", nullable=False)  # active / disabled

    group_id = Column(Integer, nullable=True)
    traffic_source_id = Column(Integer, nullable=True)
    domain_id = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
