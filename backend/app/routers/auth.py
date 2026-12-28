import os
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from ..database import get_db
from ..models import User, RevokedToken
from ..security import TTL, hasher, verify, make_token, claims, current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    alt_phone: str = Field(pattern=r"^[0-9]{10}$")
    dob: date

    @field_validator("dob")
    @classmethod
    def past(cls, v):
        if v > date.today():
            raise ValueError("Date of birth cannot be in the future")
        return v

class Register(Profile):
    email: EmailStr
    username: str = Field(pattern=r"^[A-Za-z0-9._-]{3,30}$")
    password: str = Field(min_length=8, max_length=128)

class Login(BaseModel):
    identifier: str
    password: str = Field(max_length=128)

def public(u):
    return {"id": u.id, "name": u.name, "email": u.email, "username": u.username, "altPhone": u.alt_phone, "dob": u.dob}

@router.post("/register", status_code=201)
def register(body: Register, db=Depends(get_db)):
    email, username = body.email.lower(), body.username.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "This email is already registered.")
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(409, "This username is already registered.")
    user = User(name=body.name, email=email, username=username, alt_phone=body.alt_phone, dob=body.dob, password_hash=hasher.hash(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Email or username is already registered.")
    return public(user)

@router.post("/login")
def login(body: Login, response: Response, db=Depends(get_db)):
    key = body.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.email == key, User.username == key)))
    if not user or not user.is_active or not verify(user.password_hash, body.password):
        raise HTTPException(401, "Account not found or password is incorrect.")
    token = make_token(user.id)
    response.set_cookie("uplife_token", token, max_age=TTL, httponly=True, samesite="strict", secure=os.getenv("COOKIE_SECURE") == "1")
    return {"access_token": token, "token_type": "bearer", "user": public(user)}

@router.post("/logout")
def logout(response: Response, data=Depends(claims), db=Depends(get_db)):
    db.add(RevokedToken(jti=data["jti"], expires_at=data["exp"]))
    db.commit()
    response.delete_cookie("uplife_token")
    return {"ok": True}

@router.get("/me")
def me(user=Depends(current_user)):
    return public(user)

@router.put("/me")
def update_me(body: Profile, user=Depends(current_user), db=Depends(get_db)):
    user.name, user.alt_phone, user.dob = body.name, body.alt_phone, body.dob
    db.commit()
    return public(user)
