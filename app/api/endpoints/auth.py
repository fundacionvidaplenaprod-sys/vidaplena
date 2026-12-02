from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app import models, schemas
from app.api.deps import CUENTA_DESACTIVADA
from app.core import security
from app.db import get_db

router = APIRouter()

# La ruta exacta debe ser /login/access-token
@router.post("/login/access-token", response_model=schemas.Token)
async def login_access_token(
    db: AsyncSession = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    # 1. Buscar TODOS los usuarios con ese email (puede haber varios PACIENTE con tutor)
    query = select(models.User).where(models.User.email == form_data.username)
    result = await db.execute(query)
    candidates = result.scalars().all()

    # 2. Encontrar el que coincida con la contraseña (si hay varios, primero una cuenta activa)
    matches = [u for u in candidates if security.verify_password(form_data.password, u.password_hash)]
    user = next((u for u in matches if u.estado == "ACTIVO"), None)

    if not user:
        if matches:  # la contraseña es correcta, pero la cuenta está desactivada
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CUENTA_DESACTIVADA)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Crear Token (el beneficiario mantiene su sesión en la app del teléfono; ver access_token_lifetime)
    access_token = security.create_access_token(
        subject=user.id,
        expires_delta=security.access_token_lifetime(user.role),
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }