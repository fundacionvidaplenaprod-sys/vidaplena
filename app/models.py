from datetime import date, datetime
from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, DateTime,
    ForeignKey, Integer, Numeric, String, Text, Time, UniqueConstraint,
    func, Float
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import relationship
from app.db import Base

class PatientState(Base):
    __tablename__ = "patient_states"
    code = Column(Text, primary_key=True)

class PreregisteredBeneficiary(Base):
    """
    Padrón de beneficiarios ya conocidos por la Fundación (importado de
    pacientes.csv), usado para validar el autoregistro público de pacientes.
    """
    __tablename__ = "preregistered_beneficiaries"

    id = Column(BigInteger, primary_key=True)
    nombres = Column(String(120), nullable=False)
    ap_paterno = Column(String(80), nullable=True)
    ap_materno = Column(String(80), nullable=True)
    depto = Column(String(80), nullable=True)
    matched_patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True)
    email = Column(postgresql.CITEXT(), unique=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    role = Column(String(40), nullable=False)
    estado = Column(String(20), nullable=False, default="ACTIVO")
    # Solo aplica (y se exige) para RESPONSABLE_DEPARTAMENTAL: departamento al
    # que queda acotada su visibilidad. Texto libre, igual que Patient.depto,
    # pero validado contra core.departamentos.DEPARTAMENTOS en la capa de API.
    depto_asignado = Column(String(80), nullable=True)
    last_login = Column(DateTime(timezone=True))
    # Solo PACIENTE: la sesión abierta vigente (un teléfono a la vez). Cada ingreso la reemplaza y la sesión de
    # cualquier otro teléfono deja de valer (ver security.nueva_sesion y deps.get_current_user).
    session_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint(
            "role IN ('SUPER_ADMIN','REGISTRADOR','PACIENTE','EVALUADOR_SOCIAL',"
            "'RESPONSABLE_DEPARTAMENTAL','COORDINADOR_NACIONAL')",
            name="ck_users_role",
        ),
    )

    patient = relationship(
        "Patient", back_populates="user", uselist=False,
        foreign_keys="Patient.user_id",
    )

class Patient(Base):
    __tablename__ = "patients"

    id = Column(BigInteger, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), unique=True)
    ci = Column(String(32), unique=True, nullable=True)
    nombres = Column(String(120), nullable=False)
    ap_paterno = Column(String(80), nullable=False)
    ap_materno = Column(String(80))
    fecha_nac = Column(Date, nullable=False)
    
    # Datos Físicos
    peso = Column(Numeric(5, 2))
    altura = Column(Numeric(5, 2))
    imc = Column(Numeric(5, 2))
    tipo_sangre = Column(String(8))
    genero = Column(String(20), nullable=True) 
    seguro_medico = Column(String(100), nullable=True)

    # Ubicación
    depto = Column(String(80))
    municipio = Column(String(80))
    zona = Column(String(120))
    direccion = Column(Text)
    email = Column(String(160))
    tel_contacto = Column(String(40))
    tel_referencia = Column(String(40))

    # Estado del Sistema
    estado = Column(String(32), ForeignKey("patient_states.code"), nullable=False, default="PENDIENTE_DOC")
    
    # --- 📂 NUEVO: DOCUMENTACIÓN DIGITAL (LINKS FIREBASE) ---
    # Estos campos guardan la URL que nos devuelve Firebase
    url_ci_paciente = Column(String(500), nullable=True)        # Punto 5.2
    url_certificado_medico = Column(String(500), nullable=True) # Punto 5.2
    url_foto_paciente = Column(String(500), nullable=True)      # Punto 5.2
    url_declaracion_aporte = Column(String(500), nullable=True) # Punto 5.3
    monto_aporte_comprometido = Column(Numeric(12, 2), nullable=True)
    
    # Opcionales (Solo si tiene tutor)
    url_ci_tutor = Column(String(500), nullable=True)           # Punto 5.2
    url_foto_tutor = Column(String(500), nullable=True)         # Punto 5.2

    # Evaluación Socioeconómica
    exonerado_aporte = Column(Boolean, nullable=False, default=False)

    # --- Exoneración por cargo (incentivo a Responsables Departamentales) ---
    # Deliberadamente separada de `exonerado_aporte`: esa la escribe la
    # evaluación socioeconómica en CADA revisión (incluido ponerla en False),
    # así que reutilizarla haría que la próxima reevaluación le borrara en
    # silencio la exoneración al responsable. Son dos causas distintas —
    # vulnerabilidad vs. cargo— y los reportes las muestran por separado.
    exonerado_por_cargo = Column(Boolean, nullable=False, default=False)
    # Cuenta de personal del responsable a la que está atada la exoneración.
    # Es el vínculo que permite revocarla sola cuando deja el cargo: la cuenta
    # de staff y la ficha de beneficiario son entidades distintas.
    exonerado_cargo_user_id = Column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    exonerado_cargo_motivo = Column(Text, nullable=True)
    # Auditoría: qué SUPER_ADMIN la autorizó y cuándo.
    exonerado_cargo_por = Column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    exonerado_cargo_at = Column(DateTime(timezone=True), nullable=True)
    # ACTIVO | SUSPENDIDO. SUSPENDIDO = depurado por falsedad en su evaluación
    # (rechazo Nivel 2): bloquea permanentemente el envío de nuevas
    # evaluaciones hasta que un SUPER_ADMIN lo reactive explícitamente.
    estado_beneficio = Column(String(20), nullable=False, default="ACTIVO")
    # Cooldown temporal (rechazo Nivel 1, estándar): no puede volver a enviar
    # una evaluación socioeconómica hasta esta fecha.
    evaluacion_bloqueada_hasta = Column(Date, nullable=True)

    # Auditoría
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    @property
    def edad_calc(self) -> int:
        today = date.today()
        return today.year - self.fecha_nac.year - ((today.month, today.day) < (self.fecha_nac.month, self.fecha_nac.day))

    # Relaciones
    user = relationship("User", back_populates="patient", foreign_keys=[user_id])
    exonerado_cargo_user = relationship("User", foreign_keys=[exonerado_cargo_user_id])
    exonerado_cargo_autor = relationship("User", foreign_keys=[exonerado_cargo_por])
    tutor = relationship("Tutor", back_populates="patient", uselist=False, cascade="all, delete-orphan")
    medical = relationship("PatientMedical", back_populates="patient", uselist=False, cascade="all, delete-orphan")
    complications = relationship("PatientComplication", back_populates="patient", cascade="all, delete-orphan")
    treatments = relationship("PatientTreatment", back_populates="patient", cascade="all, delete-orphan")
    contributions = relationship("MonthlyContribution", back_populates="patient", cascade="all, delete-orphan")
    
    # NOTA: Si ya no vas a usar tablas separadas para documentos, puedes comentar o borrar estas:
    # documents = relationship("PatientDocument", back_populates="patient", cascade="all, delete-orphan")
    # pledges = relationship("VoluntaryPledge", back_populates="patient", cascade="all, delete-orphan")
    
    # passive_deletes=True: estas FK ya tienen ON DELETE CASCADE en la BD
    # (nullable=False del lado hijo), así que el ORM no debe intentar
    # desasociarlas poniendo su patient_id en NULL al borrar el paciente
    # (eso violaría la restricción NOT NULL) — se deja que la BD cascadee.
    allocations = relationship("DonationAllocation", back_populates="patient", passive_deletes=True)
    deliveries = relationship("Delivery", back_populates="patient", passive_deletes=True)
    social_evaluation = relationship("SocialEvaluation", back_populates="patient", uselist=False, passive_deletes=True)


class PatientStatusEvent(Base):
    __tablename__ = "patient_status_events"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    old_state = Column(String(32), nullable=False)
    new_state = Column(String(32), nullable=False)
    observacion = Column(Text)
    payload = Column(postgresql.JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    patient = relationship("Patient")
    user = relationship("User")

class Tutor(Base):
    __tablename__ = "tutors"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), unique=True)
    nombres = Column(String(120), nullable=False)
    apellidos = Column(String(160), nullable=False)
    ci = Column(String(32), nullable=False)
    parentesco = Column(String(50), nullable=True)
    
    direccion = Column(Text)
    telefonos = Column(String(160))
    telef_celular = Column(String(40), nullable=True)
    email = Column(String(160))
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    patient = relationship("Patient", back_populates="tutor")

class PatientMedical(Base):
    __tablename__ = "patient_medical"

    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), primary_key=True)
    tipo_diabetes = Column(String(50), nullable=False)
    tiempo_enfermedad = Column(String(50))
    
    fecha_diagnostico = Column(Date, nullable=True)
    hospital_tratante = Column(String(120), nullable=True)
    peso_kg = Column(Float, nullable=True)
    talla_cm = Column(Float, nullable=True)
    alergias = Column(Text, nullable=True)

    notas = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    patient = relationship("Patient", back_populates="medical")

class ComplicationType(Base):
    __tablename__ = "complication_types"
    code = Column(Text, primary_key=True)
    name = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)

class PatientComplication(Base):
    __tablename__ = "patient_complications"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    complication_code = Column(Text, ForeignKey("complication_types.code"), nullable=False)
    detalle = Column(Text)

    patient = relationship("Patient", back_populates="complications")
    complication = relationship("ComplicationType")

class PatientTreatment(Base):
    __tablename__ = "patient_treatments"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    
    # 👋 ADIÓS a la columna 'tipo' y al CheckConstraint
    nombre = Column(String(120), nullable=False) # Aquí se guardará "Glargina", "Lispro", etc.
    
    # 👇 Reemplazamos mañana/tarde/noche por la dosis diaria total
    dosis_diaria = Column(Float, default=0.0)

    dosis = Column(String(80))
    frecuencia = Column(String(80))
    tiempo_uso_meses = Column(Integer, nullable=True)
    tiempo_uso_anios = Column(Integer, nullable=True)

    patient = relationship("Patient", back_populates="treatments")

class MonthlyContribution(Base):
    __tablename__ = "monthly_contributions"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    periodo = Column(String(7), nullable=False)
    fecha_pago = Column(Date, nullable=False)
    monto = Column(Numeric(12, 2), nullable=False)
    # NULL cuando metodo_pago == "EFECTIVO" (pago en campo, sin voucher/QR digital).
    url_comprobante = Column(Text, nullable=True)
    metodo_pago = Column(String(20), nullable=False, server_default="VOUCHER")
    estado = Column(String(20), nullable=False)
    observacion_admin = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("patient_id", "periodo", name="uq_contrib_patient_periodo"),
        CheckConstraint("estado IN ('DECLARADO','OBSERVADO','ACEPTADO')", name="ck_contrib_estado"),
        CheckConstraint("metodo_pago IN ('VOUCHER','EFECTIVO')", name="ck_contrib_metodo_pago"),
        CheckConstraint("metodo_pago = 'EFECTIVO' OR url_comprobante IS NOT NULL", name="ck_contrib_efectivo_sin_comprobante"),
    )

    patient = relationship("Patient", back_populates="contributions")

class Donation(Base):
    __tablename__ = "donations"

    id = Column(BigInteger, primary_key=True)
    tipo = Column(String(16), nullable=False)
    nombre_generico = Column(String(160))
    marca = Column(String(120))
    nombre_comercial = Column(String(160))
    presentacion = Column(String(120))
    # UI por envase (presentación en ml x concentración): es lo que usa el reparto.
    factor_conversion = Column(Float, default=1.0)
    # Del Excel de la donación (packing list): volumen del envase y UI por ml (U100 = 100).
    presentacion_ml = Column(Float, nullable=True)
    concentracion_ui_ml = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("tipo IN ('MED','INSULINA','INSUMO')", name="ck_donations_tipo"),
    )

    lots = relationship("DonationLot", back_populates="donation", cascade="all, delete-orphan")


class DonationIntake(Base):
    """Un ingreso al almacén: el Excel de una donación (packing list) cargado de una vez."""

    __tablename__ = "donation_intakes"

    id = Column(BigInteger, primary_key=True)
    archivo = Column(String(255), nullable=False)
    # Huella del archivo: el mismo Excel no se puede ingresar dos veces.
    sha256 = Column(String(64), nullable=False, unique=True)
    filas = Column(Integer, nullable=False)
    envases = Column(Integer, nullable=False)
    ui_total = Column(Float, nullable=False)
    created_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    created_by = relationship("User")
    lots = relationship("DonationLot", back_populates="intake")


class DonationLot(Base):
    __tablename__ = "donation_lots"

    id = Column(BigInteger, primary_key=True)
    donation_id = Column(BigInteger, ForeignKey("donations.id", ondelete="CASCADE"), nullable=False)
    intake_id = Column(BigInteger, ForeignKey("donation_intakes.id", ondelete="SET NULL"), nullable=True)
    lote = Column(String(80))
    fecha_venc = Column(Date)
    cantidad_total = Column(Integer, nullable=False)
    cantidad_disponible = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    donation = relationship("Donation", back_populates="lots")
    intake = relationship("DonationIntake", back_populates="lots")
    allocations = relationship("DonationAllocation", back_populates="lot", cascade="all, delete-orphan")
    movements = relationship("StockMovement", back_populates="lot", cascade="all, delete-orphan")

class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(BigInteger, primary_key=True)
    lot_id = Column(BigInteger, ForeignKey("donation_lots.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(10), nullable=False)
    cantidad = Column(Integer, nullable=False)
    referencia = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("tipo IN ('ENTRADA','SALIDA')", name="ck_stock_movement_tipo"),
    )

    lot = relationship("DonationLot", back_populates="movements")

class DonationAllocation(Base):
    __tablename__ = "donation_allocations"

    id = Column(BigInteger, primary_key=True)
    lot_id = Column(BigInteger, ForeignKey("donation_lots.id", ondelete="CASCADE"), nullable=False)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    cantidad_sugerida = Column(Integer, nullable=False)
    cantidad_ajustada = Column(Integer)
    estado = Column(String(20), nullable=False)
    autor_ajuste = Column(BigInteger, ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("estado IN ('BORRADOR','CONSOLIDADO')", name="ck_alloc_estado"),
    )

    lot = relationship("DonationLot", back_populates="allocations")
    patient = relationship("Patient", back_populates="allocations")
    deliveries = relationship("Delivery", back_populates="allocation", cascade="all, delete-orphan")

class Delivery(Base):
    __tablename__ = "deliveries"

    id = Column(BigInteger, primary_key=True)
    allocation_id = Column(BigInteger, ForeignKey("donation_allocations.id", ondelete="CASCADE"), nullable=False)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    fecha_entrega = Column(Date, nullable=False)
    cantidad_entregada = Column(Integer, nullable=False)
    url_constancia_pdf = Column(Text)
    estado = Column(String(24), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("estado IN ('PENDIENTE_CARGA','CARGADA','VALIDADA')", name="ck_delivery_estado"),
    )

    allocation = relationship("DonationAllocation", back_populates="deliveries")
    patient = relationship("Patient", back_populates="deliveries")


# --- Reparto de insulina del almacén ------------------------------------------------------------
# Se calcula con el mismo motor y las mismas reglas que el reporte de distribución, sobre el stock del
# almacén. Queda en BORRADOR, se ajusta solo con intercambios equivalentes entre dos beneficiarios y, al
# consolidarse, descuenta el stock. Un borrador reemplazado por un cálculo nuevo queda DESCARTADO.
INSULIN_DISTRIBUTION_ESTADOS = ("BORRADOR", "CONSOLIDADO", "DESCARTADO")


class InsulinDistribution(Base):
    __tablename__ = "insulin_distributions"

    id = Column(BigInteger, primary_key=True)
    estado = Column(String(16), nullable=False, default="BORRADOR")
    dias = Column(Integer, nullable=False)
    # Resultado del motor tal como se muestra (mismo formato que el reporte), al día con los intercambios.
    resultado = Column(postgresql.JSONB, nullable=False)
    # Lo que propuso el motor, sin intercambios: [{beneficiario_id, insulina, lot_id, envases}].
    propuesta = Column(postgresql.JSONB, nullable=False)
    # Stock con el que se calculó (lote -> envases disponibles): si cambia, hay que volver a calcular.
    stock_calculado = Column(postgresql.JSONB, nullable=False)
    created_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    consolidated_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    consolidated_at = Column(DateTime(timezone=True), nullable=True)
    discarded_at = Column(DateTime(timezone=True), nullable=True)
    # Indicaciones para los beneficiarios que acompañan el aviso del portal (p. ej. qué llevar al recogerla).
    aviso_mensaje = Column(Text, nullable=True)
    # Ventana de entrega del aviso («del 1 de … al 10 de …»): el día y la hora los coordina cada beneficiario con
    # el(la) responsable de su departamento.
    entrega_desde = Column(Date, nullable=True)
    entrega_hasta = Column(Date, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "estado IN (" + ",".join(f"'{e}'" for e in INSULIN_DISTRIBUTION_ESTADOS) + ")",
            name="ck_insulin_distribution_estado",
        ),
    )

    created_by = relationship("User", foreign_keys=[created_by_id])
    consolidated_by = relationship("User", foreign_keys=[consolidated_by_id])
    items = relationship(
        "InsulinDistributionItem", back_populates="distribution", cascade="all, delete-orphan",
        order_by="InsulinDistributionItem.id",
    )
    swaps = relationship(
        "InsulinDistributionSwap", back_populates="distribution", cascade="all, delete-orphan",
        order_by="InsulinDistributionSwap.id",
    )


class InsulinDistributionItem(Base):
    """Envases de un lote que recibe un beneficiario para uno de sus tratamientos."""

    __tablename__ = "insulin_distribution_items"

    id = Column(BigInteger, primary_key=True)
    distribution_id = Column(BigInteger, ForeignKey("insulin_distributions.id", ondelete="CASCADE"), nullable=False)
    # Identificador del motor: id de la ficha, o el id del Registro Asistido en negativo.
    beneficiario_id = Column(BigInteger, nullable=False)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    assisted_registration_id = Column(
        BigInteger, ForeignKey("assisted_registrations.id", ondelete="SET NULL"), nullable=True
    )
    insulina = Column(String(40), nullable=False)  # la del tratamiento (un sustituto trae otra en el lote)
    lot_id = Column(BigInteger, ForeignKey("donation_lots.id", ondelete="RESTRICT"), nullable=False)
    envases = Column(Integer, nullable=False)
    ui = Column(Float, nullable=False)

    __table_args__ = (
        UniqueConstraint("distribution_id", "beneficiario_id", "insulina", "lot_id", name="uq_insulin_distribution_item"),
        CheckConstraint("envases > 0", name="ck_insulin_distribution_item_envases"),
    )

    distribution = relationship("InsulinDistribution", back_populates="items")
    lot = relationship("DonationLot")


class InsulinDistributionSwap(Base):
    """Intercambio equivalente: A entrega `envases_a` del lote A a B y recibe `envases_b` del lote B (mismas UI)."""

    __tablename__ = "insulin_distribution_swaps"

    id = Column(BigInteger, primary_key=True)
    distribution_id = Column(BigInteger, ForeignKey("insulin_distributions.id", ondelete="CASCADE"), nullable=False)
    beneficiario_a = Column(BigInteger, nullable=False)
    insulina_a = Column(String(40), nullable=False)
    lot_a_id = Column(BigInteger, ForeignKey("donation_lots.id", ondelete="RESTRICT"), nullable=False)
    envases_a = Column(Integer, nullable=False)
    beneficiario_b = Column(BigInteger, nullable=False)
    insulina_b = Column(String(40), nullable=False)
    lot_b_id = Column(BigInteger, ForeignKey("donation_lots.id", ondelete="RESTRICT"), nullable=False)
    envases_b = Column(Integer, nullable=False)
    ui = Column(Float, nullable=False)
    created_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    distribution = relationship("InsulinDistribution", back_populates="swaps")
    created_by = relationship("User")


class InsulinDistributionNotice(Base):
    """Aviso en el Portal del Beneficiario: al consolidar un reparto, cada beneficiario con ficha ve cuánta
    insulina le corresponde. El Registro Asistido no tiene portal (se le avisa por su persona referente)."""

    __tablename__ = "insulin_distribution_notices"

    id = Column(BigInteger, primary_key=True)
    distribution_id = Column(BigInteger, ForeignKey("insulin_distributions.id", ondelete="CASCADE"), nullable=False)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    # Cuándo el beneficiario marcó «Entendido» en su portal.
    visto_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (UniqueConstraint("distribution_id", "patient_id", name="uq_insulin_distribution_notice"),)

    distribution = relationship("InsulinDistribution")


INSULIN_CONTROL_PHOTO_TIPOS = ("envases", "hba1c")
INSULIN_CONTROL_PHOTO_ESTADOS = ("PENDIENTE", "APROBADA", "OBSERVADA")


class InsulinControlPhoto(Base):
    """Foto de control que el beneficiario sube desde su portal, cuando quiera (no hace falta un reparto): `envases`,
    sus insulinas ya usadas (envases vacíos de la entrega anterior, reglamento art. 17 b), o `hba1c`, su último
    resultado de hemoglobina glucosilada (art. 8; imagen o PDF). El SUPER_ADMIN la aprueba u observa (con el motivo).

    Cuenta la más reciente de cada tipo. Mientras está por revisar u observada, una foto nueva la reemplaza; una
    aprobada queda en el historial y la siguiente (para la próxima entrega) es otro registro. `notice_id` es el aviso
    de reparto que tenía vigente cuando la subió, si tenía uno."""

    __tablename__ = "insulin_control_photos"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    notice_id = Column(BigInteger, ForeignKey("insulin_distribution_notices.id", ondelete="SET NULL"), nullable=True)
    tipo = Column(String(16), nullable=False)
    url = Column(Text, nullable=False)
    subida_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    estado = Column(String(16), nullable=False, default="PENDIENTE", server_default="PENDIENTE")
    observacion = Column(Text, nullable=True)
    revisada_at = Column(DateTime(timezone=True), nullable=True)
    revisada_por_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "tipo IN (" + ",".join(f"'{t}'" for t in INSULIN_CONTROL_PHOTO_TIPOS) + ")",
            name="ck_insulin_control_photo_tipo",
        ),
        CheckConstraint(
            "estado IN (" + ",".join(f"'{e}'" for e in INSULIN_CONTROL_PHOTO_ESTADOS) + ")",
            name="ck_insulin_control_photo_estado",
        ),
    )

    revisada_por = relationship("User", foreign_keys=[revisada_por_id], lazy="selectin")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(BigInteger, primary_key=True)
    actor_id = Column(BigInteger, ForeignKey("users.id"))
    entidad = Column(Text, nullable=False)
    entidad_id = Column(BigInteger, nullable=False)
    accion = Column(Text, nullable=False)
    payload = Column(postgresql.JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    actor = relationship("User")

# --- Registro Asistido por Situación Excepcional ------------------------------------------------
# Reglamento especial: personas en centros de acogida, recintos penitenciarios, situación de calle,
# etc. Ningún dato personal es obligatorio y no se piden documentos; la persona se identifica con un
# Código Interno de Registro. Es una tabla aparte de `patients` a propósito: no tienen usuario, no
# aportan, no se evalúan socioeconómicamente y no entran en los reportes de aportes ni morosos.
ASSISTED_ENTIDAD_TIPOS = (
    "CENTRO_ACOGIDA", "RECINTO_PENITENCIARIO", "CENTRO_REINTEGRACION", "HOGAR_ALBERGUE",
    "ASILO_LARGA_ESTANCIA", "CENTRO_ESPECIALIZADO", "CASA_REFUGIO", "COMUNIDAD", "SITUACION_CALLE", "OTRO",
)
# Vínculo de la persona referente con el beneficiario: es obligatorio, no admite «no se sabe».
ASSISTED_REFERENTE_VINCULOS = ("FAMILIAR", "CONOCIDO", "REFERIDO_POR_TERCEROS", "AMISTAD")
ASSISTED_TIPOS_DIABETES = ("Tipo 1", "Tipo 2", "Gestacional", "Otra")
ASSISTED_RANGOS_EDAD = ("0-11", "12-17", "18-59", "60+")
ASSISTED_ESTADOS = ("ACTIVO", "DENEGADO", "CESADO")
ASSISTED_CESE_CAUSAS = ("FALLECIMIENTO", "RENUNCIA", "SIN_NECESIDAD", "TRASLADO_REGIMEN_ORDINARIO", "FALTA_GRAVE")
ASSISTED_RECEPTOR_TIPOS = ("PERSONA", "PERSONA_REFERENTE", "PERSONAL_SALUD", "OTRO_MEDIO")
ASSISTED_CONSTANCIA_TIPOS = ("FIRMA", "HUELLA", "CONFIRMACION", "TESTIMONIO_PERSONAL", "NINGUNA")


def _in_list(column: str, values) -> str:
    return f"{column} IS NULL OR {column} IN (" + ",".join(f"'{v}'" for v in values) + ")"


class AssistedReferent(Base):
    """
    Persona referente: la que recibe la insulina para entregarla a la persona asistida. Una misma
    persona puede ser referente de varios beneficiarios (p. ej. el contacto de varios reos), por eso es
    una tabla aparte. Nombre completo, C.I., teléfono y una foto personal para identificarse son
    obligatorios al registrarla (los exige la API; en la base son nulos solo para los registros
    anteriores a este requisito).
    """
    __tablename__ = "assisted_referents"

    id = Column(BigInteger, primary_key=True)
    nombre_completo = Column(String(160), nullable=False)
    ci = Column(String(32), nullable=True)
    telefono = Column(String(40), nullable=True)
    foto_url = Column(Text, nullable=True)
    created_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AssistedRegistration(Base):
    __tablename__ = "assisted_registrations"

    id = Column(BigInteger, primary_key=True)
    # Código Interno de Registro (RA-00001): con él se identifica a la persona en todas las operaciones.
    codigo = Column(String(20), unique=True, nullable=True)
    estado = Column(String(20), nullable=False, default="ACTIVO")

    # Todos los datos de la persona son opcionales (Art. 9). No hay campos para documentos, tutor,
    # causa del acogimiento ni de la privación de libertad: no se deben recabar.
    nombre = Column(String(160), nullable=True)  # nombre completo, apodo o iniciales
    rango_edad = Column(String(10), nullable=True)
    edad_aproximada = Column(Integer, nullable=True)
    depto = Column(String(80), nullable=True)
    municipio = Column(String(120), nullable=True)
    ciudad_localidad = Column(String(120), nullable=True)
    # Datos complementarios, todos opcionales.
    ci = Column(String(32), nullable=True)
    fecha_nacimiento = Column(Date, nullable=True)
    tipo_diabetes = Column(String(20), nullable=True)
    anios_diabetes = Column(Integer, nullable=True)
    complicaciones_otras = Column(String(500), nullable=True)  # complicaciones u otras enfermedades

    entidad_nombre = Column(String(200), nullable=True)
    entidad_tipo = Column(String(30), nullable=True)
    # Persona referente (obligatoria en los registros nuevos) y su vínculo con el beneficiario.
    referente_id = Column(BigInteger, ForeignKey("assisted_referents.id", ondelete="SET NULL"), nullable=True)
    referente_vinculo = Column(String(30), nullable=True)

    insumos_requeridos = Column(String(500), nullable=True)
    urgente = Column(Boolean, nullable=False, default=False)  # necesidad médica inmediata (Art. 11 IV)

    buen_uso_comunicado_at = Column(DateTime(timezone=True), nullable=True)  # Art. 13
    buen_uso_comunicado_por_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    motivo_denegacion = Column(Text, nullable=True)  # Art. 11 III: solo por ausencia de necesidad
    cese_causa = Column(String(30), nullable=True)  # Art. 23
    cese_detalle = Column(Text, nullable=True)
    cese_at = Column(DateTime(timezone=True), nullable=True)
    # Tránsito al registro ordinario (Art. 24): ficha a la que pasó la persona, si ya existe.
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)

    # Revisión periódica de vigencia, al menos semestral (Art. 20 c).
    ultima_revision_at = Column(DateTime(timezone=True), nullable=True)
    ultima_revision_por_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    registrado_por_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    referente = relationship("AssistedReferent")
    treatments = relationship(
        "AssistedTreatment", back_populates="registration", cascade="all, delete-orphan", order_by="AssistedTreatment.id"
    )
    deliveries = relationship(
        "AssistedDelivery", back_populates="registration", cascade="all, delete-orphan",
        order_by="AssistedDelivery.fecha.desc(), AssistedDelivery.id.desc()",
    )

    __table_args__ = (
        CheckConstraint(_in_list("entidad_tipo", ASSISTED_ENTIDAD_TIPOS), name="ck_assisted_entidad_tipo"),
        CheckConstraint(_in_list("referente_vinculo", ASSISTED_REFERENTE_VINCULOS), name="ck_assisted_referente_vinculo"),
        CheckConstraint(_in_list("rango_edad", ASSISTED_RANGOS_EDAD), name="ck_assisted_rango_edad"),
        CheckConstraint(_in_list("tipo_diabetes", ASSISTED_TIPOS_DIABETES), name="ck_assisted_tipo_diabetes"),
        CheckConstraint(_in_list("cese_causa", ASSISTED_CESE_CAUSAS), name="ck_assisted_cese_causa"),
        CheckConstraint("estado IN (" + ",".join(f"'{v}'" for v in ASSISTED_ESTADOS) + ")", name="ck_assisted_estado"),
    )


class AssistedTreatment(Base):
    """Insulina que usa la persona, según lo informado por quien administra el tratamiento."""
    __tablename__ = "assisted_treatments"

    id = Column(BigInteger, primary_key=True)
    registration_id = Column(BigInteger, ForeignKey("assisted_registrations.id", ondelete="CASCADE"), nullable=False)
    insulina = Column(String(120), nullable=False)
    dosis_diaria = Column(Float, nullable=True)

    registration = relationship("AssistedRegistration", back_populates="treatments")


class AssistedDelivery(Base):
    """Entrega de insumos a una persona asistida (Art. 14): fecha, insumo y cantidad, por Código Interno."""
    __tablename__ = "assisted_deliveries"

    id = Column(BigInteger, primary_key=True)
    registration_id = Column(BigInteger, ForeignKey("assisted_registrations.id", ondelete="CASCADE"), nullable=False)
    fecha = Column(Date, nullable=False, default=func.current_date())
    insumo = Column(String(160), nullable=False)
    cantidad = Column(String(60), nullable=False)
    receptor_tipo = Column(String(30), nullable=True)
    receptor_nombre = Column(String(160), nullable=True)
    # Constancia de recepción: opcional, y nunca condiciona la entrega.
    constancia_tipo = Column(String(30), nullable=True)
    entregado_por_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    registration = relationship("AssistedRegistration", back_populates="deliveries")

    __table_args__ = (
        CheckConstraint(_in_list("receptor_tipo", ASSISTED_RECEPTOR_TIPOS), name="ck_assisted_receptor_tipo"),
        CheckConstraint(_in_list("constancia_tipo", ASSISTED_CONSTANCIA_TIPOS), name="ck_assisted_constancia_tipo"),
    )



class DirectorInsulinDelivery(Base):
    __tablename__ = "director_insulin_deliveries"

    id = Column(BigInteger, primary_key=True)
    patient_nombres = Column(String(120), nullable=False)
    patient_ap_paterno = Column(String(80), nullable=False)
    patient_ap_materno = Column(String(80), nullable=True)
    insulin_type = Column(Text, nullable=False)
    quantity = Column(Text, nullable=False)
    delivery_date = Column(Date, nullable=False, default=func.current_date())
    recorded_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    # Cuaderno estructurado: cuando la Directora elige al beneficiario de la lista queda ligado a
    # su ficha (los nombres siguen guardándose como foto del momento). Las entregas anteriores y
    # las de personas fuera del padrón quedan sin vínculo.
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True)
    # Presentación entregada ('Frasco 10ml' | 'Cartucho 3ml' | 'Pen 3ml') y marca (Lantus, Toujeo, ...).
    presentacion = Column(String(20), nullable=True)
    marca = Column(String(60), nullable=True)

    recorded_by = relationship("User")
    patient = relationship("Patient")

    __table_args__ = (
        CheckConstraint(
            "presentacion IS NULL OR presentacion IN ('Frasco 10ml','Cartucho 3ml','Pen 3ml')",
            name="ck_director_delivery_presentacion",
        ),
    )


class DepartmentalInsulinDelivery(Base):
    """
    Log de control de entregas de insulina hecho por un RESPONSABLE_DEPARTAMENTAL
    (o SUPER_ADMIN) en campo. NO afecta el stock de almacén/donaciones — es
    solo un registro de auditoría. A diferencia de DirectorInsulinDelivery
    (flujo aislado de "la Directora", sin patient_id), esta tabla queda
    ligada al beneficiario real para poder acotar la visibilidad por
    departamento.
    """
    __tablename__ = "departmental_insulin_deliveries"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(BigInteger, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    # Snapshot del departamento del paciente al momento de la entrega (no se
    # recalcula si el paciente se muda de depto después).
    depto = Column(String(80), nullable=False)
    insulin_type = Column(Text, nullable=False)
    # Presentación física entregada: 'Frasco 10ml' | 'Cartucho 3ml' | 'Pen 3ml'.
    presentacion = Column(String(20), nullable=False, server_default="Frasco 10ml")
    quantity = Column(Text, nullable=False)
    delivery_date = Column(Date, nullable=False, default=func.current_date())
    # Observaciones libres sobre el beneficiario en esta visita (cambio de
    # insulina solicitado, impedimento por viaje, fallecimiento, sospecha de
    # reventa/exceso de insulina entregada, etc.). El responsable
    # departamental la llena al registrar la entrega; una vez consolidada,
    # solo COORDINADOR_NACIONAL/SUPER_ADMIN pueden editarla (ver
    # get_current_departmental_observation_editor). Sin límite práctico de
    # longitud — es un campo abierto a propósito.
    observaciones = Column(Text, nullable=True)
    recorded_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "presentacion IN ('Frasco 10ml','Cartucho 3ml','Pen 3ml')",
            name="ck_departmental_delivery_presentacion",
        ),
    )

    patient = relationship("Patient")
    recorded_by = relationship("User")


class InsulinShipment(Base):
    """
    Log de envíos de insulina del COORDINADOR_NACIONAL a un
    RESPONSABLE_DEPARTAMENTAL. Es control/auditoría, igual que
    DepartmentalInsulinDelivery — NO descuenta stock de almacén.
    Etapa 1 del flujo (coordinador -> responsable); la etapa 2
    (responsable -> beneficiario) es DepartmentalInsulinDelivery.
    """
    __tablename__ = "insulin_shipments"

    id = Column(BigInteger, primary_key=True)
    recipient_user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # Snapshot del depto_asignado del destinatario al momento del envío.
    depto = Column(String(80), nullable=False)
    insulin_type = Column(Text, nullable=False)
    # Presentación física enviada: 'Frasco 10ml' | 'Cartucho 3ml' | 'Pen 3ml'.
    presentacion = Column(String(20), nullable=False, server_default="Frasco 10ml")
    quantity = Column(Text, nullable=False)
    shipment_date = Column(Date, nullable=False, default=func.current_date())
    recorded_by_id = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "presentacion IN ('Frasco 10ml','Cartucho 3ml','Pen 3ml')",
            name="ck_insulin_shipment_presentacion",
        ),
    )

    recipient = relationship("User", foreign_keys=[recipient_user_id])
    recorded_by = relationship("User", foreign_keys=[recorded_by_id])


class DoctorBlockedDay(Base):
    """Días en los que la doctora no puede atender (bloqueados manualmente)."""
    __tablename__ = "doctor_blocked_days"

    id = Column(BigInteger, primary_key=True)
    fecha = Column(Date, unique=True, nullable=False)
    motivo = Column(Text, nullable=True)
    created_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    creator = relationship("User")


class Appointment(Base):
    """
    Cita de atención médica agendada públicamente (SAPAM). No requiere
    cuenta de usuario: cualquier persona puede solicitar una cita indicando
    sus datos y validando una donación institucional (verificada por OCR).
    """
    __tablename__ = "appointments"

    id = Column(BigInteger, primary_key=True)
    nombres = Column(String(120), nullable=False)
    ap_paterno = Column(String(80), nullable=False)
    ap_materno = Column(String(80), nullable=True)
    ci = Column(String(32), nullable=False)
    fecha_nac = Column(Date, nullable=False)

    fecha_cita = Column(Date, nullable=False)
    hora_cita = Column(Time, nullable=False)

    estado = Column(String(20), nullable=False)  # CONFIRMADA | RECHAZADA

    url_comprobante = Column(String(500), nullable=True)
    ocr_monto_detectado = Column(Numeric(12, 2), nullable=True)
    ocr_fecha_detectada = Column(Date, nullable=True)
    ocr_hora_detectada = Column(Time, nullable=True)
    motivo_rechazo = Column(Text, nullable=True)

    security_code = Column(String(32), unique=True, nullable=True)

    # Aprobación manual (SUPER_ADMIN): cuando el OCR rechazó la cita pero el
    # paciente se comunicó por WhatsApp y se verificó que el comprobante sí
    # era válido, la doctora puede aprobar la cita manualmente.
    revisado_manualmente_por = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    revisado_manualmente_at = Column(DateTime(timezone=True), nullable=True)

    # Exención de pago ("Caso Social"): la doctora/SUPER_ADMIN puede confirmar
    # la cita sin voucher para pacientes en situación de vulnerabilidad.
    eximido_por = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    eximido_at = Column(DateTime(timezone=True), nullable=True)
    motivo_exencion = Column(Text, nullable=True)

    # Historia clínica simple: una nota de texto por cita, con fecha y autor.
    nota_consulta = Column(Text, nullable=True)
    nota_consulta_at = Column(DateTime(timezone=True), nullable=True)
    nota_consulta_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("estado IN ('CONFIRMADA','RECHAZADA')", name="ck_appointment_estado"),
    )

    nota_consulta_author = relationship("User", foreign_keys=[nota_consulta_by])
    revisado_por = relationship("User", foreign_keys=[revisado_manualmente_por])
    eximido_por_user = relationship("User", foreign_keys=[eximido_por])


class GalleryPhoto(Base):
    """Fotos de la sección Galería de la página pública."""
    __tablename__ = "gallery_photos"

    id = Column(BigInteger, primary_key=True)
    url = Column(String(500), nullable=False)
    storage_path = Column(String(500), nullable=False)
    caption = Column(String(200), nullable=True)
    orden = Column(Integer, nullable=False, default=0)
    created_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    creator = relationship("User")


class SiteAsset(Base):
    """
    Recursos únicos y reemplazables de la página pública, identificados por
    una clave fija (p.ej. los QR de pago: donaciones, compromisos, consultas).
    A diferencia de GalleryPhoto, aquí solo existe una fila activa por clave.
    """
    __tablename__ = "site_assets"

    id = Column(BigInteger, primary_key=True)
    key = Column(String(50), unique=True, nullable=False)
    url = Column(String(500), nullable=False)
    storage_path = Column(String(500), nullable=False)
    updated_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    updater = relationship("User")


class SiteContactInfo(Base):
    """
    Información de contacto de la página pública (sección Contacto).
    Fila única (singleton), gestionada desde el panel de SUPER_ADMIN.
    """
    __tablename__ = "site_contact_info"

    id = Column(BigInteger, primary_key=True)
    phone = Column(String(40), nullable=True)
    email = Column(String(160), nullable=True)
    facebook_url = Column(String(300), nullable=True)
    instagram_url = Column(String(300), nullable=True)
    whatsapp_number = Column(String(40), nullable=True)
    updated_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    updater = relationship("User")


class SocialEvaluation(Base):
    """
    Evaluación Socioeconómica y Categorización de Beneficiarios.
    Registrada por un EVALUADOR_SOCIAL o SUPER_ADMIN.
    Relación 1:1 con Patient.
    """
    __tablename__ = "social_evaluations"

    id = Column(BigInteger, primary_key=True)
    patient_id = Column(
        BigInteger, ForeignKey("patients.id", ondelete="CASCADE"),
        unique=True, nullable=False
    )
    evaluator_id = Column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )

    # --- Datos Demográficos ---
    departamento = Column(String(80), nullable=False)
    integrantes_hogar = Column(Integer, nullable=False)
    dependientes = Column(Integer, nullable=False, default=0)

    # --- Vivienda ---
    tipo_vivienda = Column(String(60), nullable=False)  # Propia, Alquilada, Familiar, etc.
    monto_alquiler = Column(Float, nullable=False, default=0.0)

    # --- Salud e Ingresos ---
    tiene_seguro = Column(Boolean, nullable=False, default=False)
    tipo_seguro = Column(String(80), nullable=True)
    condicion_laboral = Column(String(80), nullable=True)
    ingreso_titular = Column(Float, nullable=False, default=0.0)
    ingreso_conyuge = Column(Float, nullable=False, default=0.0)
    ingreso_otros_familiares = Column(Float, nullable=False, default=0.0)  # otros miembros del hogar

    # --- Ayuda externa y endeudamiento ---
    recibe_ayuda_otra_institucion = Column(Boolean, nullable=False, default=False)
    nombre_institucion_ayuda = Column(String(160), nullable=True)
    # Si es True, se pide el monto exacto de la cuota (monto_deuda_mensual) para el CFNR.
    tiene_deudas_comprometen_ingresos = Column(Boolean, nullable=False, default=False)
    monto_deuda_mensual = Column(Float, nullable=False, default=0.0)

    # --- Servicios del hogar (para el cálculo de CFNR) ---
    # Cada servicio se declara con su propio costo; el monto solo entra al CFNR
    # si el hogar marcó que cuenta con ese servicio.
    tiene_agua = Column(Boolean, nullable=False, default=False)
    monto_agua = Column(Float, nullable=False, default=0.0)
    tiene_luz = Column(Boolean, nullable=False, default=False)
    monto_luz = Column(Float, nullable=False, default=0.0)
    tiene_gas_domiciliario = Column(Boolean, nullable=False, default=False)
    monto_gas_domiciliario = Column(Float, nullable=False, default=0.0)
    tiene_internet = Column(Boolean, nullable=False, default=False)
    monto_internet = Column(Float, nullable=False, default=0.0)

    # --- Transporte (pasajes / movilidad, Bs/mes) ---
    monto_transporte = Column(Float, nullable=False, default=0.0)

    # --- Resultados del Motor de Categorización (CFNR) ---
    # CFNR = Ingresos Totales - (Canasta Básica + Vivienda/Servicios/Salud + Transporte + Deudas)
    ingreso_per_capita = Column(Float, nullable=False, default=0.0)  # dato de referencia
    costo_vida_estimado = Column(Float, nullable=False, default=0.0)  # total de egresos estimados
    cfnr = Column(Float, nullable=False, default=0.0)  # Capacidad Financiera Neta Residual
    categoria_asignada = Column(String(10), nullable=False)  # ALTA | MEDIA | BAJA (sugerida por el sistema)
    # Categoría que el entrevistador elige explícitamente al aprobar (puede confirmar o
    # corregir la sugerencia del sistema). Es la que realmente queda vigente para el beneficiario.
    categoria_final = Column(String(10), nullable=True)  # ALTA | MEDIA | BAJA
    estado_alerta = Column(String(50), nullable=False, default="NORMAL")  # NORMAL | REVISIÓN MANUAL URGENTE

    # --- Sugerencia de exclusión del programa (solo aplica con categoria_final BAJA) ---
    # El entrevistador puede marcarla al aprobar si el beneficiario cuenta con medios
    # económicos suficientes para sostener su condición sin la Fundación. Es solo una
    # sugerencia: no cambia el estado del beneficiario, queda para que un SUPER_ADMIN
    # la revise y decida aparte.
    exclusion_sugerida = Column(Boolean, nullable=False, default=False)
    motivo_exclusion_sugerida = Column(Text, nullable=True)

    # --- Evidencias (URLs de Firebase Storage) ---
    foto_ci_url = Column(String(500), nullable=True)
    foto_fachada_url = Column(String(500), nullable=True)
    foto_sala_url = Column(String(500), nullable=True)
    foto_dormitorio_url = Column(String(500), nullable=True)

    # --- Auditoría y Cumplimiento Legal ---
    # Art. 130 CPE + Ley 164: Consentimiento Habeas Data
    habeas_data_accepted = Column(Boolean, nullable=False, default=False)
    # Consentimiento de uso de imágenes para auditoría interna
    imagen_consent_accepted = Column(Boolean, nullable=False, default=False)
    # Trazabilidad técnica: IP del evaluador y dispositivo al momento del envío
    ip_address = Column(String(45), nullable=True)   # IPv4 o IPv6
    user_agent = Column(String(300), nullable=True)

    # --- Revisión / Aval del Staff ---
    # PENDIENTE | APROBADO | RECHAZADO. Aprobar exonera al paciente del aporte.
    estado_revision = Column(String(20), nullable=False, default="PENDIENTE")
    reviewer_id = Column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revisado_at = Column(DateTime(timezone=True), nullable=True)
    motivo_rechazo = Column(Text, nullable=True)

    # --- Entrevista virtual (por medios externos al sistema) ---
    # Requisito previo obligatorio para poder avalar o rechazar (ver review_social_evaluation).
    entrevista_realizada = Column(Boolean, nullable=False, default=False)
    entrevista_fecha = Column(DateTime(timezone=True), nullable=True)
    entrevista_notas = Column(Text, nullable=True)

    # --- Evaluación extraordinaria (imposibilidad de llenado digital) ---
    # Vía alternativa exclusiva de EVALUADOR_SOCIAL/SUPER_ADMIN para casos en
    # los que el beneficiario está imposibilitado (a varios niveles) de
    # completar el formulario digital estándar. Reemplaza todo el
    # cuestionario de ingresos/vivienda/servicios por un informe basado en
    # una entrevista telefónica (guardado en entrevista_notas) y una
    # justificación explícita; quien la registra acepta toda la
    # responsabilidad de la categorización, ya que no hay CFNR calculado.
    es_extraordinaria = Column(Boolean, nullable=False, default=False)
    justificacion_extraordinaria = Column(Text, nullable=True)
    responsabilidad_aceptada = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # --- Relaciones ---
    patient = relationship("Patient", back_populates="social_evaluation")
    evaluator = relationship("User", foreign_keys=[evaluator_id])
    reviewer = relationship("User", foreign_keys=[reviewer_id])