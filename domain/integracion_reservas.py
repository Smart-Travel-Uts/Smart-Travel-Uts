# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
import re
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


TIPOS_SERVICIO_VALIDOS = {"VUELO", "HOTEL", "TOUR"}
PROVEEDORES_VALIDOS = {"AMADEUS", "BOOKING_COM", "SKYSCANNER", "VIATOR"}
ESTADOS_RESERVA_VALIDOS = {"CONFIRMADO", "PENDIENTE", "CANCELADO"}
REGEX_CODIGO_IATA = re.compile(r"^[A-Z]{3}$")
REGEX_PNR_O_CODIGO = re.compile(r"^[A-Z0-9\-]{4,30}$")


# ── Excepciones de dominio ────────────────────────────────────
class FirmaWebhookInvalidaError(Exception):
    """Se lanza cuando la firma HMAC-SHA256 del webhook no coincide."""


class ReservaDuplicadaError(Exception):
    """Se lanza cuando una reserva ya fue procesada previamente."""

    def __init__(self, mensaje: str, reserva_existente: dict[str, Any]):
        super().__init__(mensaje)
        self.reserva_existente = reserva_existente


class ProveedorNoSoportadoError(Exception):
    """Se lanza cuando el proveedor recibido no está soportado."""


class CircuitoAbiertoError(Exception):
    """Se lanza cuando el Circuit Breaker del proveedor se encuentra abierto."""


# ── Schemas de ENTRADA (lo que recibe la API del cliente) ──────
class SincronizarReservaRequest(BaseModel):
    codigo_confirmacion: str            = Field(..., min_length=4, max_length=30, description="PNR o código de confirmación")
    id_itinerario:       str            = Field(..., min_length=3, max_length=40, description="ID del itinerario destino")
    proveedor:           Optional[str]  = Field(default=None, description="AMADEUS | BOOKING_COM | SKYSCANNER | VIATOR")
    tipo_servicio:       Optional[str]  = Field(default=None, description="VUELO | HOTEL | TOUR")
    id_transaccion:      Optional[str]  = Field(default=None, description="ID de transacción externo para idempotencia")
    texto_confirmacion:  Optional[str]  = Field(default=None, description="Correo o texto de confirmación para parsear")

    # ── REGLA DE NEGOCIO: normalizar y validar PNR / código ──
    @field_validator("codigo_confirmacion")
    @classmethod
    def validar_codigo_confirmacion(cls, v: str) -> str:
        codigo = v.strip().upper()
        if not REGEX_PNR_O_CODIGO.match(codigo):
            raise ValueError(
                "El código de confirmación / PNR debe tener entre 4 y 30 caracteres alfanuméricos o guiones."
            )
        return codigo

    # ── REGLA DE NEGOCIO: validar proveedor si se envía ─────
    @field_validator("proveedor")
    @classmethod
    def validar_proveedor(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        prov = v.strip().upper().replace(".", "_")
        if prov not in PROVEEDORES_VALIDOS:
            raise ValueError(
                f"Proveedor '{v}' no soportado. Use: {', '.join(sorted(PROVEEDORES_VALIDOS))}."
            )
        return prov

    # ── REGLA DE NEGOCIO: validar tipo de servicio ──────────
    @field_validator("tipo_servicio")
    @classmethod
    def validar_tipo_servicio(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        tipo = v.strip().upper()
        if tipo not in TIPOS_SERVICIO_VALIDOS:
            raise ValueError(
                f"Tipo de servicio '{v}' inválido. Use: VUELO, HOTEL o TOUR."
            )
        return tipo


class WebhookReservaPayload(BaseModel):
    event_type:     str            = Field(..., min_length=2)
    provider_id:    str            = Field(..., min_length=2)
    transaction_id: str            = Field(..., min_length=3)
    data:           dict[str, Any] = Field(...)

    # ── REGLA DE NEGOCIO: normalizar proveedor y event_type ─
    @field_validator("provider_id")
    @classmethod
    def validar_provider_id(cls, v: str) -> str:
        prov = v.strip().upper().replace(".", "_")
        if prov not in PROVEEDORES_VALIDOS:
            raise ValueError(f"Proveedor de webhook '{v}' no reconocido.")
        return prov

    @field_validator("transaction_id")
    @classmethod
    def validar_transaction_id(cls, v: str) -> str:
        tx = v.strip()
        if not tx:
            raise ValueError("El transaction_id es obligatorio para la desduplicación.")
        return tx


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ──────
class PrecioOfertaResponse(BaseModel):
    monto:  float
    moneda: str

    class Config:
        from_attributes = True


class TramoVueloResponse(BaseModel):
    aeropuerto: str
    fecha_hora: str

    class Config:
        from_attributes = True


class OfertaNormalizadaResponse(BaseModel):
    id_oferta:      str
    proveedor:      str
    tipo_servicio:  str
    titulo:         str
    aerolinea:      Optional[str]          = None
    numero_vuelo:   Optional[str]          = None
    salida:         Optional[TramoVueloResponse] = None
    llegada:        Optional[TramoVueloResponse] = None
    ubicacion:      Optional[str]          = None
    precio:         PrecioOfertaResponse
    enlace_reserva: str

    class Config:
        from_attributes = True


class ActividadVinculadaResponse(BaseModel):
    id_actividad_creada: str
    id_itinerario:       str
    tipo_actividad:      str
    proveedor:           str
    codigo_confirmacion: str
    id_transaccion:      str
    estado_reserva:      str
    fecha_vinculacion:   str

    class Config:
        from_attributes = True


# ── Modelos internos del dominio (las "entidades reales") ────
class OfertaNormalizada:
    def __init__(
        self,
        id_oferta: str,
        proveedor: str,
        tipo_servicio: str,
        titulo: str,
        monto: float,
        moneda: str,
        enlace_reserva: str,
        aerolinea: Optional[str] = None,
        numero_vuelo: Optional[str] = None,
        salida: Optional[dict[str, str]] = None,
        llegada: Optional[dict[str, str]] = None,
        ubicacion: Optional[str] = None,
    ):
        self.id_oferta = id_oferta
        self.proveedor = proveedor.upper()
        self.tipo_servicio = tipo_servicio.upper()
        self.titulo = titulo
        self.monto = round(float(monto), 2)
        self.moneda = moneda.upper()
        self.enlace_reserva = enlace_reserva
        self.aerolinea = aerolinea
        self.numero_vuelo = numero_vuelo
        self.salida = salida
        self.llegada = llegada
        self.ubicacion = ubicacion

    # REGLA DE NEGOCIO: ¿la oferta está disponible con tarifa válida?
    def es_reservable(self) -> bool:
        return self.monto > 0 and bool(self.enlace_reserva)

    def to_response(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id_oferta": self.id_oferta,
            "proveedor": self.proveedor,
            "tipo_servicio": self.tipo_servicio,
            "titulo": self.titulo,
            "precio": {
                "monto": self.monto,
                "moneda": self.moneda,
            },
            "enlace_reserva": self.enlace_reserva,
        }
        if self.aerolinea is not None:
            payload["aerolinea"] = self.aerolinea
        if self.numero_vuelo is not None:
            payload["numero_vuelo"] = self.numero_vuelo
        if self.salida is not None:
            payload["salida"] = self.salida
        if self.llegada is not None:
            payload["llegada"] = self.llegada
        if self.ubicacion is not None:
            payload["ubicacion"] = self.ubicacion
        return payload


class ReservaSincronizada:
    def __init__(
        self,
        id_actividad_creada: str,
        id_itinerario: str,
        tipo_actividad: str,
        proveedor: str,
        codigo_confirmacion: str,
        id_transaccion: str,
        estado_reserva: str = "CONFIRMADO",
        fecha_vinculacion: Optional[str] = None,
        detalles: Optional[dict[str, Any]] = None,
    ):
        self.id_actividad_creada = id_actividad_creada
        self.id_itinerario = id_itinerario
        self.tipo_actividad = tipo_actividad.upper()
        self.proveedor = proveedor.upper()
        self.codigo_confirmacion = codigo_confirmacion.upper()
        self.id_transaccion = id_transaccion
        self.estado_reserva = estado_reserva.upper()
        self.fecha_vinculacion = fecha_vinculacion or timestamp_actual_iso()
        self.detalles = detalles or {}

    # REGLA DE NEGOCIO: marcar reserva como confirmada
    def confirmar(self) -> None:
        self.estado_reserva = "CONFIRMADO"
        self.fecha_vinculacion = timestamp_actual_iso()

    def to_response(self) -> dict[str, Any]:
        return {
            "id_actividad_creada": self.id_actividad_creada,
            "id_itinerario": self.id_itinerario,
            "tipo_actividad": self.tipo_actividad,
            "proveedor": self.proveedor,
            "codigo_confirmacion": self.codigo_confirmacion,
            "id_transaccion": self.id_transaccion,
            "estado_reserva": self.estado_reserva,
            "fecha_vinculacion": self.fecha_vinculacion,
        }


def timestamp_actual_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")