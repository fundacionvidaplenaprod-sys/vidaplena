"""Clave privada del servidor: fuera de desarrollo la API no arranca con la clave de ejemplo (es pública: con ella
cualquiera fabricaría la sesión de cualquier usuario), docker compose la exige, y cambiarla no invalida las Cartas de
Compromiso ya impresas."""
import uuid
from datetime import date
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app import models
from app.api.endpoints.patients import _firma_compromiso
from app.core import security
from app.core.config import CLAVE_DE_EJEMPLO, Settings, settings

CLAVE_PRIVADA = "b7" * 32


def test_fuera_de_desarrollo_no_arranca_con_la_clave_de_ejemplo():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="prod", SECRET_KEY=CLAVE_DE_EJEMPLO)
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="prod", SECRET_KEY="corta")

    assert Settings(ENVIRONMENT="prod", SECRET_KEY=CLAVE_PRIVADA).SECRET_KEY == CLAVE_PRIVADA
    assert Settings(ENVIRONMENT="dev", SECRET_KEY=CLAVE_DE_EJEMPLO).SECRET_KEY == CLAVE_DE_EJEMPLO


def test_docker_compose_exige_la_clave_del_servidor():
    compose = yaml.safe_load((Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(encoding="utf-8"))
    entorno = compose["services"]["backend"]["environment"]
    assert any(v.startswith("SECRET_KEY=${SECRET_KEY:?") for v in entorno), entorno


@pytest.mark.asyncio
async def test_las_cartas_de_compromiso_impresas_con_la_clave_anterior_siguen_validando(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(settings, "SECRET_KEY", CLAVE_PRIVADA)
    admin = models.User(
        email=f"clave_{uuid.uuid4().hex[:10]}@test.com", password_hash="x", role="SUPER_ADMIN", estado="ACTIVO"
    )
    beneficiario = models.User(
        email=f"clave_{uuid.uuid4().hex[:10]}@test.com", password_hash="x", role="PACIENTE", estado="ACTIVO"
    )
    db_session.add_all([admin, beneficiario])
    await db_session.flush()
    paciente = models.Patient(
        user_id=beneficiario.id, nombres="Carta", ap_paterno="Compromiso", ci=f"CC{uuid.uuid4().hex[:7].upper()}",
        fecha_nac=date(1990, 1, 1), tipo_sangre="O+", estado="ACTIVO", depto="La Paz", monto_aporte_comprometido=150,
    )
    db_session.add(paciente)
    await db_session.commit()
    token = security.create_access_token(subject=admin.id, expires_delta=security.access_token_lifetime(admin.role))
    sesion = {"Authorization": f"Bearer {token}"}

    def validar(firma):
        return client.get(f"/patients/validate-commitment-code/P{paciente.id}-150-{firma}", headers=sesion)

    firma_anterior = _firma_compromiso(paciente.id, 150, CLAVE_DE_EJEMPLO)
    firma_nueva = _firma_compromiso(paciente.id, 150, CLAVE_PRIVADA)

    anterior = await validar(firma_anterior)
    assert anterior.status_code == 200, anterior.text
    assert anterior.json()["valid"] is True
    nueva = await validar(firma_nueva)
    assert nueva.status_code == 200, nueva.text

    adulterada = next(f for f in ("0000", "FFFF") if f not in (firma_anterior, firma_nueva))
    assert (await validar(adulterada)).status_code == 400
