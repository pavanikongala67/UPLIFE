import base64
import io
import os
import secrets
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import qrcode
from ..database import get_db
from ..models import SmartHealthCard, User
from ..security import current_user

router = APIRouter(prefix="/api/health-card", tags=["smart-health-card"])
BLOOD_GROUPS = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"}

class HealthCardInput(BaseModel):
    blood_group: str = Field(max_length=3)
    medical_conditions: str = Field(default="", max_length=5000)
    allergies: str = Field(default="", max_length=5000)
    current_medications: str = Field(default="", max_length=5000)
    emergency_contact_name: str = Field(min_length=1, max_length=120)
    emergency_contact_phone: str = Field(pattern=r"^[0-9]{10}$")
    emergency_contact_relationship: str = Field(default="", max_length=60)

def card_payload(card: SmartHealthCard, user: User):
    return {
        "card_id": card.card_id,
        "customer": {"name": user.name, "email": user.email, "phone": user.alt_phone, "date_of_birth": user.dob},
        "blood_group": card.blood_group,
        "medical_conditions": card.medical_conditions,
        "allergies": card.allergies,
        "current_medications": card.current_medications,
        "emergency_contact": {"name": card.emergency_contact_name, "phone": card.emergency_contact_phone, "relationship": card.emergency_contact_relationship},
        "created_at": card.created_at,
        "updated_at": card.updated_at,
    }

def get_user_card(db: Session, user_id: int):
    return db.scalar(select(SmartHealthCard).where(SmartHealthCard.user_id == user_id))

def qr_target(token: str):
    base = os.getenv("PUBLIC_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    return f"{base}/api/health-card/emergency/{token}"

@router.post("/create", status_code=201)
def create_health_card(body: HealthCardInput, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if body.blood_group not in BLOOD_GROUPS:
        raise HTTPException(422, "Select a valid blood group.")
    card = get_user_card(db, user.id)
    if card:
        raise HTTPException(409, "A Smart Health Card already exists. Use PUT /api/health-card/me to update it.")
    card = SmartHealthCard(user_id=user.id, card_id=str(uuid.uuid4()).upper(), qr_token=secrets.token_urlsafe(32), **body.model_dump())
    db.add(card)
    try:
        db.commit()
        db.refresh(card)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Could not create the Smart Health Card.")
    return {**card_payload(card, user), "qr_url": qr_target(card.qr_token)}

@router.get("/me")
def my_health_card(db: Session = Depends(get_db), user: User = Depends(current_user)):
    card = get_user_card(db, user.id)
    if not card:
        raise HTTPException(404, "Smart Health Card not found. Create one first.")
    return {**card_payload(card, user), "qr_url": qr_target(card.qr_token)}

@router.put("/me")
def update_health_card(body: HealthCardInput, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if body.blood_group not in BLOOD_GROUPS:
        raise HTTPException(422, "Select a valid blood group.")
    card = get_user_card(db, user.id)
    if not card:
        raise HTTPException(404, "Smart Health Card not found. Create one first.")
    for key, value in body.model_dump().items():
        setattr(card, key, value)
    db.commit()
    db.refresh(card)
    return {**card_payload(card, user), "qr_url": qr_target(card.qr_token)}

@router.get("/qr")
def get_qr_code(db: Session = Depends(get_db), user: User = Depends(current_user)):
    card = get_user_card(db, user.id)
    if not card:
        raise HTTPException(404, "Smart Health Card not found. Create one first.")
    target = qr_target(card.qr_token)
    image = qrcode.make(target)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {"card_id": card.card_id, "qr_url": target, "image_data": f"data:image/png;base64,{encoded}"}

@router.get("/emergency/{qr_token}")
def emergency_view(qr_token: str, db: Session = Depends(get_db)):
    card = db.scalar(
        select(SmartHealthCard).where(
            SmartHealthCard.qr_token == qr_token
        )
    )

    if not card:
        raise HTTPException(
            status_code=404,
            detail="This Smart Health Card is invalid or unavailable."
        )

    if not card.emergency_access_enabled:
        raise HTTPException(
            status_code=403,
            detail="Emergency access is disabled for this Smart Health Card."
        )

    user = db.get(User, card.user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=404,
            detail="Emergency information is unavailable."
        )

    return {
        "card_id": card.card_id,
        "customer_name": user.name,
        "date_of_birth": user.dob,
        "phone": user.alt_phone,
        "blood_group": card.blood_group,
        "medical_conditions": card.medical_conditions,
        "allergies": card.allergies,
        "current_medications": card.current_medications,
        "emergency_contact": {
            "name": card.emergency_contact_name,
            "phone": card.emergency_contact_phone,
            "relationship": card.emergency_contact_relationship
        }
    }