from pydantic import model_validator
from pydantic_settings import BaseSettings

# Clave de ejemplo de la documentación de FastAPI: es pública. Sirve solo para desarrollo y pruebas; fuera de ellas
# la aplicación no arranca con ella (con esa clave cualquiera podría fabricar la sesión de cualquier usuario).
CLAVE_DE_EJEMPLO = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"


class Settings(BaseSettings):
    # --- PROYECTO ---
    APP_NAME: str = "VIDAPLENA"
    ENVIRONMENT: str = "dev" # Valores: 'dev' o 'prod'
    
    
    API_V1_STR: str = ""
    # --- BASE DE DATOS ---
    # CAMBIO CRÍTICO: Usamos 'postgresql+asyncpg' en lugar de 'psycopg2'
    # Ajusta tu contraseña si no es 'postgres'
    DATABASE_URL: str = "postgresql+asyncpg://postgres:Bisa.2025@localhost:5432/vidaplena"
    DB_USER: str | None = None
    DB_PASSWORD: str | None = None
    DB_NAME: str | None = None

    # --- SEGURIDAD (JWT) ---
    # Clave privada que firma las sesiones. En el servidor va en su .env (docker-compose.yml la exige); se genera con
    # `openssl rand -hex 32` y nunca se comparte. Cambiarla cierra todas las sesiones abiertas una vez.
    SECRET_KEY: str = CLAVE_DE_EJEMPLO
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    # Sesión del beneficiario (app en su teléfono): se renueva cada vez que abre la app o su portal
    # (/login/refresh-token), así que solo vuelve a ingresar si pasa este tiempo sin abrirla, si toca «Salir» o si su
    # cuenta se desactiva (deps.get_current_active_user rechaza cada pedido).
    PATIENT_ACCESS_TOKEN_EXPIRE_DAYS: int = 180
    INVENTORY_LOW_STOCK_THRESHOLD: int = 10

    class Config:
        env_file = ".env"
        case_sensitive = True

    @model_validator(mode="after")
    def _clave_privada_fuera_de_desarrollo(self):
        if self.ENVIRONMENT != "dev" and (self.SECRET_KEY == CLAVE_DE_EJEMPLO or len(self.SECRET_KEY) < 32):
            raise ValueError(
                "SECRET_KEY: defina una clave privada de al menos 32 caracteres en el .env del servidor "
                "(se genera con: openssl rand -hex 32)."
            )
        return self

# Instanciamos aquí para importar 'settings' directamente en otros archivos
settings = Settings()