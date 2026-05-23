from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from services.db import init_db, save_trip_record
from services.llm import generate_itinerary, parse_lead
from services.pdf import generate_pdf
from services.pricing import calculate_price
from services.rag import get_rag_context


BASE_DIR = Path(__file__).resolve().parent
GENERATED_PDFS_DIR = BASE_DIR / "generated_pdfs"
UI_DIR = BASE_DIR / "ui"

app = FastAPI(title="AI Travel Sales & Itinerary Copilot MVP")

app.mount("/ui", StaticFiles(directory=UI_DIR), name="ui")
app.mount("/pdfs", StaticFiles(directory=GENERATED_PDFS_DIR), name="pdfs")


@app.on_event("startup")
def _startup():
    init_db()


class TripRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Raw travel inquiry from the customer")


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value or "trip")
    cleaned = cleaned.strip("_")
    return cleaned or "trip"


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/")
def serve_ui():
    return FileResponse(UI_DIR / "index.html")


@app.get("/ui")
def serve_ui_root():
    return FileResponse(UI_DIR / "index.html")


@app.post("/generate-trip")
def generate_trip(req: TripRequest):
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="query cannot be empty")

    try:
        lead = parse_lead(query)
        rag_context = get_rag_context(query, top_k=3)
        itinerary = generate_itinerary(lead, rag_context)
        price = calculate_price(lead.get("duration", 1))

        GENERATED_PDFS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        pdf_name = f"{_slugify(str(lead.get('destination', 'trip')))}_{timestamp}.pdf"
        pdf_path = GENERATED_PDFS_DIR / pdf_name
        pdf_file = generate_pdf(itinerary=itinerary, price=price, file_path=str(pdf_path), lead=lead)
        pdf_url = f"/pdfs/{pdf_name}"

        record_id = save_trip_record(
            query=query,
            lead=lead,
            itinerary=itinerary,
            price=price,
            pdf_path=pdf_file,
        )

        return {
            "record_id": record_id,
            "lead": lead,
            "itinerary": itinerary,
            "price": price,
            "pdf": pdf_file,
            "pdf_url": pdf_url,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate trip: {exc}")


if __name__ == "__main__":
    import uvicorn

    init_db()
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False)
