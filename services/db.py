from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = os.getenv("DB_PATH", "data/travel_copilot.db")
DB_FILE = (BASE_DIR / DB_PATH).resolve()
DB_FILE.parent.mkdir(parents=True, exist_ok=True)

ENGINE = create_engine(f"sqlite:///{DB_FILE}", future=True)
SessionLocal = sessionmaker(bind=ENGINE, autoflush=False, autocommit=False)
Base = declarative_base()


class TripRecord(Base):
    __tablename__ = "trip_records"

    id = Column(Integer, primary_key=True, index=True)
    query = Column(Text, nullable=False)
    destination = Column(String(120), nullable=True)
    duration = Column(Integer, nullable=True)
    budget = Column(Integer, nullable=True)
    preferences = Column(Text, nullable=True)
    itinerary = Column(Text, nullable=False)
    price = Column(Integer, nullable=False)
    pdf_path = Column(String(260), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


def init_db() -> None:
    Base.metadata.create_all(bind=ENGINE)


def save_trip_record(
    query: str,
    lead: dict,
    itinerary: str,
    price: int,
    pdf_path: str,
) -> int:
    prefs = lead.get("preferences")
    if isinstance(prefs, list):
        prefs = ", ".join([str(item) for item in prefs])

    record = TripRecord(
        query=query,
        destination=str(lead.get("destination") or ""),
        duration=int(lead.get("duration") or 0) or None,
        budget=int(lead.get("budget") or 0) or None,
        preferences=str(prefs or ""),
        itinerary=itinerary,
        price=int(price),
        pdf_path=pdf_path,
    )

    with SessionLocal() as session:
        session.add(record)
        session.commit()
        session.refresh(record)
        return record.id
