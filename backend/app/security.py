import os, time, uuid, jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer
bearer_scheme = HTTPBearer(auto_error=False)
from .database import get_db
from .models import User, RevokedToken

SECRET = os.environ.get("SECRET_KEY", "")
if len(SECRET) < 32:
    raise RuntimeError("Set SECRET_KEY to at least 32 random characters")
TTL = 3600
hasher = PasswordHasher()

def verify(hashed, password):
    try:
        return hasher.verify(hashed, password)
    except VerifyMismatchError:
        return False

def make_token(user_id):
    return jwt.encode({"sub": str(user_id), "jti": uuid.uuid4().hex, "exp": int(time.time()) + TTL}, SECRET, "HS256")

def claims(
    request: Request,
    bearer=Depends(bearer_scheme),
    db=Depends(get_db)
):
    token = bearer.credentials if bearer else request.cookies.get("uplife_token", "")
    try:
        data = jwt.decode(token, SECRET, ["HS256"], options={"require": ["exp", "sub", "jti"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "Please log in again.")
    if db.get(RevokedToken, data["jti"]):
        raise HTTPException(401, "Please log in again.")
    return data

def current_user(data=Depends(claims), db=Depends(get_db)):
    user = db.get(User, int(data["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable.")
    return user
