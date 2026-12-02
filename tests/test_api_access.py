"""Acceso a la API sin sesión y por rol: ninguna escritura queda abierta a cualquiera desde internet, el catálogo de
complicaciones solo lo cambia el SUPER_ADMIN y los totales de la Fundación solo los ve el personal."""
import re
import uuid

import pytest
from fastapi.routing import APIRoute

from app import models
from app.core import security
from app.main import app

# Las únicas escrituras sin sesión: ingresar, registrarse, verificar si es beneficiario y pedir una cita.
ESCRITURAS_PUBLICAS = {
    "/login/access-token",
    "/patients/self-register",
    "/patients/check-beneficiary",
    "/appointments/book",
}


async def _sesion(db, role: str) -> dict:
    user = models.User(email=f"acceso_{uuid.uuid4().hex[:10]}@test.com", password_hash="x", role=role, estado="ACTIVO")
    db.add(user)
    await db.commit()
    token = security.create_access_token(subject=user.id, expires_delta=security.access_token_lifetime(role))
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_toda_escritura_pide_sesion_salvo_las_publicas(client):
    abiertas = []
    for ruta in app.routes:
        if not isinstance(ruta, APIRoute) or ruta.path in ESCRITURAS_PUBLICAS:
            continue
        for metodo in sorted(ruta.methods & {"POST", "PUT", "PATCH", "DELETE"}):
            # Números que no existen: aunque una ruta quedara abierta, no cambia nada.
            path = re.sub(r"{\w+}", "999999999", ruta.path)
            res = await client.request(metodo, path, json={})
            if res.status_code != 401:
                abiertas.append(f"{metodo} {ruta.path} → {res.status_code}")
    assert abiertas == [], f"Escrituras abiertas sin sesión: {abiertas}"


@pytest.mark.asyncio
async def test_el_catalogo_de_complicaciones_solo_lo_cambia_el_super_admin(client, db_session):
    codigo = f"PRUEBA_{uuid.uuid4().hex[:6].upper()}"
    nuevo = {"code": codigo, "description": "Complicación de prueba"}
    beneficiario = await _sesion(db_session, "PACIENTE")
    registrador = await _sesion(db_session, "REGISTRADOR")
    admin = await _sesion(db_session, "SUPER_ADMIN")

    assert (await client.post("/admin/complication-types/", json=nuevo)).status_code == 401
    assert (await client.post("/admin/complication-types/", json=nuevo, headers=beneficiario)).status_code == 403
    assert (await client.post("/admin/complication-types/", json=nuevo, headers=registrador)).status_code == 403

    creada = await client.post("/admin/complication-types/", json=nuevo, headers=admin)
    assert creada.status_code == 201, creada.text
    try:
        # Leer el catálogo sigue siendo público.
        assert (await client.get(f"/admin/complication-types/{codigo}")).status_code == 200
        cambio = {"description": "Cambiada"}
        assert (await client.put(f"/admin/complication-types/{codigo}", json=cambio)).status_code == 401
        assert (await client.put(f"/admin/complication-types/{codigo}", json=cambio, headers=beneficiario)).status_code == 403
        assert (await client.delete(f"/admin/complication-types/{codigo}")).status_code == 401
        assert (await client.delete(f"/admin/complication-types/{codigo}", headers=beneficiario)).status_code == 403
        assert (await client.get(f"/admin/complication-types/{codigo}")).json()["description"] == "Complicación de prueba"
    finally:
        assert (await client.delete(f"/admin/complication-types/{codigo}", headers=admin)).status_code == 204
    assert (await client.get(f"/admin/complication-types/{codigo}")).status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("ruta", ["/reports/population", "/reports/inventory"])
async def test_los_totales_de_la_fundacion_son_solo_para_el_personal(client, db_session, ruta):
    assert (await client.get(ruta, headers=await _sesion(db_session, "PACIENTE"))).status_code == 403
    assert (await client.get(ruta, headers=await _sesion(db_session, "RESPONSABLE_DEPARTAMENTAL"))).status_code == 403
    for role in ("SUPER_ADMIN", "REGISTRADOR"):
        res = await client.get(ruta, headers=await _sesion(db_session, role))
        assert res.status_code == 200, f"{role}: {res.text[:200]}"
