
from datetime import date
from pydantic import BaseModel, EmailStr
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import current_user

router = APIRouter(
    prefix="/api/customers",
    tags=["Customer Management"]
)
class CustomerUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None
    username: str | None = None
    alt_phone: str | None = None
    dob: date | None = None
class CustomerStatusUpdate(BaseModel):
    is_active: bool

# Get the logged-in customer's own details
@router.get("/me")
def get_my_customer_details(
    user=Depends(current_user)
):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "username": user.username,
        "altPhone": user.alt_phone,
        "dob": user.dob,
        "role": user.role,
        "isActive": user.is_active
    }


# Get all customers (admin only)
@router.get("/")
def get_all_customers(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    total = db.query(User).count()
    customers = db.scalars(
        select(User)
        .order_by(User.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "customers": [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "username": c.username,
                "altPhone": c.alt_phone,
                "dob": c.dob,
                "role": c.role,
                "isActive": c.is_active
            }
            for c in customers
        ]
    }



# Search customers by name, email, or phone (admin only)
@router.get("/search")
def search_customers(
    q: str = Query(..., min_length=1),
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    search_term = f"%{q.strip()}%"

    customers = db.scalars(
        select(User).where(
            or_(
                User.name.ilike(search_term),
                User.email.ilike(search_term),
                User.alt_phone.ilike(search_term)
            )
        ).order_by(User.id)
    ).all()

    return {
        "total": len(customers),
        "customers": [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "username": c.username,
                "altPhone": c.alt_phone,
                "role": c.role,
                "isActive": c.is_active
            }
            for c in customers
        ]
    }

# Get a customer by ID (customer can view own record; admin can view any)
@router.get("/{customer_id}")
def get_customer_by_id(
    customer_id: int,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "admin" and user.id != customer_id:
        raise HTTPException(
            status_code=403,
            detail="You can only view your own customer details"
        )

    customer = db.get(User, customer_id)

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return {
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "username": customer.username,
        "altPhone": customer.alt_phone,
        "dob": customer.dob,
        "role": customer.role,
        "isActive": customer.is_active
    }
# Update customer details
@router.put("/{customer_id}")
def update_customer(
    customer_id: int,
    data: CustomerUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "admin" and user.id != customer_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own details"
        )

    customer = db.get(User, customer_id)

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(customer, field, value)

    db.commit()
    db.refresh(customer)

    return {
        "message": "Customer details updated successfully",
        "id": customer.id,
        "name": customer.name,
        "email": customer.email,
        "username": customer.username,
        "altPhone": customer.alt_phone,
        "dob": customer.dob,
        "role": customer.role,
        "isActive": customer.is_active
    }
# Activate or deactivate customer account (admin only)
@router.patch("/{customer_id}/status")
def update_customer_status(
    customer_id: int,
    data: CustomerStatusUpdate,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    customer = db.get(User, customer_id)

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    customer.is_active = data.is_active

    db.commit()
    db.refresh(customer)

    return {
        "message": "Customer account status updated successfully",
        "id": customer.id,
        "name": customer.name,
        "isActive": customer.is_active
    }
