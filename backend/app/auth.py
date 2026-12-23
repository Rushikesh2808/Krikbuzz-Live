from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .database import get_db
from .models import User
from .schemas import SignupRequest, LoginRequest, UserResponse, AuthResponse
from .security import hash_password, verify_password, create_access_token, get_current_user, DUMMY_HASH

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/signup", response_model=AuthResponse, status_code=201)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    email = data.email.lower()
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
        role="fan"
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    db.refresh(user)
    return AuthResponse(
        token=create_access_token(user.id),
        user=UserResponse.model_validate(user)
    )

@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    valid_password = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid_password:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(
        token=create_access_token(user.id),
        user=UserResponse.model_validate(user)
    )

@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(get_current_user)):
    return user