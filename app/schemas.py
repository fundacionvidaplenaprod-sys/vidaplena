from datetime import date, datetime, time
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator, model_validator

# ==========================================
#   1. SCHEMAS DE USUARIO Y AUTENTICACIÓN
# ==========================================

class UserBase(BaseModel):
    email: EmailStr
    role: Literal[
        "SUPER_ADMIN", "REGISTRADOR", "PACIENTE", "EVALUADOR_SOCIAL",
        "RESPONSABLE_DEPARTAMENTAL", "COORDINADOR_NACIONAL",
    ]
    # Solo aplica a RESPONSABLE_DEPARTAMENTAL (validado en el endpoint contra
    # app.core.departamentos.DEPARTAMENTOS, no aquí).
    depto_asignado: Optional[str] = Field(None, max_length=80)

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = Field(None)
    password: Optional[str] = Field(None)
    role: Optional[Literal[
        "SUPER_ADMIN", "REGISTRADOR", "PACIENTE", "EVALUADOR_SOCIAL",
        "RESPONSABLE_DEPARTAMENTAL", "COORDINADOR_NACIONAL",
    ]] = Field(None)
    depto_asignado: Optional[str] = Field(None, max_length=80)
    estado: Optional[str] = Field(None)

class ExoneracionCargoInfo(BaseModel):
    """Exoneración del aporte mensual atada a una cuenta de responsable."""
    patient_id: int
    beneficiario_nombre: str
    beneficiario_ci: Optional[str] = None
    motivo: Optional[str] = None
    exonerado_at: Optional[datetime] = None
    autorizado_por: Optional[str] = None  # email del SUPER_ADMIN que autorizó


class ExoneracionCargoCreate(BaseModel):
    # C.I. del beneficiario a vincular: la cuenta de personal del responsable
    # y su ficha de beneficiario son registros distintos, así que hay que
    # decirle al sistema explícitamente cuál es cuál.
    ci: str = Field(..., min_length=3, max_length=32)
    motivo: str = Field(..., min_length=10, max_length=500)


class UserResponse(UserBase):
    # `str` y no `EmailStr` a propósito: este es un schema de SALIDA y no debe
    # revalidar lo que ya está guardado. La columna es CITEXT libre, y hay
    # correos legítimos en la base que `email-validator` rechaza —p. ej. los
    # `paciente<id>@example.test` que genera scripts/anonymize_local.sql, ya
    # que `.test` es un TLD reservado—, lo que hacía fallar la respuesta
    # entera con un 500. La validación de formato sigue donde corresponde:
    # en UserCreate y UserUpdate, que sí reciben datos del exterior.
    email: str
    id: int
    estado: str
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    # Solo viene poblada para responsables departamentales exonerados; el
    # endpoint la adjunta aparte, no sale del ORM.
    exoneracion_cargo: Optional[ExoneracionCargoInfo] = None

    model_config = ConfigDict(from_attributes=True)

class PaginatedUserResponse(BaseModel):
    total: int
    items: List[UserResponse]

class PatientActivate(BaseModel):
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[EmailStr] = None
    sub: Optional[str] = None
    sid: Optional[str] = None  # sesión del beneficiario (un teléfono a la vez)

# ==========================================
#   2. SCHEMAS DE UTILIDAD (ESTADOS/TIPOS)
# ==========================================

class PatientStateResponse(BaseModel):
    code: str
    model_config = ConfigDict(from_attributes=True)

class ComplicationTypeResponse(BaseModel):
    code: str
    name: Optional[str] = None
    description: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ComplicationTypeCreate(BaseModel):
    code: str = Field(..., max_length=50)
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None

class ComplicationTypeUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=50)
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None

# ==========================================
#   3. SCHEMAS DE PACIENTES (SUB-MODELOS)
# ==========================================

# --- Tutor ---
class TutorBase(BaseModel):
    nombres: str = Field(..., max_length=120)
    apellidos: str = Field(..., max_length=160)
    ci: str = Field(..., max_length=32)
    parentesco: Optional[str] = Field(None, max_length=50)
    direccion: Optional[str] = None
    telef_celular: Optional[str] = Field(None, max_length=40)
    telefonos: Optional[str] = Field(None, max_length=160)
    email: Optional[EmailStr] = Field(None, max_length=160)

class TutorCreate(TutorBase):
    pass

class TutorUpdate(TutorBase):
    nombres: Optional[str] = Field(None, max_length=120)
    apellidos: Optional[str] = Field(None, max_length=160)
    ci: Optional[str] = Field(None, max_length=32)
    parentesco: Optional[str] = Field(None, max_length=50)
    direccion: Optional[str] = None
    telef_celular: Optional[str] = Field(None, max_length=40)
    telefonos: Optional[str] = Field(None, max_length=160)
    email: Optional[EmailStr] = Field(None, max_length=160)

class TutorResponse(TutorBase):
    id: int
    patient_id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Info Médica ---
class PatientMedicalBase(BaseModel):
    tipo_diabetes: str = Field(..., max_length=50)
    fecha_diagnostico: Optional[date] = None
    hospital_tratante: Optional[str] = Field(None, max_length=120)
    peso_kg: Optional[float] = Field(None, ge=0)
    talla_cm: Optional[float] = Field(None, ge=0)
    alergias: Optional[str] = None
    tiempo_enfermedad: Optional[str] = Field(None, max_length=50)
    notas: Optional[str] = None

class PatientMedicalCreate(PatientMedicalBase):
    pass

class PatientMedicalUpdate(PatientMedicalBase):
    tipo_diabetes: Optional[str] = Field(None, max_length=50)
    fecha_diagnostico: Optional[date] = None
    hospital_tratante: Optional[str] = Field(None, max_length=120)
    peso_kg: Optional[float] = Field(None, ge=0)
    talla_cm: Optional[float] = Field(None, ge=0)
    alergias: Optional[str] = None
    tiempo_enfermedad: Optional[str] = Field(None, max_length=50)
    notas: Optional[str] = None

class PatientMedicalResponse(PatientMedicalBase):
    patient_id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Complicaciones ---
class PatientComplicationBase(BaseModel):
    complication_code: str
    detalle: Optional[str] = None

class PatientComplicationCreate(PatientComplicationBase):
    pass

class PatientComplicationResponse(PatientComplicationBase):
    id: int
    patient_id: int
    model_config = ConfigDict(from_attributes=True)

# --- Tratamientos ---
class PatientTreatmentBase(BaseModel):
    nombre: str = Field(..., max_length=120)
    dosis_diaria: Optional[float] = 0.0
    dosis: Optional[str] = Field(None, max_length=80)
    frecuencia: Optional[str] = Field(None, max_length=80)
    tiempo_uso_meses: Optional[int] = Field(None, ge=0, le=99)
    tiempo_uso_anios: Optional[int] = Field(None, ge=0, le=99)

    @model_validator(mode="before")
    @classmethod
    def normalize_daily_dose_payload(cls, data):
        if not isinstance(data, dict):
            return data

        daily = data.get("dosis_diaria")
        if daily is not None:
            try:
                daily_value = float(daily)
            except (TypeError, ValueError):
                daily_value = 0.0
            
            data["dosis_diaria"] = daily_value

            if not data.get("dosis") and daily_value > 0:
                data["dosis"] = f"{daily_value} UI/día"

        return data

class PatientTreatmentCreate(PatientTreatmentBase):
    pass

class PatientTreatmentResponse(PatientTreatmentBase):
    id: int
    patient_id: int
    model_config = ConfigDict(from_attributes=True)


# ==========================================
#   4. SCHEMA PRINCIPAL DE PACIENTE
# ==========================================

class PatientBase(BaseModel):
    ci: Optional[str] = Field(None, max_length=32)
    nombres: str = Field(..., max_length=120)
    ap_paterno: Optional[str] = Field(None, max_length=80)
    ap_materno: Optional[str] = Field(None, max_length=80)
    fecha_nac: Optional[date] = None
    genero: Optional[str] = Field(None, max_length=20)
    
    depto: Optional[str] = Field(None, max_length=80)
    municipio: Optional[str] = Field(None, max_length=80)
    zona: Optional[str] = Field(None, max_length=120)
    direccion: Optional[str] = None
    email: Optional[EmailStr] = Field(None, max_length=160)
    tel_contacto: Optional[str] = Field(None, max_length=40)
    tel_referencia: Optional[str] = Field(None, max_length=40)
    seguro_medico: Optional[str] = Field(None, max_length=100)
    peso: Optional[float] = Field(None, ge=0)
    altura: Optional[float] = Field(None, ge=0)
    imc: Optional[float] = Field(None, ge=0)
    tipo_sangre: Optional[str] = Field(None, max_length=10)

    url_ci_paciente: Optional[str] = None        
    url_certificado_medico: Optional[str] = None 
    url_foto_paciente: Optional[str] = None     
    url_declaracion_aporte: Optional[str] = None
    monto_aporte_comprometido: Optional[float] = None
    
    # Y los del tutor también:
    url_ci_tutor: Optional[str] = None          
    url_foto_tutor: Optional[str] = None

class PatientCreate(PatientBase):
    pass

class PatientUpdate(PatientBase):
    ci: Optional[str] = Field(None, max_length=32)
    nombres: Optional[str] = Field(None, max_length=120)
    ap_paterno: Optional[str] = Field(None, max_length=80)
    fecha_nac: Optional[date] = Field(None)
    url_declaracion_jurada: Optional[str] = None
    url_compromiso_firmado: Optional[str] = None
    peso: Optional[float] = Field(None, ge=0)
    altura: Optional[float] = Field(None, ge=0)
    tipo_sangre: Optional[str] = Field(None, max_length=10)
    tutor: Optional[TutorUpdate] = None
    medical: Optional[PatientMedicalUpdate] = None
    medical_info: Optional[PatientMedicalUpdate] = None
    treatments: Optional[List[PatientTreatmentCreate]] = None
    complications: Optional[List[PatientComplicationCreate]] = None

class PatientResponse(PatientBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int]
    edad_calc: Optional[int] = None
    estado: str
    estado_beneficio: str = "ACTIVO"
    evaluacion_bloqueada_hasta: Optional[date] = None
    exonerado_aporte: bool = False
    exonerado_por_cargo: bool = False

    created_at: datetime
    updated_at: datetime

    # Relaciones
    tutor: Optional[TutorResponse] = None
    medical: Optional[PatientMedicalResponse] = None
    complications: List[PatientComplicationResponse] = []
    treatments: List[PatientTreatmentResponse] = []

    # ---------------------------------------------------------
    # 1. CAMPOS OCULTOS (exclude=True)
    # ---------------------------------------------------------
    url_ci_paciente: Optional[str] = Field(default=None, exclude=True)
    url_certificado_medico: Optional[str] = Field(default=None, exclude=True)
    url_foto_paciente: Optional[str] = Field(default=None, exclude=True)
    url_declaracion_aporte: Optional[str] = Field(default=None, exclude=True)
    url_ci_tutor: Optional[str] = Field(default=None, exclude=True)
    url_foto_tutor: Optional[str] = Field(default=None, exclude=True)

    model_config = ConfigDict(from_attributes=True)
    # ---------------------------------------------------------
    # 2. CAMPOS CALCULADOS (Visible para el Frontend)
    # ---------------------------------------------------------
    @computed_field
    def tiene_ci(self) -> bool:
        return bool(self.url_ci_paciente)

    @computed_field
    def tiene_medico(self) -> bool:
        return bool(self.url_certificado_medico)

    @computed_field
    def tiene_foto(self) -> bool:
        return bool(self.url_foto_paciente)

    @computed_field
    def tiene_compromiso(self) -> bool:
        return bool(self.url_declaracion_aporte)

    @computed_field
    def tiene_tutor_docs(self) -> bool:
        # Devuelve True solo si tiene AMBOS documentos del tutor
        return bool(self.url_ci_tutor and self.url_foto_tutor)

class PatientStatusObservation(BaseModel):
    doc_key: str = Field(..., max_length=32)
    motivo: str = Field(..., min_length=1)

class PatientStatusUpdate(BaseModel):
    estado: str
    observacion_admin: Optional[str] = None
    observaciones: Optional[List[PatientStatusObservation]] = None

class PatientDetailResponse(PatientResponse):
    """
    Este esquema SÍ muestra las URLs. 
    Solo se usa en el endpoint 'get_patient' (detalle individual).
    """
    # Sobrescribimos los campos quitando el 'exclude=True'
    url_ci_paciente: Optional[str] = None
    url_certificado_medico: Optional[str] = None
    url_foto_paciente: Optional[str] = None
    url_declaracion_aporte: Optional[str] = None
    url_ci_tutor: Optional[str] = None
    url_foto_tutor: Optional[str] = None
    observaciones_doc: Optional[List[PatientStatusObservation]] = None


class PatientFullCreate(PatientCreate):
    tutor: Optional[TutorCreate] = None
    medical: Optional[PatientMedicalCreate] = None
    treatments: List[PatientTreatmentCreate] = []
    complications: List[PatientComplicationCreate] = []


# --- AUTOREGISTRO PÚBLICO DE BENEFICIARIOS ---
class BeneficiaryCheckRequest(BaseModel):
    nombres: str = Field(..., max_length=120)
    ap_paterno: Optional[str] = Field(None, max_length=80)
    ap_materno: Optional[str] = Field(None, max_length=80)


class BeneficiaryCheckResponse(BaseModel):
    match: bool
    already_registered: bool = False


# --- Corrección administrativa del padrón (SUPER_ADMIN, herramienta temporal) ---
class BeneficiaryAdminItem(BaseModel):
    id: int
    nombres: str
    ap_paterno: Optional[str] = None
    ap_materno: Optional[str] = None
    depto: Optional[str] = None
    already_registered: bool = False


class BeneficiaryUpdate(BaseModel):
    nombres: str = Field(..., min_length=1, max_length=120)
    ap_paterno: Optional[str] = Field(None, max_length=80)
    ap_materno: Optional[str] = Field(None, max_length=80)
    depto: Optional[str] = Field(None, max_length=80)


class PaginatedBeneficiaryResponse(BaseModel):
    total: int
    items: List[BeneficiaryAdminItem]


class PatientSelfRegisterCreate(PatientFullCreate):
    email: EmailStr
    password: str = Field(..., min_length=4, max_length=128)
    fecha_nac: date


# ==========================================
#   5. GESTIÓN DE DONACIONES Y APORTES 📦
# ==========================================

# --- APORTES MENSUALES (Anti-Morosos) ---
class ContributionBase(BaseModel):
    periodo: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="Formato YYYY-MM")
    fecha_pago: date
    monto: float
    url_comprobante: Optional[str] = None
    metodo_pago: Literal["VOUCHER", "EFECTIVO"] = "VOUCHER"

class ContributionCreate(ContributionBase):
    pass 

class ContributionUpdate(BaseModel):
    estado: Literal["ACEPTADO", "OBSERVADO", "DECLARADO"] 
    observacion_admin: Optional[str] = None


class ContributionResponse(ContributionBase):
    id: int
    patient_id: int
    periodo: str
    created_at: datetime
    estado: str
    observacion_admin: Optional[str] = None
    
    # 1. OCULTAMOS LA URL (Seguridad)
    # Aunque hereda de Base, aquí la sobrescribimos para excluirla del JSON
    url_comprobante: Optional[str] = Field(default=None, exclude=True)

    model_config = ConfigDict(from_attributes=True)

    # 2. AGREGAMOS LA BANDERA (Para la UI)
    @computed_field
    def tiene_comprobante(self) -> bool:
        return bool(self.url_comprobante)

class ContributionOcrPreviewResponse(BaseModel):
    monto: Optional[float] = None
    fecha: Optional[date] = None
    hora: Optional[time] = None


class ContributionReviewResponse(BaseModel):
    id: int
    patient_id: int
    patient_nombre: str
    patient_ci: Optional[str] = None
    depto: Optional[str] = None
    periodo: str
    fecha_pago: date
    monto: float
    estado: Literal["DECLARADO", "OBSERVADO", "ACEPTADO"]
    metodo_pago: Literal["VOUCHER", "EFECTIVO"] = "VOUCHER"
    observacion_admin: Optional[str] = None
    url_comprobante: Optional[str] = None
    created_at: datetime
    updated_at: datetime

# --- MOVIMIENTOS DE STOCK (almacén) ---
class StockMovementResponse(BaseModel):
    id: int
    lot_id: int
    tipo: Literal["ENTRADA", "SALIDA"]
    cantidad: int
    referencia: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- ENTREGAS DEL ALMACÉN ANTERIOR (boletas del portal) ---
class DeliveryResponse(BaseModel):
    id: int
    fecha_entrega: date
    cantidad_entregada: int
    url_constancia_pdf: Optional[str] = None
    estado: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- BENEFICIARIOS SIN DOSIS EN UN REPARTO ---
class ExclusionDetail(BaseModel):
    patient_id: int
    nombre_completo: str
    motivo: str


# --- REPARTO DE INSULINAS (reporte de distribución y almacén: todos los lotes a la vez, con reserva) ---
class DistributionLotItem(BaseModel):
    lot_id: int
    producto: str
    unidades: int
    ui: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None


class DistributionPatientInsulin(BaseModel):
    insulina: str
    necesidad_ui: float
    entregado_ui: float
    cobertura_pct: float
    # Si parte de la necesidad se cubre con otra insulina (adultos sin glargina -> detemir).
    sustituto: Optional[str] = None
    sustituto_ui: float = 0.0
    # Dosis diaria registrada y la usada en el cálculo (menores: tope de 30 UI/día en
    # glargina, lispro, glulisina, aspart, detemir y degludec).
    dosis_diaria_registrada: float = 0.0
    dosis_diaria_aplicada: float = 0.0
    dosis_limitada: bool = False
    # Margen de cobertura que debe respetar este tratamiento según su grupo de prioridad
    # y si el reparto lo respetó (por envases enteros o por escasez puede quedar fuera).
    margen_min_pct: float = 0.0
    margen_max_pct: float = 100.0
    fuera_de_margen: bool = False
    # Ningún envase cabía en el 120 %: se entregó uno solo, el más chico (dosis muy baja).
    envase_minimo: bool = False
    # Si quedó bajo el mínimo de su margen: UI de su insulina que le faltan y la causa
    # (STOCK = no queda envase de su insulina ni de sus sustitutos; ENVASE = el envase que
    # queda pasaría del 120 %).
    falta_minimo_ui: float = 0.0
    motivo_bajo_minimo: Optional[str] = None
    # Notas del motor equitativo: SUSTITUCION (en menores «requiere aval médico»), ENVASE_MINIMO,
    # FICHA_POR_CORREGIR, REVISION_CLINICA, DOSIS_TOPADA, CEDIÓ_ENVASE_A_PRIORITARIO, SIN_ASIGNACION.
    notas: List[str] = []
    lotes: List[DistributionLotItem] = []


class DistributionPatientItem(BaseModel):
    patient_id: int
    nombre_completo: str
    es_menor: bool
    es_tipo1: bool = False
    # 1 menores de 18, 2 tipo 1, 3 adultos mayores tipo 2, 4 tipo 2 y resto.
    grupo_prioridad: int = 4
    grupo_prioridad_nombre: str = ""
    insulinas: List[DistributionPatientInsulin]


class DistributionReportPatient(DistributionPatientItem):
    """Paciente del reporte: lo que recibe más los datos para identificarlo y entregarle."""

    ci: Optional[str] = None
    estado: Optional[str] = None
    depto: Optional[str] = None
    edad: Optional[int] = None
    tipo_diabetes: Optional[str] = None
    # Persona del Registro Asistido por Situación Excepcional (su nombre lleva el Código Interno).
    registro_asistido: bool = False


class DistributionIngredientSummary(BaseModel):
    insulina: str
    stock_ui: float
    necesidad_ui: float
    reserva_ui: float
    asignado_ui: float
    faltante_ui: float
    sobrante_ui: float
    pacientes_con_necesidad: int
    pacientes_sin_cubrir: int
    sustituido_ui: float = 0.0  # necesidad cubierta con otra insulina
    entregado_como_sustituto_ui: float = 0.0  # UI entregadas en lugar de otra insulina
    reserva_liberada_ui: float = 0.0  # UI de la reserva que se repartieron para llegar a los mínimos


class DistributionReserveItem(BaseModel):
    lot_id: int
    insulina: str
    producto: str
    unidades: int
    ui: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None


class DistributionRecordInsulin(BaseModel):
    insulina: str
    dosis_diaria: float


class DistributionRecordIssue(BaseModel):
    """Ficha con dos insulinas del mismo grupo: se calculó con una sola; conviene corregirla."""

    patient_id: int
    nombre_completo: str
    ci: Optional[str] = None
    estado: Optional[str] = None
    depto: Optional[str] = None
    es_menor: bool = False
    grupo: str  # RAPIDA | BASAL
    grupo_nombre: str
    insulinas: List[DistributionRecordInsulin]  # las que trae la ficha
    insulina_usada: str  # la que se tomó para el cálculo
    motivo: str  # STOCK | SUSTITUTO | SIN_STOCK
    sustituto: Optional[str] = None
    premezcla_descartada: bool = False  # una premezcla no puede sustituir a una basal
    mensaje: str


class DistributionMinimumGap(BaseModel):
    """Insulina con la que NO se puede cumplir el mínimo de todos con el stock recibido, y cuánto falta."""

    insulina: str
    falta_ui: float  # UI que hay que conseguir para que nadie quede bajo su mínimo
    envases_faltantes: int  # esas UI expresadas en envases de `ui_por_envase`
    ui_por_envase: float
    tratamientos: int  # tratamientos que quedan bajo su mínimo


class DistributionPlanResult(BaseModel):
    guardado: bool
    dias: int
    reserva_pct: float
    stock_total_ui: float
    reserva_objetivo_ui: float
    reserva_ui: float
    # Parte de la reserva que se liberó y se repartió para que nadie quede bajo su mínimo.
    reserva_liberada_ui: float = 0.0
    asignado_ui: float
    lotes_considerados: int
    lotes_excluidos_consolidados: int
    lotes_vencidos: int
    lotes_sin_catalogo: int
    asignaciones_generadas: int
    insulinas: List[DistributionIngredientSummary]
    reserva: List[DistributionReserveItem]
    pacientes: List[DistributionPatientItem]
    excluded_patients: List[ExclusionDetail] = []
    registros_por_corregir: List[DistributionRecordIssue] = []
    # Avisos del motor equitativo (lotes que vencen en menos de 60 días, insulina sin stock).
    advertencias: List[str] = []
    # Insulinas con las que es matemáticamente imposible que todos lleguen a su mínimo con este stock.
    minimo_imposible: List[DistributionMinimumGap] = []
    # True: reparto exacto (garantiza los mínimos cuando es posible). False: reparto aproximado (el servidor no tiene
    # el optimizador): puede dejar a personas bajo su mínimo aunque el stock alcance. None: reparto del almacén.
    optimizador_usado: Optional[bool] = None

# ==========================================
#   9. SCHEMAS MÓDULO DIRECTORA
# ==========================================

# Presentaciones físicas en las que se entrega la insulina en campo. Lista fija acordada con la
# Fundación — si se agrega una nueva presentación hay que ampliar este Literal y su espejo en
# vidaplena-web/src/constants/insulins.js.
PresentacionInsulina = Literal["Frasco 10ml", "Cartucho 3ml", "Pen 3ml"]

class DirectorDeliveryCreate(BaseModel):
    patient_nombres: str
    patient_ap_paterno: str
    patient_ap_materno: Optional[str] = None
    insulin_type: str
    quantity: str
    delivery_date: Optional[date] = None
    # Opcionales: cuaderno estructurado (beneficiario de la lista, presentación y marca).
    patient_id: Optional[int] = Field(None, gt=0)
    presentacion: Optional[PresentacionInsulina] = None
    marca: Optional[str] = Field(None, max_length=60)

class DirectorDeliveryResponse(BaseModel):
    id: int
    patient_nombres: str
    patient_ap_paterno: str
    patient_ap_materno: Optional[str] = None
    insulin_type: str
    quantity: str
    delivery_date: date
    recorded_by_id: Optional[int]
    created_at: datetime
    patient_id: Optional[int] = None
    presentacion: Optional[str] = None
    marca: Optional[str] = None

    class Config:
        from_attributes = True

class DirectorDeliveryBatchItem(BaseModel):
    """Una insulina de la visita: tipo, presentación, marca y cantidad (a criterio de la Directora)."""

    insulin_type: str = Field(..., min_length=1, max_length=200)
    presentacion: Optional[PresentacionInsulina] = None
    marca: Optional[str] = Field(None, max_length=60)
    quantity: str = Field(..., min_length=1, max_length=100)

class DirectorDeliveryBatchCreate(BaseModel):
    """Entrega de una visita con una o varias insulinas, en una sola operación."""

    # Beneficiario de la lista; si no viene, se piden los nombres (persona fuera del padrón).
    patient_id: Optional[int] = Field(None, gt=0)
    patient_nombres: Optional[str] = None
    patient_ap_paterno: Optional[str] = None
    patient_ap_materno: Optional[str] = None
    delivery_date: Optional[date] = None
    items: List[DirectorDeliveryBatchItem] = Field(..., min_length=1)

class DirectorBeneficiaryTreatment(BaseModel):
    nombre: str  # como está en la ficha
    insulina: Optional[str] = None  # insulina canónica (Glargina, Lispro, ...) si se reconoce
    dosis_diaria: float = 0.0

class DirectorBeneficiaryItem(BaseModel):
    id: int
    nombres: str
    ap_paterno: Optional[str] = None
    ap_materno: Optional[str] = None
    ci: Optional[str] = None
    depto: Optional[str] = None
    estado: str
    edad: Optional[int] = None
    tratamientos: List[DirectorBeneficiaryTreatment] = []
    ultima_entrega: Optional[DirectorDeliveryResponse] = None

class DirectorDeliveryReportItem(DirectorDeliveryResponse):
    """Fila del reporte del cuaderno: la entrega más los datos del beneficiario vinculado."""

    patient_ci: Optional[str] = None
    patient_depto: Optional[str] = None
    registrado_por: Optional[str] = None

class DirectorDeliveryReport(BaseModel):
    total: int
    items: List[DirectorDeliveryReportItem]

class DirectorPinUpdate(BaseModel):
    pin: str

class PaginatedPatientResponse(BaseModel):
    total: int
    items: List[PatientResponse]

# ==========================================
#   9.5 MÓDULO DEPARTAMENTAL (Responsable Departamental / Coordinador Nacional)
# ==========================================

class DepartmentalAporteMes(BaseModel):
    periodo: str  # YYYY-MM
    al_dia: bool


class DepartmentalBeneficiaryItem(BaseModel):
    id: int
    nombres: str
    ap_paterno: Optional[str] = None
    ap_materno: Optional[str] = None
    ci: Optional[str] = None
    depto: Optional[str] = None
    tel_contacto: Optional[str] = None
    estado: str
    # Un exonerado (evaluación ALTA) siempre cuenta como al día en ambos
    # meses — se expone aparte para que el frontend pueda mostrar
    # "Exonerado" en vez de "Al día"/"Sin aporte".
    exonerado_aporte: bool = False
    exonerado_por_cargo: bool = False
    al_dia_aporte: bool
    periodo_actual: str
    al_dia_mes_anterior: bool
    periodo_anterior: str
    # Estado del aporte en los últimos 4 meses (el actual y los 3 anteriores), el más reciente primero.
    # `al_dia_aporte` y `al_dia_mes_anterior` se conservan por compatibilidad.
    aportes_recientes: List[DepartmentalAporteMes] = []
    # Tratamiento de insulina prescrito (tipo y dosis diaria). Lo consulta el
    # Coordinador Nacional para planificar envíos acordes a lo que cada
    # beneficiario realmente necesita, en vez de un catálogo fijo. El
    # Responsable Departamental lo recibe en el mismo payload, aunque hoy la
    # pantalla no se lo muestra.
    tratamientos: List[PatientTreatmentResponse] = []

class PaginatedDepartmentalBeneficiaryResponse(BaseModel):
    total: int
    items: List[DepartmentalBeneficiaryItem]

class DepartmentalPendingDocItem(BaseModel):
    id: int
    nombres: str
    ap_paterno: Optional[str] = None
    ap_materno: Optional[str] = None
    ci: Optional[str] = None
    depto: Optional[str] = None
    tel_contacto: Optional[str] = None
    estado: str
    updated_at: datetime
    # Solo informativo — qué documento(s) puntuales le faltan subir, para que
    # el responsable/coordinador departamental pueda insistir/informar al
    # beneficiario (no puede subirlos ni verlos él mismo, solo saber cuáles
    # faltan).
    documentos_pendientes: List[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

class PaginatedDepartmentalPendingDocResponse(BaseModel):
    total: int
    items: List[DepartmentalPendingDocItem]

class DepartmentalInsulinDeliveryItem(BaseModel):
    insulin_type: str = Field(..., min_length=1, max_length=200)
    presentacion: PresentacionInsulina
    quantity: str = Field(..., min_length=1, max_length=100)

class DepartmentalInsulinDeliveryCreate(BaseModel):
    patient_id: int = Field(..., gt=0)
    delivery_date: Optional[date] = None
    # Un beneficiario puede necesitar más de un tipo de insulina en la misma
    # visita — cada item queda como una fila propia en el historial, todas
    # con la misma fecha/paciente.
    items: List[DepartmentalInsulinDeliveryItem] = Field(..., min_length=1)
    # Observaciones libres sobre el beneficiario en esta visita (cambio de
    # insulina solicitado, impedimento por viaje, fallecimiento, sospecha de
    # reventa/exceso de insulina entregada, etc.). Campo abierto, sin límite
    # práctico de longitud — se aplica a todos los items de esta entrega.
    observaciones: Optional[str] = Field(None, max_length=8000)

class DepartmentalInsulinDeliveryResponse(BaseModel):
    id: int
    patient_id: int
    patient_nombre: str
    depto: str
    insulin_type: str
    presentacion: str
    quantity: str
    delivery_date: date
    observaciones: Optional[str] = None
    recorded_by_id: Optional[int] = None
    recorded_by_email: Optional[str] = None
    created_at: datetime

class PaginatedDepartmentalDeliveryResponse(BaseModel):
    total: int
    items: List[DepartmentalInsulinDeliveryResponse]

class DepartmentalInsulinDeliveryObservationUpdate(BaseModel):
    """
    Payload para editar SOLO la observación de una entrega, sin tocar el
    resto de sus datos. Vía angosta exclusiva de COORDINADOR_NACIONAL/
    SUPER_ADMIN (que no pueden usar PUT /entregas-insulina/{id} completo,
    reservado a quien puede registrar entregas). El responsable
    departamental corrige la observación junto con el resto de la entrega
    a través de ese otro endpoint.
    """
    observaciones: Optional[str] = Field(None, max_length=8000)

class DepartmentalInsulinDeliveryUpdate(BaseModel):
    """
    Payload para corregir una entrega ya registrada (tipo, presentación,
    cantidad, fecha, observaciones) — para cuando el responsable
    departamental se da cuenta de un error después de guardarla. A
    diferencia de la observación (ver DepartmentalInsulinDeliveryObservationUpdate),
    esta vía es de RESPONSABLE_DEPARTAMENTAL/SUPER_ADMIN — la misma
    autorización que registrar la entrega — y queda abierta sin ventana de
    tiempo mientras se siguen haciendo entregas en campo. No incluye
    patient_id: si se equivocó de beneficiario, es un error distinto a un
    dato mal cargado.
    """
    insulin_type: str = Field(..., min_length=1, max_length=200)
    presentacion: PresentacionInsulina
    quantity: str = Field(..., min_length=1, max_length=100)
    delivery_date: Optional[date] = None
    observaciones: Optional[str] = Field(None, max_length=8000)

class DepartmentalResponsableItem(BaseModel):
    id: int
    email: str
    depto_asignado: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class InsulinShipmentItem(BaseModel):
    insulin_type: str = Field(..., min_length=1, max_length=200)
    presentacion: PresentacionInsulina
    quantity: str = Field(..., min_length=1, max_length=100)

class InsulinShipmentCreate(BaseModel):
    recipient_user_id: int = Field(..., gt=0)
    shipment_date: Optional[date] = None
    # Un responsable puede necesitar recibir más de un tipo de insulina en el
    # mismo envío — cada item queda como una fila propia en el historial,
    # todas con la misma fecha/destinatario.
    items: List[InsulinShipmentItem] = Field(..., min_length=1)

class InsulinShipmentResponse(BaseModel):
    id: int
    recipient_user_id: int
    recipient_email: str
    depto: str
    insulin_type: str
    presentacion: str
    quantity: str
    shipment_date: date
    recorded_by_id: Optional[int] = None
    recorded_by_email: Optional[str] = None
    created_at: datetime

class PaginatedInsulinShipmentResponse(BaseModel):
    total: int
    items: List[InsulinShipmentResponse]

# ==========================================
#   10. SCHEMAS SAPAM (AGENDAMIENTO DE CITAS)
# ==========================================

class AppointmentConfigResponse(BaseModel):
    monto_donacion: float
    duracion_cita_minutos: int
    dias_max_anticipacion: int
    whatsapp_contacto: str
    horarios: dict

class SlotAvailability(BaseModel):
    hora: str
    disponible: bool

class AppointmentAvailabilityResponse(BaseModel):
    fecha: date
    disponible: bool
    motivo: Optional[str] = None
    slots: List[SlotAvailability] = []

class AppointmentBookingResponse(BaseModel):
    id: int
    security_code: str
    fecha_cita: date
    hora_cita: time
    nombre_completo: str

class BlockedDayCreate(BaseModel):
    fecha: date
    motivo: Optional[str] = None

class BlockedDayResponse(BaseModel):
    id: int
    fecha: date
    motivo: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ClinicalNoteUpdate(BaseModel):
    nota: str = Field(..., min_length=1)

class AppointmentAgendaItem(BaseModel):
    id: int
    nombres: str
    ap_paterno: str
    ap_materno: Optional[str] = None
    ci: str
    fecha_nac: date
    hora_cita: time
    nota_consulta: Optional[str] = None
    nota_consulta_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class AppointmentHistoryItem(BaseModel):
    id: int
    fecha_cita: date
    hora_cita: time
    estado: str
    motivo_rechazo: Optional[str] = None
    security_code: Optional[str] = None
    revisado_manualmente_at: Optional[datetime] = None
    eximido_at: Optional[datetime] = None
    motivo_exencion: Optional[str] = None
    nota_consulta: Optional[str] = None
    nota_consulta_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SocialCaseApproval(BaseModel):
    motivo: Optional[str] = Field(None, max_length=300)


class AdminSocialCaseAppointmentCreate(BaseModel):
    nombres: str = Field(..., min_length=1)
    ap_paterno: str = Field(..., min_length=1)
    ap_materno: Optional[str] = None
    ci: str = Field(..., min_length=1)
    fecha_nac: date
    fecha_cita: date
    hora_cita: str
    motivo: Optional[str] = Field(None, max_length=300)


# ==========================================
#   11. SCHEMAS GALERÍA (PÁGINA PÚBLICA)
# ==========================================

class GalleryPhotoResponse(BaseModel):
    id: int
    url: str
    caption: Optional[str] = None
    orden: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GalleryPhotoUpdate(BaseModel):
    caption: Optional[str] = Field(None, max_length=200)
    orden: Optional[int] = None


# ==========================================
#   12. SCHEMAS SITE ASSETS (QR DE PAGO)
# ==========================================

SiteAssetKey = Literal["qr_donaciones", "qr_compromisos", "qr_consultas"]

class SiteAssetResponse(BaseModel):
    key: str
    url: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
#   13. SCHEMAS CONTACTO (PÁGINA PÚBLICA)
# ==========================================

class SiteContactInfoResponse(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    facebook_url: Optional[str] = None
    instagram_url: Optional[str] = None
    whatsapp_number: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SiteContactInfoUpdate(BaseModel):
    phone: Optional[str] = Field(None, max_length=40)
    email: Optional[str] = Field(None, max_length=160)
    facebook_url: Optional[str] = Field(None, max_length=300)
    instagram_url: Optional[str] = Field(None, max_length=300)
    whatsapp_number: Optional[str] = Field(None, max_length=40)


# ==========================================
#   14. SCHEMAS EVALUACIÓN SOCIOECONÓMICA
# ==========================================

class SocialEvaluationCreate(BaseModel):
    """
    Payload enviado por el evaluador social para registrar/actualizar
    la evaluación socioeconómica de un beneficiario.
    Las URLs de evidencias se generan en el frontend tras subir a Firebase.
    """
    patient_id: int = Field(..., gt=0)

    # Demográficos
    departamento: str = Field(..., max_length=80)
    integrantes_hogar: int = Field(..., ge=1, description="Mínimo 1 integrante en el hogar")
    dependientes: int = Field(0, ge=0)

    # Vivienda
    tipo_vivienda: str = Field(..., max_length=60)
    monto_alquiler: float = Field(0.0, ge=0.0)

    # Salud
    tiene_seguro: bool = False
    tipo_seguro: Optional[str] = Field(None, max_length=80)

    # Ingresos
    condicion_laboral: Optional[str] = Field(None, max_length=80)
    ingreso_titular: float = Field(0.0, ge=0.0)
    ingreso_conyuge: float = Field(0.0, ge=0.0)
    ingreso_otros_familiares: float = Field(0.0, ge=0.0, description="Otros miembros del hogar")

    # Ayuda externa y endeudamiento
    recibe_ayuda_otra_institucion: bool = False
    nombre_institucion_ayuda: Optional[str] = Field(None, max_length=160)
    tiene_deudas_comprometen_ingresos: bool = False
    monto_deuda_mensual: float = Field(0.0, ge=0.0)

    # Servicios del hogar y su costo (cada monto solo entra al CFNR si el
    # servicio correspondiente está marcado como True)
    tiene_agua: bool = False
    monto_agua: float = Field(0.0, ge=0.0)
    tiene_luz: bool = False
    monto_luz: float = Field(0.0, ge=0.0)
    tiene_gas_domiciliario: bool = False
    monto_gas_domiciliario: float = Field(0.0, ge=0.0)
    tiene_internet: bool = False
    monto_internet: float = Field(0.0, ge=0.0)

    # Transporte (pasajes / movilidad, Bs/mes)
    monto_transporte: float = Field(0.0, ge=0.0)

    # Evidencias (URLs de Firebase Storage, opcionales al momento de crear)
    foto_ci_url: Optional[str] = Field(None, max_length=500)
    foto_fachada_url: Optional[str] = Field(None, max_length=500)
    foto_sala_url: Optional[str] = Field(None, max_length=500)
    foto_dormitorio_url: Optional[str] = Field(None, max_length=500)

    # --- Cumplimiento Legal Boliviano ---
    # Art. 130 CPE + Ley 164 de Telecomunicaciones: Consentimiento Habeas Data
    habeas_data_accepted: bool = Field(
        ...,
        description="El beneficiario debe autorizar explícitamente el tratamiento de sus datos personales."
    )
    # Consentimiento para el uso de imágenes únicamente en auditoría interna
    imagen_consent_accepted: bool = Field(
        ...,
        description="El beneficiario autoriza el uso de las fotografías exclusivamente para auditoría socioeconómica."
    )


class SocialEvaluationSelfCreate(BaseModel):
    """
    Payload enviado por el propio beneficiario (autoservicio) para registrar
    o actualizar su evaluación socioeconómica. Idéntico a
    `SocialEvaluationCreate` pero sin `patient_id`, que se resuelve del
    usuario autenticado.
    """
    # Demográficos
    departamento: str = Field(..., max_length=80)
    integrantes_hogar: int = Field(..., ge=1, description="Mínimo 1 integrante en el hogar")
    dependientes: int = Field(0, ge=0)

    # Vivienda
    tipo_vivienda: str = Field(..., max_length=60)
    monto_alquiler: float = Field(0.0, ge=0.0)

    # Salud
    tiene_seguro: bool = False
    tipo_seguro: Optional[str] = Field(None, max_length=80)

    # Ingresos
    condicion_laboral: Optional[str] = Field(None, max_length=80)
    ingreso_titular: float = Field(0.0, ge=0.0)
    ingreso_conyuge: float = Field(0.0, ge=0.0)
    ingreso_otros_familiares: float = Field(0.0, ge=0.0, description="Otros miembros del hogar")

    # Ayuda externa y endeudamiento
    recibe_ayuda_otra_institucion: bool = False
    nombre_institucion_ayuda: Optional[str] = Field(None, max_length=160)
    tiene_deudas_comprometen_ingresos: bool = False
    monto_deuda_mensual: float = Field(0.0, ge=0.0)

    # Servicios del hogar y su costo (cada monto solo entra al CFNR si el
    # servicio correspondiente está marcado como True)
    tiene_agua: bool = False
    monto_agua: float = Field(0.0, ge=0.0)
    tiene_luz: bool = False
    monto_luz: float = Field(0.0, ge=0.0)
    tiene_gas_domiciliario: bool = False
    monto_gas_domiciliario: float = Field(0.0, ge=0.0)
    tiene_internet: bool = False
    monto_internet: float = Field(0.0, ge=0.0)

    # Transporte (pasajes / movilidad, Bs/mes)
    monto_transporte: float = Field(0.0, ge=0.0)

    # Evidencias (URLs de Firebase Storage, ya subidas vía /me/upload-document)
    foto_ci_url: Optional[str] = Field(None, max_length=500)
    foto_fachada_url: Optional[str] = Field(None, max_length=500)
    foto_sala_url: Optional[str] = Field(None, max_length=500)
    foto_dormitorio_url: Optional[str] = Field(None, max_length=500)

    # --- Cumplimiento Legal Boliviano ---
    habeas_data_accepted: bool = Field(
        ...,
        description="El beneficiario debe autorizar explícitamente el tratamiento de sus datos personales."
    )
    imagen_consent_accepted: bool = Field(
        ...,
        description="El beneficiario autoriza el uso de las fotografías exclusivamente para auditoría socioeconómica."
    )


class SocialEvaluationReviewUpdate(BaseModel):
    """
    Payload enviado por el staff (SUPER_ADMIN / EVALUADOR_SOCIAL) para avalar
    o rechazar una evaluación.
    - RECHAZADO: rechazo estándar (Nivel 1) — aplica un cooldown temporal.
    - RECHAZADO_FRAUDE: rechazo por falsedad/depuración (Nivel 2) — suspende
      permanentemente al beneficiario hasta que un SUPER_ADMIN lo reactive.
    - categoria_final: obligatoria al APROBAR. El sistema sugiere una
      categoría (categoria_asignada, calculada por CFNR); el entrevistador
      la confirma o la corrige aquí, y esa es la que queda vigente.
    - monto_comprometido: obligatorio solo cuando categoria_final es MEDIA.
      ALTA y BAJA quedan con exoneración total (no pagan aporte); MEDIA no se
      exonera del todo, sino que paga el monto reducido que aquí fija el
      entrevistador, y ese monto queda cerrado para el beneficiario.
    - exclusion_sugerida: solo aplica con categoria_final BAJA. Es una
      sugerencia del entrevistador para que un SUPER_ADMIN evalúe excluir al
      beneficiario del programa por contar con medios económicos suficientes
      para sostener su condición sin la Fundación. No cambia el estado del
      beneficiario por sí sola; requiere motivo_exclusion_sugerida.
    """
    decision: Literal["APROBADO", "RECHAZADO", "RECHAZADO_FRAUDE"]
    motivo: Optional[str] = Field(None, max_length=1000)
    categoria_final: Optional[Literal["ALTA", "MEDIA", "BAJA"]] = None
    monto_comprometido: Optional[float] = Field(None, gt=0)
    exclusion_sugerida: bool = False
    motivo_exclusion_sugerida: Optional[str] = Field(None, max_length=1000)


class SocialEvaluationHistoryItem(BaseModel):
    """Snapshot histórico de un veredicto (aprobación/rechazo) pasado, tomado de AuditLog."""
    id: int
    actor_id: Optional[int] = None
    accion: str
    payload: Optional[dict] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SocialEvaluationEligibility(BaseModel):
    """Resultado de la verificación de elegibilidad para enviar una nueva evaluación."""
    puede_evaluar: bool
    motivo: Optional[str] = None
    suspendido: bool = False
    bloqueado_hasta: Optional[date] = None


class SocialEvaluationInterviewUpdate(BaseModel):
    """
    Payload enviado por el staff para registrar que se realizó la entrevista
    virtual (por medios externos al sistema) con el beneficiario. Requisito
    obligatorio antes de poder avalar o rechazar la evaluación.
    """
    notas: Optional[str] = Field(None, max_length=10000)


class SocialEvaluationExtraordinariaCreate(BaseModel):
    """
    Payload enviado por EVALUADOR_SOCIAL/SUPER_ADMIN para registrar una
    evaluación extraordinaria: para beneficiarios imposibilitados (a varios
    niveles) de completar el formulario digital estándar. Reemplaza todo el
    cuestionario de ingresos/vivienda/servicios por un informe de una
    entrevista telefónica; la creación ya es la decisión final (no pasa por
    un aval posterior separado), así que aquí mismo se fija la categoría
    (o el rechazo).
    """
    patient_id: int = Field(..., gt=0)

    # Justificación explícita de por qué no fue posible el llenado digital.
    justificacion_extraordinaria: str = Field(..., min_length=20, max_length=2000)
    # Informe basado en la entrevista telefónica — se guarda como
    # entrevista_notas (mismo campo que usa el flujo normal).
    informe_entrevista: str = Field(..., min_length=20, max_length=10000)
    # El evaluador acepta toda la responsabilidad de esta categorización,
    # hecha sin el cálculo automático de CFNR. Debe venir explícitamente en true.
    responsabilidad_aceptada: Literal[True]
    # Consentimiento verbal de Habeas Data (Art. 130 CPE / Ley 164), obtenido
    # por teléfono y confirmado aquí por el evaluador. No se pide
    # imagen_consent_accepted porque este flujo no sube evidencias fotográficas.
    habeas_data_accepted: Literal[True]

    decision: Literal["APROBADO", "RECHAZADO", "RECHAZADO_FRAUDE"]
    categoria_final: Optional[Literal["ALTA", "MEDIA", "BAJA"]] = None
    monto_comprometido: Optional[float] = Field(None, gt=0)
    motivo: Optional[str] = Field(None, max_length=1000)


class SocialEvaluationResponse(BaseModel):
    id: int
    patient_id: int
    patient_nombre: Optional[str] = None
    patient_ci: Optional[str] = None
    evaluator_id: Optional[int] = None

    # Demográficos
    departamento: str
    integrantes_hogar: int
    dependientes: int

    # Vivienda
    tipo_vivienda: str
    monto_alquiler: float

    # Salud e Ingresos
    tiene_seguro: bool
    tipo_seguro: Optional[str] = None
    condicion_laboral: Optional[str] = None
    ingreso_titular: float
    ingreso_conyuge: float
    ingreso_otros_familiares: float = 0.0

    # Ayuda externa y endeudamiento
    recibe_ayuda_otra_institucion: bool = False
    nombre_institucion_ayuda: Optional[str] = None
    tiene_deudas_comprometen_ingresos: bool = False
    monto_deuda_mensual: float = 0.0

    # Servicios del hogar y su costo
    tiene_agua: bool = False
    monto_agua: float = 0.0
    tiene_luz: bool = False
    monto_luz: float = 0.0
    tiene_gas_domiciliario: bool = False
    monto_gas_domiciliario: float = 0.0
    tiene_internet: bool = False
    monto_internet: float = 0.0

    # Transporte (pasajes / movilidad, Bs/mes)
    monto_transporte: float = 0.0

    # Resultados calculados (CFNR)
    ingreso_per_capita: float
    costo_vida_estimado: float = 0.0
    cfnr: float = 0.0
    categoria_asignada: str
    categoria_final: Optional[str] = None
    estado_alerta: str
    exclusion_sugerida: bool = False
    motivo_exclusion_sugerida: Optional[str] = None

    # Evidencias
    foto_ci_url: Optional[str] = None
    foto_fachada_url: Optional[str] = None
    foto_sala_url: Optional[str] = None
    foto_dormitorio_url: Optional[str] = None

    # Cumplimiento legal
    habeas_data_accepted: bool = False
    imagen_consent_accepted: bool = False
    ip_address: Optional[str] = None

    # Revisión / Aval del staff
    estado_revision: str = "PENDIENTE"
    reviewer_id: Optional[int] = None
    revisado_at: Optional[datetime] = None
    motivo_rechazo: Optional[str] = None

    # Entrevista virtual previa al veredicto
    entrevista_realizada: bool = False
    entrevista_fecha: Optional[datetime] = None
    entrevista_notas: Optional[str] = None

    # Evaluación extraordinaria (imposibilidad de llenado digital)
    es_extraordinaria: bool = False
    justificacion_extraordinaria: Optional[str] = None
    responsabilidad_aceptada: bool = False

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- REPORTE DE DISTRIBUCIÓN DESDE EL EXCEL DE UNA DONACIÓN (no guarda nada) ---
class DonationExcelLine(BaseModel):
    fila: int
    producto: str
    insulina: str
    cantidad: int
    presentacion_ml: float
    concentracion_ui_ml: int
    ui_por_envase: float
    ui_total: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None


class DonationExcelRowError(BaseModel):
    fila: int
    producto: str
    mensaje: str


class DistributionPriorityBand(BaseModel):
    """Resumen de un grupo de prioridad: su margen y cómo quedó el reparto."""

    grupo: int
    nombre: str
    margen_min_pct: float
    margen_max_pct: float
    beneficiarios: int
    tratamientos: int
    cobertura_pct: float
    en_margen: int
    bajo_minimo: int
    sobre_maximo: int
    en_cero: int
    cobertura_min_pct: Optional[float] = None
    cobertura_max_pct: Optional[float] = None


class DistributionBelowMinItem(BaseModel):
    """Tratamiento que quedó por debajo del mínimo de su margen, con lo que le falta."""

    patient_id: int
    nombre_completo: str
    ci: Optional[str] = None
    estado: Optional[str] = None
    grupo_prioridad: int
    grupo_prioridad_nombre: str
    insulina: str
    sustituto: Optional[str] = None
    dosis_diaria: float
    necesidad_ui: float
    entregado_ui: float
    cobertura_pct: float
    margen_min_pct: float
    falta_ui: float
    # Envases de 300 UI que habría que sumar para llegar al mínimo (referencia).
    envases_faltantes: int
    motivo: str


class DistributionReportResult(DistributionPlanResult):
    archivo: str
    filas_leidas: int
    filas_con_error: List[DonationExcelRowError] = []
    donacion: List[DonationExcelLine] = []
    estados_considerados: List[str] = []
    # Personas del Registro Asistido que entraron en el cálculo.
    asistidos_incluidos: int = 0
    # Un resumen por grupo de prioridad (menores, tipo 1, adulto mayor tipo 2, tipo 2).
    prioridades: List[DistributionPriorityBand] = []
    # Tratamientos que quedaron bajo el mínimo de su margen y qué les falta.
    bajo_minimo: List[DistributionBelowMinItem] = []
    pacientes: List[DistributionReportPatient] = []


# --- ALMACÉN: INGRESO POR EXCEL Y REPARTO CONSOLIDADO ---
class WarehouseIntakeSummary(BaseModel):
    id: int
    archivo: str
    filas: int
    envases: int
    ui_total: float
    created_at: datetime
    autor: Optional[str] = None


class WarehouseIntakePreview(BaseModel):
    """Lo que se ingresaría con el Excel. En el almacén el lote y el vencimiento son obligatorios."""

    archivo: str
    filas_leidas: int
    filas: List[DonationExcelLine] = []
    errores: List[DonationExcelRowError] = []
    envases: int = 0
    ui_total: float = 0.0
    puede_ingresar: bool = False
    # El mismo archivo ya se ingresó antes: no se puede ingresar dos veces.
    ingreso_previo: Optional[WarehouseIntakeSummary] = None


class WarehouseIntakeResult(WarehouseIntakeSummary):
    lotes_creados: int
    productos_nuevos: int


class WarehouseStockLot(BaseModel):
    lot_id: int
    donation_id: int
    producto: str
    insulina: Optional[str] = None  # None: el nombre no corresponde al catálogo de insulinas
    presentacion_ml: Optional[float] = None
    concentracion_ui_ml: Optional[int] = None
    ui_por_envase: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None
    cantidad_total: int
    disponibles: int
    vencido: bool = False
    ingreso_id: Optional[int] = None
    ingreso_archivo: Optional[str] = None


class WarehouseDistributionLot(BaseModel):
    """Un lote del stock con el que se calculó el reparto y cómo quedó."""

    lot_id: int
    donation_id: int
    producto: str
    insulina: str
    presentacion_ml: Optional[float] = None
    concentracion_ui_ml: Optional[int] = None
    ui_por_envase: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None
    disponibles: int
    asignados: int
    reserva: int
    sobrante: int


class WarehouseDistributionResult(DistributionPlanResult):
    estados_considerados: List[str] = []
    asistidos_incluidos: int = 0
    prioridades: List[DistributionPriorityBand] = []
    bajo_minimo: List[DistributionBelowMinItem] = []
    pacientes: List[DistributionReportPatient] = []
    stock: List[WarehouseDistributionLot] = []


class WarehouseProposalLine(BaseModel):
    beneficiario_id: int
    insulina: str
    lot_id: int
    envases: int


class WarehouseSwapResponse(BaseModel):
    id: int
    created_at: datetime
    autor: Optional[str] = None
    beneficiario_a: int
    nombre_a: str
    insulina_a: str
    lot_a_id: int
    producto_a: str
    envases_a: int
    beneficiario_b: int
    nombre_b: str
    insulina_b: str
    lot_b_id: int
    producto_b: str
    envases_b: int
    ui: float


class WarehouseDistributionOrigin(BaseModel):
    """Un packing list (ingreso al almacén) del que salen envases asignados en un reparto."""

    # None: lotes cargados antes del ingreso por Excel (no vienen de ningún packing list).
    ingreso_id: Optional[int] = None
    archivo: Optional[str] = None
    ingresado_at: Optional[datetime] = None
    lotes: int
    envases: int
    ui: float


class WarehouseDistributionSummary(BaseModel):
    id: int
    estado: Literal["BORRADOR", "CONSOLIDADO", "DESCARTADO"]
    dias: int
    created_at: datetime
    autor: Optional[str] = None
    consolidated_at: Optional[datetime] = None
    consolidado_por: Optional[str] = None
    discarded_at: Optional[datetime] = None
    beneficiarios: int = 0
    envases: int = 0
    asignado_ui: float = 0.0
    intercambios: int = 0
    # De qué packing lists salen los envases asignados (la reserva y el sobrante no cuentan: quedan en el almacén).
    ingresos: List[WarehouseDistributionOrigin] = []


class InsulinControlPhoto(BaseModel):
    """Foto de control que subió el beneficiario desde su portal: `envases` (sus insulinas ya usadas, reglamento
    art. 17 b) o `hba1c` (su último resultado de hemoglobina glucosilada, art. 8; imagen o PDF)."""

    id: int
    tipo: Literal["envases", "hba1c"]
    url: str
    subida_at: datetime
    # PENDIENTE: por revisar. APROBADA: ya no se cambia (la próxima es otra). OBSERVADA: debe subir otra (el motivo,
    # en `observacion`).
    estado: Literal["PENDIENTE", "APROBADA", "OBSERVADA"]
    observacion: Optional[str] = None
    revisada_at: Optional[datetime] = None
    revisada_por: Optional[str] = None  # solo lo ve el personal


class InsulinControlPhotos(BaseModel):
    """La foto más reciente de cada tipo."""

    foto_envases: Optional[InsulinControlPhoto] = None
    foto_hba1c: Optional[InsulinControlPhoto] = None


class InsulinControlPhotoListItem(InsulinControlPhoto):
    """Para la revisión del SUPER_ADMIN: la foto y de quién es."""

    beneficiario_id: int
    nombre_completo: str
    ci: Optional[str] = None


class InsulinControlPhotoReview(BaseModel):
    """El SUPER_ADMIN aprueba la foto o la observa diciendo qué debe corregir el beneficiario."""

    estado: Literal["APROBADA", "OBSERVADA"]
    observacion: Optional[str] = Field(None, max_length=300)

    @model_validator(mode="after")
    def _motivo_al_observar(self):
        motivo = (self.observacion or "").strip()
        if self.estado == "OBSERVADA" and len(motivo) < 3:
            raise ValueError("Indique qué debe corregir el beneficiario.")
        self.observacion = motivo if self.estado == "OBSERVADA" else None
        return self


class WarehouseNoticeStatus(InsulinControlPhotos):
    """Si el beneficiario vio en su portal el aviso de lo que le corresponde en un reparto consolidado, y sus fotos
    de control más recientes (con su revisión)."""

    beneficiario_id: int
    nombre_completo: str
    ci: Optional[str] = None
    # VISTO: pulsó «Entendido». PENDIENTE: tiene cuenta y aún no lo vio. SIN_CUENTA: su ficha no tiene usuario
    # para entrar al portal. SIN_PORTAL: Registro Asistido (se le avisa por su persona referente).
    estado: Literal["VISTO", "PENDIENTE", "SIN_CUENTA", "SIN_PORTAL"]
    visto_at: Optional[datetime] = None


class WarehouseDistributionDetail(WarehouseDistributionSummary):
    resultado: WarehouseDistributionResult
    propuesta: List[WarehouseProposalLine] = []
    intercambios_detalle: List[WarehouseSwapResponse] = []
    # Solo en BORRADOR: si el stock del almacén sigue siendo el del cálculo. Si cambió (otro ingreso, otro
    # reparto, un lote que venció), hay que volver a calcular antes de consolidar.
    stock_vigente: bool = True
    stock_cambios: List[str] = []
    # Solo en CONSOLIDADO: la ventana de entrega y las indicaciones del aviso, y quién lo vio en su portal.
    entrega_desde: Optional[date] = None
    entrega_hasta: Optional[date] = None
    aviso_mensaje: Optional[str] = None
    avisos: List[WarehouseNoticeStatus] = []


class WarehouseConsolidate(BaseModel):
    # Indicaciones para los beneficiarios que acompañan el aviso del portal (p. ej. qué llevar al recogerla).
    mensaje: Optional[str] = Field(None, max_length=500)
    # Del … al … se entrega (el día y la hora se coordinan con el(la) responsable del departamento). Sin fechas,
    # del 1 al 10 del mes siguiente.
    entrega_desde: Optional[date] = None
    entrega_hasta: Optional[date] = None

    @model_validator(mode="after")
    def _ventana_completa(self):
        if (self.entrega_desde is None) != (self.entrega_hasta is None):
            raise ValueError("Indique desde y hasta qué fecha se entrega la insulina.")
        if self.entrega_desde and self.entrega_hasta < self.entrega_desde:
            raise ValueError("La fecha final de la entrega no puede ser anterior a la inicial.")
        return self


class WarehouseSwapOption(BaseModel):
    beneficiario_id: int
    nombre_completo: str
    ci: Optional[str] = None
    grupo_prioridad: int
    grupo_prioridad_nombre: str = ""
    es_menor: bool = False
    insulina: str  # tratamiento del otro beneficiario
    lot_id: int  # lote que entrega
    producto: str
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None
    envases: int
    ui: float
    misma_insulina: bool


class WarehouseSwapOptions(BaseModel):
    beneficiario_id: int
    insulina: str
    lot_id: int
    producto: str
    envases: int
    ui: float
    opciones: List[WarehouseSwapOption] = []


class WarehouseSwapCreate(BaseModel):
    """A (beneficiario_id) entrega `envases` del lote `lot_id` y recibe `con_envases` del lote `con_lot_id` de B."""

    beneficiario_id: int
    insulina: str = Field(..., max_length=40)
    lot_id: int
    envases: int = Field(..., gt=0)
    con_beneficiario_id: int
    con_insulina: str = Field(..., max_length=40)
    con_lot_id: int
    con_envases: int = Field(..., gt=0)


class WarehouseBeneficiaryMatch(BaseModel):
    """Un beneficiario que aparece en los repartos guardados (nombre y CI del reparto más reciente)."""

    beneficiario_id: int  # negativo: persona del Registro Asistido
    nombre_completo: str
    ci: Optional[str] = None
    registro_asistido: bool = False
    repartos: int
    ultimo_reparto: datetime


class WarehouseBeneficiaryDelivery(BaseModel):
    """Lo que un beneficiario recibe en un reparto, tal como quedó guardado."""

    distribution_id: int
    estado: Literal["BORRADOR", "CONSOLIDADO", "DESCARTADO"]
    dias: int
    created_at: datetime
    consolidated_at: Optional[datetime] = None
    envases: int = 0
    ui: float = 0.0
    # Intercambios del reparto en los que participó esta persona.
    intercambios: int = 0
    paciente: DistributionReportPatient


class WarehouseBeneficiaryHistory(BaseModel):
    beneficiario_id: int
    nombre_completo: str
    ci: Optional[str] = None
    registro_asistido: bool = False
    repartos: List[WarehouseBeneficiaryDelivery] = []


# --- AVISO DEL REPARTO EN EL PORTAL DEL BENEFICIARIO ---
class InsulinNoticeProduct(BaseModel):
    producto: str
    envases: int
    ui: float
    lote: Optional[str] = None
    fecha_venc: Optional[date] = None


class InsulinNoticeTreatment(BaseModel):
    insulina: str
    # Dosis con la que se calculó (en menores puede estar limitada a 30 UI/día) y la registrada en su ficha.
    dosis_diaria: float
    dosis_registrada: float
    dosis_limitada: bool = False
    # Insulina que recibe en lugar de parte de la suya (sustituto permitido).
    sustituto: Optional[str] = None
    envases: int
    ui: float
    dias_cubiertos: int
    productos: List[InsulinNoticeProduct] = []


class InsulinNoticeOut(BaseModel):
    """Lo que le corresponde a un beneficiario en un reparto consolidado, como lo ve en su portal."""

    id: int
    distribution_id: int
    consolidated_at: Optional[datetime] = None
    dias: int
    # Del … al … se entrega; el día y la hora los coordina con el(la) responsable de su departamento.
    entrega_desde: Optional[date] = None
    entrega_hasta: Optional[date] = None
    mensaje: Optional[str] = None
    visto_at: Optional[datetime] = None
    envases: int
    ui: float
    tratamientos: List[InsulinNoticeTreatment] = []


class InsulinNoticeSeen(BaseModel):
    id: int
    visto_at: datetime


# ==========================================
#   REGISTRO ASISTIDO POR SITUACIÓN EXCEPCIONAL
#   Los datos de la persona asistida son opcionales (Art. 9 del reglamento); la persona referente y su
#   vínculo, en cambio, son obligatorios porque es quien recibe la insulina para entregarla.
# ==========================================
AssistedEntidadTipo = Literal[
    "CENTRO_ACOGIDA", "RECINTO_PENITENCIARIO", "CENTRO_REINTEGRACION", "HOGAR_ALBERGUE",
    "ASILO_LARGA_ESTANCIA", "CENTRO_ESPECIALIZADO", "CASA_REFUGIO", "COMUNIDAD", "SITUACION_CALLE", "OTRO",
]
AssistedReferenteVinculo = Literal["FAMILIAR", "CONOCIDO", "REFERIDO_POR_TERCEROS", "AMISTAD"]
AssistedRangoEdad = Literal["0-11", "12-17", "18-59", "60+"]
AssistedTipoDiabetes = Literal["Tipo 1", "Tipo 2", "Gestacional", "Otra"]
AssistedCeseCausa = Literal["FALLECIMIENTO", "RENUNCIA", "SIN_NECESIDAD", "TRASLADO_REGIMEN_ORDINARIO", "FALTA_GRAVE"]
AssistedReceptorTipo = Literal["PERSONA", "PERSONA_REFERENTE", "PERSONAL_SALUD", "OTRO_MEDIO"]
AssistedConstanciaTipo = Literal["FIRMA", "HUELLA", "CONFIRMACION", "TESTIMONIO_PERSONAL", "NINGUNA"]


def _blank_to_none(value):
    """Un campo vacío o con solo espacios es «sin dato»: nunca bloquea el registro."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class AssistedTreatmentIn(BaseModel):
    insulina: str = Field(..., min_length=1, max_length=120)
    dosis_diaria: Optional[float] = Field(None, ge=0, le=1000)

    _strip = field_validator("insulina", mode="before")(_blank_to_none)


class AssistedRegistrationFields(BaseModel):
    """Datos de la persona asistida y de su entidad: todos opcionales."""
    nombre: Optional[str] = Field(None, max_length=160)
    ci: Optional[str] = Field(None, max_length=32)
    fecha_nacimiento: Optional[date] = None
    rango_edad: Optional[AssistedRangoEdad] = None
    edad_aproximada: Optional[int] = Field(None, ge=0, le=120)
    depto: Optional[str] = Field(None, max_length=80)
    municipio: Optional[str] = Field(None, max_length=120)
    ciudad_localidad: Optional[str] = Field(None, max_length=120)
    tipo_diabetes: Optional[AssistedTipoDiabetes] = None
    anios_diabetes: Optional[int] = Field(None, ge=0, le=99)
    complicaciones_otras: Optional[str] = Field(None, max_length=500)
    entidad_nombre: Optional[str] = Field(None, max_length=200)
    entidad_tipo: Optional[AssistedEntidadTipo] = None
    insumos_requeridos: Optional[str] = Field(None, max_length=500)
    urgente: Optional[bool] = None

    _blank = field_validator(
        "nombre", "ci", "fecha_nacimiento", "rango_edad", "depto", "municipio", "ciudad_localidad", "tipo_diabetes",
        "complicaciones_otras", "entidad_nombre", "entidad_tipo", "insumos_requeridos",
        mode="before",
    )(_blank_to_none)

    @field_validator("fecha_nacimiento")
    @classmethod
    def _birth_date_is_plausible(cls, value):
        if value is not None and not (date(1900, 1, 1) <= value <= date.today()):
            raise ValueError("La fecha de nacimiento no es válida.")
        return value


class AssistedRegistrationCreate(AssistedRegistrationFields):
    # Obligatorios: quien recibe la insulina para entregarla y su vínculo (sin «no se sabe»).
    referente_id: int
    referente_vinculo: AssistedReferenteVinculo
    treatments: List[AssistedTreatmentIn] = []
    # El Evaluador Social comunicó el compromiso de buen uso a la Persona Referente (Art. 13).
    buen_uso_comunicado: bool = False


class AssistedRegistrationUpdate(AssistedRegistrationFields):
    # Se pueden cambiar, pero nunca dejar en blanco.
    referente_id: Optional[int] = None
    referente_vinculo: Optional[AssistedReferenteVinculo] = None
    # Si viene, reemplaza la lista de insulinas.
    treatments: Optional[List[AssistedTreatmentIn]] = None
    buen_uso_comunicado: Optional[bool] = None


class AssistedReferentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nombre_completo: str
    ci: Optional[str] = None
    telefono: Optional[str] = None
    foto_url: Optional[str] = None
    # Registros activos de los que es persona referente (incluido el actual).
    registros_activos: int = 0
    # Códigos internos de esos registros (solo en el detalle de la persona referente).
    codigos: List[str] = []


class AssistedDenyRequest(BaseModel):
    motivo: str = Field(..., min_length=10, max_length=1000)


class AssistedCeseRequest(BaseModel):
    causa: AssistedCeseCausa
    detalle: Optional[str] = Field(None, max_length=1000)
    # Solo con TRASLADO_REGIMEN_ORDINARIO: la ficha del registro ordinario, si ya existe.
    patient_id: Optional[int] = None

    _blank = field_validator("detalle", mode="before")(_blank_to_none)


class AssistedDeliveryCreate(BaseModel):
    fecha: Optional[date] = None
    insumo: str = Field(..., min_length=1, max_length=160)
    cantidad: str = Field(..., min_length=1, max_length=60)
    receptor_tipo: Optional[AssistedReceptorTipo] = None
    receptor_nombre: Optional[str] = Field(None, max_length=160)
    # Opcional: la imposibilidad de obtener constancia nunca impide la entrega (Art. 14 II).
    constancia_tipo: Optional[AssistedConstanciaTipo] = None

    _blank = field_validator("insumo", "cantidad", "receptor_tipo", "receptor_nombre", "constancia_tipo", mode="before")(_blank_to_none)


class AssistedTreatmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    insulina: str
    dosis_diaria: Optional[float] = None


class AssistedDeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fecha: date
    insumo: str
    cantidad: str
    receptor_tipo: Optional[str] = None
    receptor_nombre: Optional[str] = None
    constancia_tipo: Optional[str] = None
    entregado_por: Optional[str] = None


class AssistedRegistrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: Optional[str] = None
    estado: str
    nombre: Optional[str] = None
    ci: Optional[str] = None
    fecha_nacimiento: Optional[date] = None
    rango_edad: Optional[str] = None
    edad_aproximada: Optional[int] = None
    depto: Optional[str] = None
    municipio: Optional[str] = None
    ciudad_localidad: Optional[str] = None
    tipo_diabetes: Optional[str] = None
    anios_diabetes: Optional[int] = None
    complicaciones_otras: Optional[str] = None
    entidad_nombre: Optional[str] = None
    entidad_tipo: Optional[str] = None
    referente_id: Optional[int] = None
    referente_vinculo: Optional[str] = None
    referente: Optional[AssistedReferentOut] = None
    # Registros anteriores a la obligatoriedad de la persona referente: faltan sus datos.
    referente_pendiente: bool = False
    insumos_requeridos: Optional[str] = None
    urgente: bool = False
    buen_uso_comunicado_at: Optional[datetime] = None
    motivo_denegacion: Optional[str] = None
    cese_causa: Optional[str] = None
    cese_detalle: Optional[str] = None
    cese_at: Optional[datetime] = None
    patient_id: Optional[int] = None
    ultima_revision_at: Optional[datetime] = None
    # Activo y sin revisión de vigencia en los últimos 6 meses (Art. 20 c).
    revision_vencida: bool = False
    created_at: Optional[datetime] = None
    treatments: List[AssistedTreatmentOut] = []
    total_entregas: int = 0
    ultima_entrega: Optional[date] = None


class AssistedRegistrationDetail(AssistedRegistrationOut):
    deliveries: List[AssistedDeliveryOut] = []
