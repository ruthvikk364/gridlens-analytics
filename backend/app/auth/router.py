from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.db import get_db
from app.models import User, Tenant, UserRole
from app.auth.security import hash_password, verify_password, create_access_token
from app.auth.dependencies import require_auth

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    tenant_id: str
    role: str = "VIEWER"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str
    user_id: str
    role: str


@router.post("/register")
async def register(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    # Check tenant exists
    tenant = (
        await db.execute(select(Tenant).where(Tenant.tenant_id == req.tenant_id))
    ).scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Check email not taken
    existing = (
        await db.execute(select(User).where(User.email == req.email))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=req.email,
        hashed_password=hash_password(req.password),
        full_name=req.full_name,
        tenant_id=req.tenant_id,
        role=UserRole(req.role),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token({
        "sub": str(user.user_id),
        "tenant_id": str(user.tenant_id),
        "role": user.role.value,
    })
    return TokenResponse(
        access_token=token,
        tenant_id=str(user.tenant_id),
        user_id=str(user.user_id),
        role=user.role.value,
    )


@router.post("/login")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    user = (
        await db.execute(select(User).where(User.email == form_data.username))
    ).scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token({
        "sub": str(user.user_id),
        "tenant_id": str(user.tenant_id),
        "role": user.role.value,
    })
    return TokenResponse(
        access_token=token,
        tenant_id=str(user.tenant_id),
        user_id=str(user.user_id),
        role=user.role.value,
    )


@router.get("/me")
async def get_me(user: User = Depends(require_auth)):
    return {
        "user_id": str(user.user_id),
        "email": user.email,
        "full_name": user.full_name,
        "tenant_id": str(user.tenant_id),
        "role": user.role.value,
    }
