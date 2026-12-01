# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define las entidades y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ── Excepciones de reglas de negocio ─────────────────────────
class SaldoInsuficienteError(Exception):
    """Error cuando el saldo de puntos no alcanza para el canje."""

    def __init__(self, message: str, saldo_actual: int, puntos_requeridos: int):
        super().__init__(message)
        self.saldo_actual = saldo_actual
        self.puntos_requeridos = puntos_requeridos


class RecompensaNoDisponibleError(Exception):
    """Error cuando la recompensa está agotada, inactiva o vencida."""

    def __init__(self, message: str, codigo_error: str = "RECOMPENSA_NO_DISPONIBLE"):
        super().__init__(message)
        self.codigo_error = codigo_error


class EventoDuplicadoError(Exception):
    """Error cuando un evento ya fue procesado previamente (idempotencia)."""

    def __init__(self, message: str, evento_existente: dict[str, Any]):
        super().__init__(message)
        self.evento_existente = evento_existente


# ── Schemas de ENTRADA (lo que recibe la API del cliente) ────
class CanjeRecompensaCreate(BaseModel):
    id_recompensa: str = Field(..., min_length=2, description="ID de la recompensa a canjear")
    puntos_requeridos: Optional[int] = Field(
        default=None, ge=1, description="Puntos requeridos para validar contra el catálogo"
    )

    # ── REGLA DE NEGOCIO: normalizar identificador ───────────
    @field_validator("id_recompensa")
    @classmethod
    def limpiar_id_recompensa(cls, v: str) -> str:
        limpio = v.strip().upper()
        if not limpio:
            raise ValueError("El id_recompensa no puede estar vacío")
        return limpio


class EventoGamificacionCreate(BaseModel):
    event_id: str = Field(..., min_length=3, description="Identificador único del evento")
    event_type: str = Field(
        ...,
        description="Tipo de evento: ITINERARIO_COMPLETADO | RESENA_PUBLICADA | LUGAR_VISITADO",
    )
    id_usuario: str = Field(default="USR-8831", min_length=2, description="ID del viajero")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Datos del evento")

    # ── REGLA DE NEGOCIO: tipo de evento permitido ──────────
    @field_validator("event_type")
    @classmethod
    def validar_tipo_evento(cls, v: str) -> str:
        limpio = v.strip().upper()
        permitidos = {"ITINERARIO_COMPLETADO", "RESENA_PUBLICADA", "LUGAR_VISITADO"}
        if limpio not in permitidos:
            raise ValueError(
                f"Evento no soportado '{limpio}'. Use uno de: {', '.join(sorted(permitidos))}"
            )
        return limpio


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class ProgresoMedallaResponse(BaseModel):
    actual: int
    meta: int
    porcentaje: float

    model_config = ConfigDict(from_attributes=True)


class MedallaResponse(BaseModel):
    id_medalla: str
    nombre: str
    categoria: str
    descripcion: str
    icon_url: str
    desbloqueada: bool
    fecha_desbloqueo: Optional[str] = None
    progreso: ProgresoMedallaResponse

    model_config = ConfigDict(from_attributes=True)


class CanjeRecompensaResponse(BaseModel):
    id_transaccion: str
    id_recompensa: str
    titulo_recompensa: str
    codigo_promocional: str
    puntos_descontados: int
    saldo_restante: int
    fecha_expiracion_codigo: str

    model_config = ConfigDict(from_attributes=True)


class TransaccionPuntosResponse(BaseModel):
    id_transaccion: str
    id_usuario: str
    tipo: str
    puntos: int
    xp: int
    concepto: str
    id_evento: Optional[str] = None
    codigo_promocional: Optional[str] = None
    fecha: str

    model_config = ConfigDict(from_attributes=True)


# ── Modelos internos del dominio (las "entidades reales") ────
class Nivel:
    def __init__(self, id_nivel: int, nombre: str, xp_minimo: int, xp_siguiente_nivel: int):
        self.id_nivel = id_nivel
        self.nombre = nombre
        self.xp_minimo = xp_minimo
        self.xp_siguiente_nivel = xp_siguiente_nivel

    # REGLA DE NEGOCIO: porcentaje de avance hacia el siguiente nivel
    def porcentaje_progreso(self, xp_actual: int) -> float:
        rango = self.xp_siguiente_nivel - self.xp_minimo
        if rango <= 0:
            return 100.0
        avance = max(0, xp_actual - self.xp_minimo)
        return round(min((avance / rango) * 100.0, 100.0), 1)


class Medalla:
    def __init__(
        self,
        id_medalla: str,
        nombre: str,
        categoria: str,
        descripcion: str,
        icon_url: str,
        evento_objetivo: str,
        meta: int,
        puntos_recompensa: int = 100,
        xp_recompensa: int = 150,
        actual: int = 0,
        desbloqueada: bool = False,
        fecha_desbloqueo: Optional[str] = None,
    ):
        self.id_medalla = id_medalla
        self.nombre = nombre
        self.categoria = categoria
        self.descripcion = descripcion
        self.icon_url = icon_url
        self.evento_objetivo = evento_objetivo
        self.meta = max(1, meta)
        self.puntos_recompensa = puntos_recompensa
        self.xp_recompensa = xp_recompensa
        self.actual = max(0, actual)
        self.desbloqueada = desbloqueada
        self.fecha_desbloqueo = fecha_desbloqueo

    # REGLA DE NEGOCIO: incrementar progreso y desbloquear si alcanza la meta
    def registrar_avance(self, incremento: int = 1) -> bool:
        if incremento <= 0:
            raise ValueError("El incremento de progreso debe ser mayor a 0")
        recien_desbloqueada = False
        self.actual += incremento
        if not self.desbloqueada and self.actual >= self.meta:
            self.desbloqueada = True
            self.fecha_desbloqueo = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            recien_desbloqueada = True
        return recien_desbloqueada

    def porcentaje(self) -> float:
        return round(min((self.actual / self.meta) * 100.0, 100.0), 1)

    def to_response(self) -> dict[str, Any]:
        return {
            "id_medalla": self.id_medalla,
            "nombre": self.nombre,
            "categoria": self.categoria,
            "descripcion": self.descripcion,
            "icon_url": self.icon_url,
            "desbloqueada": self.desbloqueada,
            "fecha_desbloqueo": self.fecha_desbloqueo,
            "progreso": {
                "actual": self.actual,
                "meta": self.meta,
                "porcentaje": self.porcentaje(),
            },
        }


class Recompensa:
    def __init__(
        self,
        id_recompensa: str,
        titulo: str,
        puntos_requeridos: int,
        stock_disponible: int,
        activa: bool = True,
        fecha_expiracion: str = "2026-12-31T23:59:59Z",
    ):
        self.id_recompensa = id_recompensa
        self.titulo = titulo
        self.puntos_requeridos = puntos_requeridos
        self.stock_disponible = stock_disponible
        self.activa = activa
        self.fecha_expiracion = fecha_expiracion

    # REGLA DE NEGOCIO: validar vigencia, estado y stock antes de canjear
    def validar_disponibilidad(self, ahora_iso: Optional[str] = None) -> None:
        referencia = ahora_iso or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not self.activa:
            raise RecompensaNoDisponibleError(
                f"La recompensa '{self.id_recompensa}' se encuentra inactiva.",
                codigo_error="RECOMPENSA_INACTIVA",
            )
        if self.stock_disponible <= 0:
            raise RecompensaNoDisponibleError(
                f"La recompensa '{self.id_recompensa}' no tiene stock disponible.",
                codigo_error="RECOMPENSA_AGOTADA",
            )
        if self.fecha_expiracion and self.fecha_expiracion < referencia:
            raise RecompensaNoDisponibleError(
                f"La recompensa '{self.id_recompensa}' ha expirado.",
                codigo_error="RECOMPENSA_EXPIRADA",
            )

    # REGLA DE NEGOCIO: descontar 1 unidad de stock de forma segura
    def consumir_stock(self) -> None:
        self.validar_disponibilidad()
        self.stock_disponible -= 1

    def to_response(self) -> dict[str, Any]:
        return {
            "id_recompensa": self.id_recompensa,
            "titulo": self.titulo,
            "puntos_requeridos": self.puntos_requeridos,
            "stock_disponible": self.stock_disponible,
            "activa": self.activa,
            "fecha_expiracion": self.fecha_expiracion,
        }


class TransaccionPuntos:
    def __init__(
        self,
        id_transaccion: str,
        id_usuario: str,
        tipo: str,
        puntos: int,
        xp: int = 0,
        concepto: str = "",
        id_evento: Optional[str] = None,
        codigo_promocional: Optional[str] = None,
        fecha: Optional[str] = None,
    ):
        self.id_transaccion = id_transaccion
        self.id_usuario = id_usuario
        self.tipo = tipo
        self.puntos = puntos
        self.xp = xp
        self.concepto = concepto
        self.id_evento = id_evento
        self.codigo_promocional = codigo_promocional
        self.fecha = fecha or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def to_response(self) -> dict[str, Any]:
        return {
            "id_transaccion": self.id_transaccion,
            "id_usuario": self.id_usuario,
            "tipo": self.tipo,
            "puntos": self.puntos,
            "xp": self.xp,
            "concepto": self.concepto,
            "id_evento": self.id_evento,
            "codigo_promocional": self.codigo_promocional,
            "fecha": self.fecha,
        }