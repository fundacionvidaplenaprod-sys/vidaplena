from typing import Generator, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app import models, schemas
from app.core import security
from app.core.config import settings
from app.db import get_db

# Definimos el esquema de autenticación (URL del endpoint de login)
reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)

SESION_TERMINADA = "Su sesión terminó. Ingrese de nuevo."
CUENTA_DESACTIVADA = "Su cuenta está desactivada. Comuníquese con la Fundación."
SESION_EN_OTRO_TELEFONO = (
    "Su cuenta se abrió en otro teléfono y aquí se cerró la sesión. Si este es su teléfono, ingrese de nuevo; "
    "si usted no fue, comuníquese con la Fundación."
)


def _sesion_terminada(detail: str = SESION_TERMINADA) -> HTTPException:
    """401: el token venció, no es válido, su usuario ya no existe o la cuenta está desactivada. El portal (y la
    app del teléfono) cierra la sesión y vuelve al login con este mensaje; los permisos que faltan son 403."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str = Depends(reusable_oauth2)
) -> models.User:
    """
    Valida el token y recupera al usuario asociado.
    """
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        token_data = schemas.TokenData(**payload)
    except (JWTError, ValidationError):
        raise _sesion_terminada()
    
    # El 'sub' del token es el ID del usuario (string)
    query = select(models.User).where(models.User.id == int(token_data.sub))
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user:
        raise _sesion_terminada()

    # El beneficiario tiene su sesión abierta en un solo teléfono: al ingresar en otro, la de aquí deja de valer.
    # Un token de antes de esta regla (sin `sid`) vale mientras la cuenta no tenga sesión vigente; al renovarse
    # recibe una, y desde ahí la del otro teléfono ya no entra.
    if user.role == "PACIENTE" and user.session_id and token_data.sid != user.session_id:
        raise _sesion_terminada(SESION_EN_OTRO_TELEFONO)
    user.sesion_del_token = token_data.sid

    return user

def get_current_active_user(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """
    Verifica que el usuario no esté bloqueado/inactivo.
    """
    if current_user.estado != "ACTIVO":
        raise _sesion_terminada(CUENTA_DESACTIVADA)
    return current_user

# --- AQUÍ ESTÁ LA FUNCIÓN QUE FALTABA ---
def get_current_super_user(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Verifica que el usuario sea SUPER_ADMIN.
    """
    if current_user.role != "SUPER_ADMIN":
        raise HTTPException(
            status_code=403, detail="El usuario no tiene suficientes privilegios"
        )
    return current_user


async def get_current_patient_id(
    db: AsyncSession = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
) -> int:
    """Ficha del beneficiario que entró a su portal (para las rutas `/me` del beneficiario)."""
    if current_user.role != "PACIENTE":
        raise HTTPException(status_code=403, detail="Esta opción es solo para beneficiarios.")
    patient_id = (await db.execute(select(models.Patient.id).where(models.Patient.user_id == current_user.id))).scalar()
    if not patient_id:
        raise HTTPException(status_code=404, detail="No se encontró la ficha del beneficiario.")
    return patient_id

# Registro Asistido por Situación Excepcional (Art. 19 I del reglamento): acceso restringido al
# Evaluador Social, a la Coordinación y a la Dirección Ejecutiva.
ASSISTED_ROLES = ("SUPER_ADMIN", "EVALUADOR_SOCIAL", "COORDINADOR_NACIONAL")


def get_current_assisted_staff(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    if current_user.role not in ASSISTED_ROLES:
        raise HTTPException(
            status_code=403, detail="El Registro Asistido es de acceso restringido."
        )
    return current_user


def get_current_staff_user(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Verifica que el usuario sea personal autorizado del sistema:
    - SUPER_ADMIN: acceso total.
    - REGISTRADOR: personal médico / dirección.
    - EVALUADOR_SOCIAL: acceso a datos de pacientes para evaluación socioeconómica.
    """
    if current_user.role not in ["SUPER_ADMIN", "REGISTRADOR", "EVALUADOR_SOCIAL"]:
        raise HTTPException(
            status_code=403, detail="El usuario no tiene suficientes privilegios para acceder a esta sección"
        )
    return current_user


def get_current_departmental_viewer(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Lectura de beneficiarios/aportes/entregas del módulo departamental:
    - RESPONSABLE_DEPARTAMENTAL: acotado a su propio departamento (depto_asignado).
    - COORDINADOR_NACIONAL: todos los departamentos, solo lectura.
    - SUPER_ADMIN: acceso total, consistente con el resto de gates del sistema.
    """
    if current_user.role not in ["RESPONSABLE_DEPARTAMENTAL", "COORDINADOR_NACIONAL", "SUPER_ADMIN"]:
        raise HTTPException(
            status_code=403, detail="El usuario no tiene permisos para acceder a esta sección"
        )
    if current_user.role == "RESPONSABLE_DEPARTAMENTAL" and not current_user.depto_asignado:
        raise HTTPException(status_code=400, detail="Su usuario no tiene un departamento asignado")
    return current_user


def get_current_departmental_observation_editor(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Editar la observación de una entrega de insulina YA consolidada: solo
    COORDINADOR_NACIONAL y SUPER_ADMIN. El RESPONSABLE_DEPARTAMENTAL solo
    puede fijarla al momento de crear la entrega (ver
    get_current_departmental_delivery_writer); para corregirla después debe
    coordinar con el Coordinador Nacional — evita que quien registró la
    entrega pueda alterar en silencio una observación ya reportada (ej. una
    denuncia de reventa/exceso de insulina).
    """
    if current_user.role not in ["COORDINADOR_NACIONAL", "SUPER_ADMIN"]:
        raise HTTPException(
            status_code=403, detail="No tiene permisos para editar la observación de esta entrega"
        )
    return current_user


def get_current_shipment_writer(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Registrar envíos de insulina del coordinador nacional a un responsable
    de departamento: solo COORDINADOR_NACIONAL y SUPER_ADMIN. El
    RESPONSABLE_DEPARTAMENTAL solo recibe/lee, nunca origina un envío.
    """
    if current_user.role not in ["COORDINADOR_NACIONAL", "SUPER_ADMIN"]:
        raise HTTPException(
            status_code=403, detail="No tiene permisos para registrar envíos de insulina"
        )
    return current_user


def get_current_departmental_delivery_writer(
    current_user: models.User = Depends(get_current_active_user),
) -> models.User:
    """
    Registrar entregas de insulina (log de control, no afecta stock):
    solo RESPONSABLE_DEPARTAMENTAL y SUPER_ADMIN. COORDINADOR_NACIONAL es
    estrictamente de solo lectura y nunca debe pasar este gate.
    """
    if current_user.role not in ["RESPONSABLE_DEPARTAMENTAL", "SUPER_ADMIN"]:
        raise HTTPException(
            status_code=403, detail="No tiene permisos para registrar entregas de insulina"
        )
    if current_user.role == "RESPONSABLE_DEPARTAMENTAL" and not current_user.depto_asignado:
        raise HTTPException(status_code=400, detail="Su usuario no tiene un departamento asignado")
    return current_user