import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Union
from jose import jwt
import bcrypt
from app.core.config import settings

# --- HASHING (Lo que ya tenías) ---
def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_bytes = bcrypt.hashpw(pwd_bytes, salt)
    return hashed_bytes.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    plain_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(plain_bytes, hashed_bytes)

# --- JWT (Lo nuevo) ---
def access_token_lifetime(role: str | None) -> timedelta:
    """Duración de la sesión: el beneficiario (PACIENTE) usa la app en su teléfono y su sesión dura
    PATIENT_ACCESS_TOKEN_EXPIRE_DAYS; el personal sigue con ACCESS_TOKEN_EXPIRE_MINUTES."""
    if role == "PACIENTE":
        return timedelta(days=settings.PATIENT_ACCESS_TOKEN_EXPIRE_DAYS)
    return timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

def nueva_sesion(user) -> str:
    """Abre la sesión del beneficiario en este teléfono: genera su identificador y lo deja como el único vigente,
    así la sesión que tuviera abierta en otro teléfono deja de valer. Quien llama hace el commit."""
    user.session_id = str(uuid.uuid4())
    user.last_login = datetime.now(timezone.utc)
    return user.session_id


def create_access_token(subject: Union[str, Any], expires_delta: timedelta = None, session_id: str | None = None) -> str:
    """
    Genera un JWT firmado con nuestra SECRET_KEY.
    subject: Generalmente es el ID del usuario o el email (sub).
    session_id: la sesión del beneficiario (claim `sid`), que solo vale en un teléfono a la vez.
    """
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    # El payload es la información que viaja dentro del token
    to_encode = {"exp": expire, "sub": str(subject)}
    if session_id:
        to_encode["sid"] = session_id

    # Codificamos usando la clave secreta y el algoritmo definidos en config
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    
    return encoded_jwt