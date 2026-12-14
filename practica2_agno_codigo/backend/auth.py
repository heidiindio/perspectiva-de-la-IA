import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, String, create_engine, select
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DB_URL, JWT_ALGORITHM, JWT_EXPIRE_HOURS, JWT_SECRET

Base = declarative_base()
engine = create_engine(DB_URL)
SessionLocal = sessionmaker(bind=engine)


class User(Base):
    __tablename__ = "app_users"
    user_id = Column(String, primary_key=True)          # = nombre de usuario
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


Base.metadata.create_all(engine)


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + dk.hex()


def verify_password(password: str, stored: str) -> bool:
    salt_hex, _ = stored.split(":")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)), stored)


def create_token(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS)
    return jwt.encode({"sub": user_id, "exp": exp}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> str:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])["sub"]


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=100)


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(c: Credentials):
    with SessionLocal() as db:
        if db.get(User, c.username):
            raise HTTPException(409, "El usuario ya existe")
        db.add(User(user_id=c.username, password_hash=hash_password(c.password)))
        db.commit()
    return {"user_id": c.username, "access_token": create_token(c.username)}


@router.post("/login")
def login(c: Credentials):
    with SessionLocal() as db:
        u = db.execute(select(User).where(User.user_id == c.username)).scalar_one_or_none()
        if not u or not verify_password(c.password, u.password_hash):
            raise HTTPException(401, "Usuario o contrasena incorrectos")
    return {"user_id": c.username, "access_token": create_token(c.username)}
