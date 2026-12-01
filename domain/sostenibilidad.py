# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ── Excepciones de reglas de negocio e infraestructura ───────
class ItinerarioNoEncontradoError(Exception):
    """Error cuando el itinerario solicitado no existe."""

    def __init__(self, id_itinerario: str):
        super().__init__(
            f"El identificador '{id_itinerario}' no existe o no pertenece al usuario autenticado."
        )
        self.id_itinerario = id_itinerario


class TransporteNoReconocidoError(Exception):
    """Error cuando un trayecto tiene un medio de transporte no soportado."""

    def __init__(self, tipo_transporte: str, id_trayecto: str):
        super().__init__(
            f"Tipo de transporte '{tipo_transporte}' no reconocido en el trayecto '{id_trayecto}'."
        )
        self.tipo_transporte = tipo_transporte
        self.id_trayecto = id_trayecto


class MotorAmbientalNoDisponibleError(Exception):
    """Error cuando el motor o servicio de factores de emisión está fuera de línea."""

    def __init__(
        self,
        message: str = "El servicio analítico de factores de emisión está temporalmente inactivo.",
    ):
        super().__init__(message)


# ── Schema de ENTRADA (para registrar/validar trayectos) ─────
class TrayectoCreate(BaseModel):
    id_trayecto: str = Field(..., min_length=2, description="Identificador del trayecto")
    tipo_transporte: str = Field(
        ...,
        min_length=2,
        description="Medio de transporte: AVION | VEHICULO_PARTICULAR | TRANSPORTE_PUBLICO | TREN_ELECTRICO | AUTOBUS_COMPARTIDO | BICICLETA | CAMINATA",
    )
    distancia_km: float = Field(..., gt=0, description="Distancia en kilómetros mayor a 0")
    sugerencia_alternativa: Optional[str] = Field(
        default=None, description="Sugerencia ecológica asociada al trayecto"
    )

    # ── REGLA DE NEGOCIO: normalizar identificador ───────────
    @field_validator("id_trayecto")
    @classmethod
    def limpiar_id_trayecto(cls, v: str) -> str:
        limpio = v.strip().upper()
        if not limpio:
            raise ValueError("El id_trayecto no puede estar vacío")
        return limpio

    # ── REGLA DE NEGOCIO: normalizar tipo de transporte ──────
    @field_validator("tipo_transporte")
    @classmethod
    def normalizar_transporte(cls, v: str) -> str:
        limpio = v.strip().upper()
        if not limpio:
            raise ValueError("El tipo_transporte no puede estar vacío")
        return limpio

    # ── REGLA DE NEGOCIO: distancia con dos decimales máximo ─
    @field_validator("distancia_km")
    @classmethod
    def redondear_distancia(cls, v: float) -> float:
        return round(v, 2)


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class ResumenImpactoResponse(BaseModel):
    emision_total_kg_co2: float
    nivel_impacto: str  # BAJO | MODERADO | ALTO
    equivalente_arboles_absorcion: int
    porcentaje_reduccion_vs_promedio: float

    model_config = ConfigDict(from_attributes=True)


class DesgloseTrayectoResponse(BaseModel):
    id_trayecto: str
    tipo_transporte: str
    distancia_km: float
    emision_kg_co2: float
    sugerencia_alternativa: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class HuellaItinerarioResponse(BaseModel):
    id_itinerario: str
    resumen_impacto: ResumenImpactoResponse
    desglose_trayectos: list[DesgloseTrayectoResponse]

    model_config = ConfigDict(from_attributes=True)


class AlternativaEcologicaResponse(BaseModel):
    tipo_transporte: str
    emision_estimada_kg_co2: float
    ahorro_kg_co2: float
    duracion_estimada_min: int
    costo_estimado_usd: float

    model_config = ConfigDict(from_attributes=True)


class AlternativasTrayectoResponse(BaseModel):
    id_trayecto_original: str
    emision_actual_kg_co2: float
    alternativas: list[AlternativaEcologicaResponse]

    model_config = ConfigDict(from_attributes=True)


# ── Modelos internos del dominio (las "entidades reales") ────
class Trayecto:
    def __init__(
        self,
        id_trayecto: str,
        tipo_transporte: str,
        distancia_km: float,
        sugerencia_alternativa: Optional[str] = None,
    ):
        self.id_trayecto = id_trayecto
        self.tipo_transporte = tipo_transporte
        self.distancia_km = distancia_km
        self.sugerencia_alternativa = sugerencia_alternativa

    # REGLA DE NEGOCIO: calcular emisión en kg de CO2 según factor kg/km
    def calcular_emision_kg(self, factor_kg_por_km: float) -> float:
        if factor_kg_por_km < 0:
            raise ValueError("El factor de emisión no puede ser negativo")
        return round(self.distancia_km * factor_kg_por_km, 2)

    # REGLA DE NEGOCIO: determinar si el trayecto es altamente contaminante
    def es_alta_emision(self, umbral_kg_co2: float = 100.0, factor_kg_por_km: float = 0.0) -> bool:
        return self.calcular_emision_kg(factor_kg_por_km) >= umbral_kg_co2

    def to_desglose(self, emision_kg_co2: float) -> dict:
        return {
            "id_trayecto": self.id_trayecto,
            "tipo_transporte": self.tipo_transporte,
            "distancia_km": self.distancia_km,
            "emision_kg_co2": emision_kg_co2,
            "sugerencia_alternativa": self.sugerencia_alternativa,
        }


class ItinerarioAmbiental:
    def __init__(self, id_itinerario: str, trayectos: list[Trayecto]):
        self.id_itinerario = id_itinerario
        self.trayectos = trayectos

    # REGLA DE NEGOCIO: clasificar nivel de impacto en BAJO, MODERADO o ALTO
    @staticmethod
    def clasificar_impacto(emision_total_kg: float) -> str:
        if emision_total_kg < 100.0:
            return "BAJO"
        if emision_total_kg <= 500.0:
            return "MODERADO"
        return "ALTO"

    # REGLA DE NEGOCIO: estimar árboles equivalentes para absorción de CO2
    @staticmethod
    def calcular_arboles_absorcion(emision_total_kg: float) -> int:
        if emision_total_kg <= 0:
            return 0
        return max(1, round(emision_total_kg / 21.6))

    # REGLA DE NEGOCIO: porcentaje de reducción frente a itinerario base promedio
    @staticmethod
    def calcular_reduccion_vs_promedio(
        emision_actual_kg: float, emision_base_promedio_kg: float
    ) -> float:
        if emision_base_promedio_kg <= 0:
            return 0.0
        reduccion = (
            (emision_base_promedio_kg - emision_actual_kg) / emision_base_promedio_kg
        ) * 100.0
        return round(reduccion, 1)