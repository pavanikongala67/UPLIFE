
from datetime import datetime, timezone
from typing import Optional, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import EmergencyContact, EmergencyEvent, EmergencyLocation
from ..security import current_user


router = APIRouter(
    prefix="/api/emergency",
    tags=["Emergency SOS"]
)


# -----------------------------
# Request schemas
# -----------------------------

class EmergencyContactCreate(BaseModel):
    contact_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(
        min_length=7,
        max_length=20,
        pattern=r"^[+0-9() -]+$"
    )
    relationship_label: Optional[str] = Field(
        default=None,
        max_length=50
    )
    is_primary: bool = False


class SOSCreate(BaseModel):
    emergency_number: Literal["108", "112"]
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    location_text: Optional[str] = None


class LocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: Optional[float] = Field(default=None, ge=0)
    location_text: Optional[str] = None


# -----------------------------
# Response schemas
# -----------------------------

class EmergencyContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    contact_name: str
    phone: str
    relationship_label: Optional[str]
    is_primary: bool
    is_active: bool
    created_at: datetime


class EmergencyEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    emergency_number: str
    status: str
    latitude: Optional[float]
    longitude: Optional[float]
    location_text: Optional[str]
    call_requested_at: datetime
    provider_name: Optional[str]
    provider_reference: Optional[str]
    vehicle_status: Optional[str]
    eta_minutes: Optional[int]
    created_at: datetime


# -----------------------------
# Emergency contacts
# -----------------------------

@router.post(
    "/contacts",
    response_model=EmergencyContactResponse,
    status_code=status.HTTP_201_CREATED
)
def add_emergency_contact(
    data: EmergencyContactCreate,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if data.is_primary:
        db.query(EmergencyContact).filter(
            EmergencyContact.user_id == user.id
        ).update(
            {EmergencyContact.is_primary: False}
        )

    contact = EmergencyContact(
        **data.model_dump(),
        user_id=user.id
    )

    db.add(contact)
    db.commit()
    db.refresh(contact)

    return contact


@router.get(
    "/contacts",
    response_model=list[EmergencyContactResponse]
)
def get_emergency_contacts(
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    return (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.user_id == user.id,
            EmergencyContact.is_active == True
        )
        .order_by(EmergencyContact.created_at.desc())
        .all()
    )


@router.delete("/contacts/{contact_id}")
def delete_emergency_contact(
    contact_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    contact = db.query(EmergencyContact).filter(
        EmergencyContact.id == contact_id,
        EmergencyContact.user_id == user.id
    ).first()

    if not contact:
        raise HTTPException(
            status_code=404,
            detail="Emergency contact not found"
        )

    db.delete(contact)
    db.commit()

    return {"message": "Emergency contact deleted successfully"}


# -----------------------------
# SOS events
# -----------------------------

@router.post(
    "/events",
    response_model=EmergencyEventResponse,
    status_code=status.HTTP_201_CREATED
)
def create_sos_event(
    data: SOSCreate,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    event = EmergencyEvent(
        user_id=user.id,
        emergency_number=data.emergency_number,
        status="requested",
        latitude=data.latitude,
        longitude=data.longitude,
        location_text=data.location_text,
        call_requested_at=datetime.now(timezone.utc)
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


@router.get(
    "/events",
    response_model=list[EmergencyEventResponse]
)
def get_sos_history(
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    return (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.user_id == user.id)
        .order_by(EmergencyEvent.created_at.desc())
        .all()
    )


@router.get(
    "/events/{event_id}",
    response_model=EmergencyEventResponse
)
def get_sos_event(
    event_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    event = db.query(EmergencyEvent).filter(
        EmergencyEvent.id == event_id,
        EmergencyEvent.user_id == user.id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Emergency event not found"
        )

    return event


# -----------------------------
# Live location updates
# -----------------------------

@router.post("/events/{event_id}/location")
def update_emergency_location(
    event_id: int,
    data: LocationUpdate,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    event = db.query(EmergencyEvent).filter(
        EmergencyEvent.id == event_id,
        EmergencyEvent.user_id == user.id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Emergency event not found"
        )

    captured_time = datetime.now(timezone.utc)

    location = EmergencyLocation(
        event_id=event.id,
        user_id=user.id,
        latitude=data.latitude,
        longitude=data.longitude,
        accuracy_m=data.accuracy_m,
        captured_at=captured_time
    )

    event.latitude = data.latitude
    event.longitude = data.longitude

    if data.location_text is not None:
        event.location_text = data.location_text

    db.add(location)
    db.commit()

    return {
        "message": "Emergency location updated successfully",
        "event_id": event.id,
        "latitude": data.latitude,
        "longitude": data.longitude,
        "captured_at": captured_time
    }
@router.get("/events/{event_id}/locations")
def get_emergency_locations(
    event_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    event = db.query(EmergencyEvent).filter(
        EmergencyEvent.id == event_id,
        EmergencyEvent.user_id == user.id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Emergency event not found"
        )

    return (
        db.query(EmergencyLocation)
        .filter(
            EmergencyLocation.event_id == event_id,
            EmergencyLocation.user_id == user.id
        )
        .order_by(EmergencyLocation.captured_at.desc())
        .all()
    )
# -----------------------------
# Family emergency alerts
# -----------------------------

@router.post("/events/{event_id}/alert-family")
def alert_emergency_contacts(
    event_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    event = db.query(EmergencyEvent).filter(
        EmergencyEvent.id == event_id,
        EmergencyEvent.user_id == user.id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Emergency event not found"
        )

    contacts = db.query(EmergencyContact).filter(
        EmergencyContact.user_id == user.id,
        EmergencyContact.is_active == True
    ).order_by(
        EmergencyContact.is_primary.desc()
    ).all()

    if not contacts:
        raise HTTPException(
            status_code=400,
            detail="Please register an emergency contact first."
        )

    if event.latitude is not None and event.longitude is not None:
        maps_link = (
            f"https://www.google.com/maps?q="
            f"{event.latitude},{event.longitude}"
        )
        location_message = f"Live location: {maps_link}"
    else:
        maps_link = None
        location_message = "Live location is currently unavailable."

    message = (
        f"EMERGENCY ALERT from {user.name}!\n"
        f"Emergency number: {event.emergency_number}\n"
        f"Please contact me immediately and arrange help.\n"
        f"{location_message}"
    )

    return {
        "message": "Emergency alert prepared successfully.",
        "event_id": event.id,
        "contact_count": len(contacts),
        "contacts": [
            {
                "contact_name": contact.contact_name,
                "phone": contact.phone
            }
            for contact in contacts
        ],
        "alert_text": message,
        "maps_link": maps_link,
        "delivery_status": "prepared_not_sent"
    }
