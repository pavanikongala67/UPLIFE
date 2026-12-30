from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Medicine
from ..security import current_user


router = APIRouter(
    prefix="/api/medicines",
    tags=["Medicine Management"]
)

class PrescriptionVerificationRequest(BaseModel):
    medicine_names: list[str]


@router.post("/verify-prescription")
def verify_prescription(
    request: PrescriptionVerificationRequest,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    saved_medicines = db.query(Medicine).filter(
        Medicine.user_id == user.id,
        Medicine.is_active == True
    ).all()

    saved_names = {
        medicine.medicine_name.strip().lower(): medicine
        for medicine in saved_medicines
    }

    results = []

    for name in request.medicine_names:
        prescribed_name = name.strip()

        if not prescribed_name:
            results.append({
                "prescribed_name": name,
                "status": "manual_review",
                "message": "Medicine name is unclear. Manual verification required."
            })
            continue

        matched = saved_names.get(prescribed_name.lower())

        if matched:
            results.append({
                "prescribed_name": prescribed_name,
                "status": "already_added",
                "saved_medicine_id": matched.id,
                "message": "Medicine is already added to your account."
            })
        else:
            results.append({
                "prescribed_name": prescribed_name,
                "status": "missing",
                "message": "Medicine is not found in your saved medicines."
            })

    return {
        "results": results
    }

# Request schema
class MedicineCreate(BaseModel):
    medicine_name: str = Field(min_length=1, max_length=150)
    dosage: str = Field(min_length=1, max_length=100)
    frequency: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: Optional[date] = None
    reminder_times: list[str] = Field(default_factory=list)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


# Update schema
class MedicineUpdate(MedicineCreate):
    is_active: bool = True


# Response schema
class MedicineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    medicine_name: str
    dosage: str
    frequency: str
    start_date: date
    end_date: Optional[date]
    reminder_times: list[str]
    notes: Optional[str]
    is_active: bool


# Add medicine
@router.post("/", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def add_medicine(
    medicine_data: MedicineCreate,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    medicine = Medicine(
        **medicine_data.model_dump(),
        user_id=user.id
    )

    db.add(medicine)
    db.commit()
    db.refresh(medicine)

    return medicine


# View all medicines of logged-in user
@router.get("/", response_model=list[MedicineResponse])
def get_medicines(
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    return (
        db.query(Medicine)
        .filter(Medicine.user_id == user.id)
        .order_by(Medicine.id.desc())
        .all()
    )


# View one medicine
@router.get("/{medicine_id}", response_model=MedicineResponse)
def get_medicine(
    medicine_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    medicine = db.query(Medicine).filter(
        Medicine.id == medicine_id,
        Medicine.user_id == user.id
    ).first()

    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")

    return medicine


# Update medicine
@router.put("/{medicine_id}", response_model=MedicineResponse)
def update_medicine(
    medicine_id: int,
    medicine_data: MedicineUpdate,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    medicine = db.query(Medicine).filter(
        Medicine.id == medicine_id,
        Medicine.user_id == user.id
    ).first()

    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")

    for key, value in medicine_data.model_dump().items():
        setattr(medicine, key, value)

    db.commit()
    db.refresh(medicine)

    return medicine


# Delete medicine
@router.delete("/{medicine_id}")
def delete_medicine(
    medicine_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    medicine = db.query(Medicine).filter(
        Medicine.id == medicine_id,
        Medicine.user_id == user.id
    ).first()

    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")

    db.delete(medicine)
    db.commit()

    return {"message": "Medicine deleted successfully"}