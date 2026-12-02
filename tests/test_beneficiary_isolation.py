"""Aislamiento entre beneficiarios: con la sesión de un beneficiario (la app del teléfono), ninguna lectura de la API
devuelve datos de otro. Recorre TODAS las rutas GET de la aplicación, así una ruta nueva que se abra por error a los
beneficiarios hace fallar esta prueba."""
import re
import uuid
from datetime import date

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import func, select

from app import models
from app.core import security
from app.main import app

# Rutas que un beneficiario SÍ puede leer: las suyas (/me, resueltas con su sesión) y las públicas del sitio.
PERMITIDAS = {
    "/users/me",
    "/patients/me",
    "/patients/me/status",
    "/patients/me/commitment-template",
    "/contributions/me",
    "/donations/deliveries/me",
    "/donations/insulin-notices/me",
    "/donations/insulin-photos/me",
    "/social-evaluations/me",
    "/social-evaluations/me/eligibility",
    # Públicas (página de la Fundación, citas, catálogo): sin datos de beneficiarios.
    "/health",
    "/gallery/",
    "/site-assets/",
    "/site-settings/contact",
    "/appointments/config",
    "/appointments/availability",
    "/admin/complication-types/",
}

# Parámetros obligatorios de algunas rutas, para llegar a su control de permisos.
CONSULTAS = {
    "/api/director-deliveries/search": {"nombres": "{nombres}", "ap_paterno": "Aislamiento"},
    "/api/director-deliveries/beneficiaries": {"q": "{ci}"},
    "/appointments/availability": {"fecha": date.today().isoformat()},
    "/appointments/{appointment_id}/ficha.pdf": {"code": "XXXXXXXXXX"},
    "/patients/me/commitment-template": {"monto_compromiso": "150"},
}

# Registros de otras personas para las rutas con número en la dirección (el último de cada tabla).
TABLAS = {
    "delivery_id": models.Delivery,
    "lot_id": models.DonationLot,
    "distribution_id": models.InsulinDistribution,
    "referente_id": models.AssistedReferent,
    "reg_id": models.AssistedRegistration,
    "appointment_id": models.Appointment,
}


async def _beneficiario(db, nombre):
    user = models.User(
        email=f"aislamiento_{uuid.uuid4().hex[:10]}@test.com", password_hash="x", role="PACIENTE", estado="ACTIVO"
    )
    db.add(user)
    await db.flush()
    paciente = models.Patient(
        user_id=user.id, nombres=f"{nombre}{uuid.uuid4().hex[:6]}", ap_paterno="Aislamiento",
        ci=f"AI{uuid.uuid4().hex[:7].upper()}", fecha_nac=date(1990, 1, 1), tipo_sangre="O+", estado="ACTIVO",
        depto="La Paz",
    )
    db.add(paciente)
    await db.flush()
    return user, paciente


def _rutas_get():
    vistas = set()
    for ruta in app.routes:
        if isinstance(ruta, APIRoute) and "GET" in ruta.methods and ruta.path not in vistas:
            vistas.add(ruta.path)
            yield ruta.path


@pytest.mark.asyncio
async def test_un_beneficiario_no_puede_leer_datos_de_otro(client, db_session):
    user_a, ana = await _beneficiario(db_session, "Ana")
    _, berta = await _beneficiario(db_session, "Berta")
    await db_session.commit()
    token = security.create_access_token(subject=user_a.id, expires_delta=security.access_token_lifetime("PACIENTE"))
    sesion = {"Authorization": f"Bearer {token}"}
    ultimos = {k: (await db_session.execute(select(func.max(m.id)))).scalar() or 1 for k, m in TABLAS.items()}

    abiertas, fugas = [], []
    for plantilla in _rutas_get():
        ruta = plantilla
        for param in re.findall(r"{(\w+)}", plantilla):
            valor = berta.id if param in ("patient_id", "beneficiario_id") else ultimos.get(param, "X1")
            ruta = ruta.replace("{" + param + "}", str(valor))
        consulta = {k: v.format(nombres=berta.nombres, ci=berta.ci) for k, v in CONSULTAS.get(plantilla, {}).items()}

        res = await client.get(ruta, params=consulta, headers=sesion)

        if berta.ci in res.text or berta.nombres in res.text:
            fugas.append(plantilla)
        if res.status_code < 300:
            abiertas.append(plantilla)
        else:
            assert res.status_code in (403, 404), f"{plantilla}: {res.status_code} {res.text[:200]}"

    assert fugas == [], f"Estas rutas muestran datos de otro beneficiario: {fugas}"
    assert set(abiertas) <= PERMITIDAS, f"Rutas abiertas a los beneficiarios sin revisar: {set(abiertas) - PERMITIDAS}"


@pytest.mark.asyncio
async def test_su_portal_muestra_solo_su_ficha(client, db_session):
    user_a, ana = await _beneficiario(db_session, "Ana")
    _, berta = await _beneficiario(db_session, "Berta")
    await db_session.commit()
    token = security.create_access_token(subject=user_a.id, expires_delta=security.access_token_lifetime("PACIENTE"))
    sesion = {"Authorization": f"Bearer {token}"}

    propio = await client.get("/patients/me", headers=sesion)
    ajeno = await client.get(f"/patients/{berta.id}", headers=sesion)

    assert propio.status_code == 200 and propio.json()["ci"] == ana.ci
    assert ajeno.status_code == 403
    assert berta.ci not in ajeno.text
