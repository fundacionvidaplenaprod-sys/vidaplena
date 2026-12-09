from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app import models, schemas
from app.api.deps import CUENTA_DESACTIVADA, get_current_active_user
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

    # 3. Crear Token (el beneficiario mantiene su sesión en la app del teléfono; ver access_token_lifetime).
    # El beneficiario, en un solo teléfono a la vez: este ingreso cierra la sesión que tuviera en otro.
    session_id = None
    if user.role == "PACIENTE":
        session_id = security.nueva_sesion(user)
        await db.commit()
    access_token = security.create_access_token(
        subject=user.id,
        expires_delta=security.access_token_lifetime(user.role),
        session_id=session_id,
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.post("/login/refresh-token", response_model=schemas.Token)
async def refresh_access_token(
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
) -> Any:
    """Renueva la sesión del beneficiario cada vez que abre la app o su portal: mientras la use no vuelve a ingresar
    (solo si pasa PATIENT_ACCESS_TOKEN_EXPIRE_DAYS sin abrirla). Una sesión vencida, alterada, de una cuenta
    desactivada o reemplazada por un ingreso en otro teléfono no se renueva (401). La del personal no se renueva: en
    la web sigue durando 2 horas desde que ingresó."""
    if current_user.role != "PACIENTE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo la sesión del beneficiario se renueva.")
    # Sigue siendo la misma sesión (el mismo teléfono). Un token de antes de la regla de un teléfono a la vez (sin
    # sesión) recibe la suya: el primer teléfono que abre la app se la queda y el otro tendrá que ingresar.
    session_id = getattr(current_user, "sesion_del_token", None)
    if not session_id:
        session_id = security.nueva_sesion(current_user)
        await db.commit()
    access_token = security.create_access_token(
        subject=current_user.id,
        expires_delta=security.access_token_lifetime(current_user.role),
        session_id=session_id,
    )
    return {"access_token": access_token, "token_type": "bearer"}
