# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


TIPOS_INTERACCION_VALIDOS = {"CLICK", "GUARDADO", "RESERVA", "VISTA"}
TIPOS_ITEM_VALIDOS        = {"DESTINO", "ALOJAMIENTO", "ACTIVIDAD"}


# ── Excepciones de reglas de negocio e infraestructura ───────
class UsuarioNoEncontradoError(Exception):
    """Error cuando el perfil de usuario no existe en el sistema de analítica."""

    def __init__(self, id_usuario: str):
        super().__init__(f"El ID '{id_usuario}' no existe en el sistema de analítica.")
        self.id_usuario = id_usuario


class MotorIANoDisponibleError(Exception):
    """Error cuando el motor de recomendaciones IA está temporalmente fuera de servicio."""

    def __init__(self):
        super().__init__(
            "El motor de recomendaciones basadas en IA está temporalmente fuera de servicio."
        )


# ── Schema de ENTRADA (lo que recibe la API del cliente) ──────
class FeedbackCreate(BaseModel):
    id_usuario:       str  = Field(..., min_length=2, description="ID del usuario")
    id_item:          str  = Field(..., min_length=2, description="ID del ítem recomendado")
    tipo_interaccion: str  = Field(..., min_length=2, description="CLICK, GUARDADO, RESERVA o VISTA")
    util:             bool = Field(..., description="Indica si la recomendación fue útil")

    # ── REGLA DE NEGOCIO: normalizar identificadores ─────────
    @field_validator("id_usuario", "id_item")
    @classmethod
    def normalizar_id(cls, v: str) -> str:
        limpio = v.strip().upper()
        if not limpio:
            raise ValueError("El identificador no puede estar vacío")
        return limpio

    # ── REGLA DE NEGOCIO: validar tipo de interacción ────────
    @field_validator("tipo_interaccion")
    @classmethod
    def validar_tipo_interaccion(cls, v: str) -> str:
        limpio = v.strip().upper()
        if limpio not in TIPOS_INTERACCION_VALIDOS:
            raise ValueError(
                f"Tipo de interacción '{limpio}' no válido. Permitidos: {', '.join(sorted(TIPOS_INTERACCION_VALIDOS))}"
            )
        return limpio


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class ItemRecomendacionResponse(BaseModel):
    id_item:             str
    tipo:                str
    titulo:              str
    descripcion:         str
    porcentaje_afinidad: float
    etiquetas:           list[str]

    class Config:
        from_attributes = True


class RecomendacionesUsuarioResponse(BaseModel):
    id_usuario:      str
    modelo_version:  str
    recomendaciones: list[ItemRecomendacionResponse]

    class Config:
        from_attributes = True


class FeedbackResponse(BaseModel):
    id_feedback: str
    estado:      str

    class Config:
        from_attributes = True


# ── Modelos internos del dominio (las "entidades reales") ────
class ItemRecomendable:
    def __init__(
        self,
        id_item: str,
        tipo: str,
        titulo: str,
        descripcion: str,
        afinidad_base: float,
        etiquetas: list[str],
        es_popular: bool = False,
    ):
        self.id_item       = id_item
        self.tipo          = tipo
        self.titulo        = titulo
        self.descripcion   = descripcion
        self.afinidad_base = afinidad_base
        self.etiquetas     = etiquetas
        self.es_popular    = es_popular

    # REGLA DE NEGOCIO: ¿supera el umbral mínimo de afinidad?
    def tiene_afinidad_valida(self, ajuste_usuario: float = 0.0, umbral: float = 0.0) -> bool:
        return self.calcular_afinidad(ajuste_usuario) >= umbral

    # REGLA DE NEGOCIO: calcular afinidad ajustada entre 0.0 y 100.0
    def calcular_afinidad(self, ajuste_usuario: float = 0.0) -> float:
        valor = max(0.0, min(100.0, self.afinidad_base + ajuste_usuario))
        return round(valor, 1)

    def to_response(self, ajuste_usuario: float = 0.0) -> dict:
        return {
            "id_item":             self.id_item,
            "tipo":                self.tipo,
            "titulo":              self.titulo,
            "descripcion":         self.descripcion,
            "porcentaje_afinidad": self.calcular_afinidad(ajuste_usuario),
            "etiquetas":           self.etiquetas.copy(),
        }


class PerfilUsuarioIA:
    def __init__(
        self,
        id_usuario: str,
        tiene_historial: bool = True,
        categorias_favoritas: Optional[list[str]] = None,
    ):
        self.id_usuario           = id_usuario
        self.tiene_historial      = tiene_historial
        self.categorias_favoritas = categorias_favoritas or []
        self.ajustes_item: dict[str, float] = {}

    # REGLA DE NEGOCIO: ¿el usuario tiene historial o requiere fallback popular?
    def requiere_fallback(self) -> bool:
        return not self.tiene_historial

    # REGLA DE NEGOCIO: calibrar afinidad a partir del feedback del usuario
    def registrar_interaccion(self, id_item: str, tipo_interaccion: str, util: bool) -> None:
        delta_base = {
            "RESERVA":  4.0,
            "GUARDADO": 2.5,
            "CLICK":    1.2,
            "VISTA":    0.5,
        }.get(tipo_interaccion, 1.0)
        delta = delta_base if util else -delta_base
        actual = self.ajustes_item.get(id_item, 0.0)
        self.ajustes_item[id_item] = round(max(-30.0, min(20.0, actual + delta)), 2)
        self.tiene_historial = True


class RegistroFeedback:
    def __init__(
        self,
        id_feedback: str,
        id_usuario: str,
        id_item: str,
        tipo_interaccion: str,
        util: bool,
        estado: str = "PROCESADO",
        creado_en: Optional[str] = None,
    ):
        self.id_feedback      = id_feedback
        self.id_usuario       = id_usuario
        self.id_item          = id_item
        self.tipo_interaccion = tipo_interaccion
        self.util             = util
        self.estado           = estado
        self.creado_en        = creado_en or datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    def to_response(self) -> dict:
        return {
            "id_feedback": self.id_feedback,
            "estado":      self.estado,
        }