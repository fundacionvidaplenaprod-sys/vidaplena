"""Sesión de la app del beneficiario: dura 6 meses para PACIENTE y se renueva cada vez que abre la app; el personal
sigue con 2 horas y no la renueva. Cuando vence, el token no es válido o la cuenta se desactivó, la API responde 401
para que el portal vuelva al login."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app import models
from app.core import security
from app.core.config import settings


async def _usuario(db, role: str, *, estado: str = "ACTIVO", password: str = "Clave2026!") -> models.User:
    user = models.User(
        email=f"sesion_{uuid.uuid4().hex[:10]}@test.com",
        password_hash=security.hash_password(password),
        role=role,
        estado=estado,
    )
    db.add(user)
    await db.flush()
    return user


def _vence_en(token: str) -> timedelta:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    return datetime.fromtimestamp(payload["exp"], tz=timezone.utc) - datetime.now(timezone.utc)


async def _ingresar(client, user, password: str = "Clave2026!"):
    return await client.post("/login/access-token", data={"username": user.email, "password": password})


@pytest.mark.asyncio
async def test_la_sesion_del_beneficiario_dura_6_meses(client, db_session):
    user = await _usuario(db_session, "PACIENTE")

    res = await _ingresar(client, user)

    assert res.status_code == 200, res.text
    vence = _vence_en(res.json()["access_token"])
    assert timedelta(days=180) - timedelta(minutes=1) < vence <= timedelta(days=180)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["SUPER_ADMIN", "REGISTRADOR", "EVALUADOR_SOCIAL"])
async def test_la_sesion_del_personal_sigue_durando_2_horas(client, db_session, role):
    user = await _usuario(db_session, role)

    res = await _ingresar(client, user)

    assert res.status_code == 200, res.text
    vence = _vence_en(res.json()["access_token"])
    assert timedelta(minutes=119) < vence <= timedelta(minutes=120)


def test_el_autoregistro_entrega_la_sesion_del_beneficiario():
    assert security.access_token_lifetime("PACIENTE") == timedelta(days=settings.PATIENT_ACCESS_TOKEN_EXPIRE_DAYS)
    assert security.access_token_lifetime(None) == timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)


@pytest.mark.asyncio
async def test_con_la_sesion_vencida_la_api_pide_ingresar_de_nuevo(client, db_session):
    user = await _usuario(db_session, "PACIENTE")
    vencido = security.create_access_token(subject=user.id, expires_delta=timedelta(seconds=-1))

    res = await client.get("/users/me", headers={"Authorization": f"Bearer {vencido}"})

    assert res.status_code == 401
    assert res.json()["detail"] == "Su sesión terminó. Ingrese de nuevo."
    assert res.headers["www-authenticate"] == "Bearer"


@pytest.mark.asyncio
async def test_un_token_alterado_o_de_un_usuario_borrado_tambien_cierra_la_sesion(client, db_session):
    otro_secreto = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "otra-clave", algorithm="HS256"
    )
    res = await client.get("/users/me", headers={"Authorization": f"Bearer {otro_secreto}"})
    assert res.status_code == 401

    borrado = security.create_access_token(subject=999_999_999, expires_delta=timedelta(hours=1))
    res = await client.get("/users/me", headers={"Authorization": f"Bearer {borrado}"})
    assert res.status_code == 401
    assert res.json()["detail"] == "Su sesión terminó. Ingrese de nuevo."


@pytest.mark.asyncio
async def test_desactivar_la_cuenta_corta_la_sesion_abierta_del_beneficiario(client, db_session):
    user = await _usuario(db_session, "PACIENTE")
    token = (await _ingresar(client, user)).json()["access_token"]
    cabecera = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/users/me", headers=cabecera)).status_code == 200

    user.estado = "INACTIVO"
    await db_session.flush()

    res = await client.get("/users/me", headers=cabecera)
    assert res.status_code == 401
    assert res.json()["detail"] == "Su cuenta está desactivada. Comuníquese con la Fundación."


@pytest.mark.asyncio
async def test_una_cuenta_desactivada_no_puede_ingresar(client, db_session):
    user = await _usuario(db_session, "PACIENTE", estado="INACTIVO")

    res = await _ingresar(client, user)
    assert res.status_code == 403
    assert res.json()["detail"] == "Su cuenta está desactivada. Comuníquese con la Fundación."

    # Con la contraseña equivocada no revela que la cuenta existe.
    res = await _ingresar(client, user, password="otra")
    assert res.status_code == 401
    assert res.json()["detail"] == "Email o contraseña incorrectos"


@pytest.mark.asyncio
async def test_con_el_mismo_correo_y_clave_ingresa_a_la_cuenta_activa(client, db_session):
    """Un tutor con dos hijos usa el mismo correo y su carnet en ambas cuentas: si una está desactivada,
    ingresa a la otra."""
    inactiva = await _usuario(db_session, "PACIENTE", estado="INACTIVO")
    activa = models.User(
        email=inactiva.email, password_hash=security.hash_password("Clave2026!"), role="PACIENTE", estado="ACTIVO"
    )
    db_session.add(activa)
    await db_session.flush()

    res = await _ingresar(client, inactiva)

    assert res.status_code == 200, res.text
    payload = jwt.decode(res.json()["access_token"], settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert payload["sub"] == str(activa.id)


def _cabecera(user, vence_en: timedelta) -> dict:
    return {"Authorization": f"Bearer {security.create_access_token(subject=user.id, expires_delta=vence_en)}"}


@pytest.mark.asyncio
async def test_al_abrir_la_app_el_beneficiario_renueva_su_sesion(client, db_session):
    user = await _usuario(db_session, "PACIENTE")

    # Le quedaba un día: al abrir la app vuelve a tener 6 meses.
    res = await client.post("/login/refresh-token", headers=_cabecera(user, timedelta(days=1)))

    assert res.status_code == 200, res.text
    nuevo = res.json()["access_token"]
    assert timedelta(days=180) - timedelta(minutes=1) < _vence_en(nuevo) <= timedelta(days=180)
    me = await client.get("/users/me", headers={"Authorization": f"Bearer {nuevo}"})
    assert me.status_code == 200 and me.json()["id"] == user.id


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["SUPER_ADMIN", "REGISTRADOR"])
async def test_la_sesion_del_personal_no_se_renueva(client, db_session, role):
    user = await _usuario(db_session, role)

    res = await client.post("/login/refresh-token", headers=_cabecera(user, timedelta(minutes=30)))

    assert res.status_code == 403
    assert "access_token" not in res.text


@pytest.mark.asyncio
async def test_una_sesion_vencida_o_desactivada_no_se_renueva(client, db_session):
    user = await _usuario(db_session, "PACIENTE")
    vencida = await client.post("/login/refresh-token", headers=_cabecera(user, timedelta(seconds=-1)))
    assert vencida.status_code == 401
    assert vencida.json()["detail"] == "Su sesión terminó. Ingrese de nuevo."

    desactivado = await _usuario(db_session, "PACIENTE", estado="INACTIVO")
    res = await client.post("/login/refresh-token", headers=_cabecera(desactivado, timedelta(days=10)))
    assert res.status_code == 401
    assert res.json()["detail"] == "Su cuenta está desactivada. Comuníquese con la Fundación."

    assert (await client.post("/login/refresh-token")).status_code == 401


# --- Un teléfono a la vez ---------------------------------------------------------------------------------------

OTRO_TELEFONO = "Su cuenta se abrió en otro teléfono"


@pytest.mark.asyncio
async def test_al_ingresar_en_otro_telefono_se_cierra_la_sesion_del_primero(client, db_session):
    user = await _usuario(db_session, "PACIENTE")
    primero = {"Authorization": f"Bearer {(await _ingresar(client, user)).json()['access_token']}"}
    assert (await client.get("/users/me", headers=primero)).status_code == 200

    segundo = {"Authorization": f"Bearer {(await _ingresar(client, user)).json()['access_token']}"}

    assert (await client.get("/users/me", headers=segundo)).status_code == 200
    res = await client.get("/users/me", headers=primero)
    assert res.status_code == 401
    assert res.json()["detail"].startswith(OTRO_TELEFONO)
    # Tampoco puede renovarla para seguir dentro.
    assert (await client.post("/login/refresh-token", headers=primero)).status_code == 401


@pytest.mark.asyncio
async def test_renovar_mantiene_la_sesion_en_el_mismo_telefono(client, db_session):
    user = await _usuario(db_session, "PACIENTE")
    token = (await _ingresar(client, user)).json()["access_token"]

    nuevo = (await client.post("/login/refresh-token", headers={"Authorization": f"Bearer {token}"})).json()

    cabecera = {"Authorization": f"Bearer {nuevo['access_token']}"}
    assert (await client.get("/users/me", headers=cabecera)).status_code == 200
    sid = lambda t: jwt.decode(t, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])["sid"]
    assert sid(nuevo["access_token"]) == sid(token)


@pytest.mark.asyncio
async def test_una_sesion_de_antes_de_la_regla_la_toma_el_primer_telefono_que_abre_la_app(client, db_session):
    user = await _usuario(db_session, "PACIENTE")  # sin sesión vigente, como las cuentas de antes
    telefono_a = _cabecera(user, timedelta(days=30))  # tokens sin `sid`
    telefono_b = _cabecera(user, timedelta(days=30))
    assert (await client.get("/users/me", headers=telefono_b)).status_code == 200

    renovado = await client.post("/login/refresh-token", headers=telefono_a)

    assert renovado.status_code == 200, renovado.text
    nuevo_a = {"Authorization": f"Bearer {renovado.json()['access_token']}"}
    assert (await client.get("/users/me", headers=nuevo_a)).status_code == 200
    res = await client.get("/users/me", headers=telefono_b)
    assert res.status_code == 401
    assert res.json()["detail"].startswith(OTRO_TELEFONO)


@pytest.mark.asyncio
async def test_el_personal_puede_tener_su_sesion_abierta_en_varios_equipos(client, db_session):
    user = await _usuario(db_session, "REGISTRADOR")
    primero = {"Authorization": f"Bearer {(await _ingresar(client, user)).json()['access_token']}"}
    await _ingresar(client, user)

    assert (await client.get("/users/me", headers=primero)).status_code == 200
