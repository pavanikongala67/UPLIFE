import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["Doctor Directory"])

DATA_DIR = Path(__file__).resolve().parents[2]
DOCTORS_FILE = DATA_DIR / "doctors.json"
ENQUIRIES_FILE = DATA_DIR / "enquiries.json"
APPOINTMENTS_FILE = DATA_DIR / "appointments.json"
FILE_LOCK = Lock()


def read_records(path):
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise HTTPException(status_code=500, detail=f"{path.name} must contain a JSON list")
        return data
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail=f"{path.name} contains invalid JSON")
    except OSError:
        raise HTTPException(status_code=500, detail=f"Could not read {path.name}")


def save_record(path, record):
    with FILE_LOCK:
        records = read_records(path)
        records.append(record)
        with path.open("w", encoding="utf-8") as file:
            json.dump(records, file, indent=2, ensure_ascii=False)
    return record


class Enquiry(BaseModel):
    name: str
    mobile: str
    hospital: str
    visitDate: str | None = None
    purpose: str | None = None
    consent: bool = False


class Appointment(BaseModel):
    name: str
    phone: str
    doctor_id: str
    appointment_date: str
    purpose: str | None = None


@router.get("/doctors")
def get_doctors():
    doctors = read_records(DOCTORS_FILE)
    return {"success": True, "count": len(doctors), "doctors": doctors}


@router.get("/enquiries")
def get_enquiries():
    return {"success": True, "enquiries": read_records(ENQUIRIES_FILE)}


@router.post("/enquiries", status_code=201)
def create_enquiry(enquiry: Enquiry):
    record = enquiry.model_dump()
    record.update({
        "id": f"ENQ-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        "status": "Pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    save_record(ENQUIRIES_FILE, record)
    return {"success": True, "message": "Enquiry saved", "enquiry": record}


@router.get("/appointments")
def get_appointments():
    return {"success": True, "appointments": read_records(APPOINTMENTS_FILE)}


@router.post("/appointments", status_code=201)
def create_appointment(appointment: Appointment):
    record = appointment.model_dump()
    record.update({
        "id": f"APT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        "status": "Pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    save_record(APPOINTMENTS_FILE, record)
    return {"success": True, "message": "Appointment saved", "appointment": record}
