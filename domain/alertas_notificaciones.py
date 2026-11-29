# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ── Excepciones de dominio ────────────────────────────────────
class TokenInvalidoError(ValueError):
    """El token FCM/APNs es inválido, vacío o está expirado."""


class NotificacionNoEncontradaError(LookupError):
    """La notificación solicitada no existe para el usuario."""


class ProveedorEntregaError(RuntimeError):
    """Error temporal en proveedor externo (FCM / SMTP / SendGrid)."""


# ── Schemas de ENTRADA (lo que recibe la API del cliente) ──────
class CategoriasPreferencia(BaseModel):
    alertas_clima:          bool = Field(default=True)
    cambios_vuelo:          bool = Field(default=True)
    colaboracion_itinerario: bool = Field(default=True)
    promociones:            bool = Field(default=False)


class PreferenciasUpdate(BaseModel):
    permitir_push:  bool = Field(..., description="Habilita canal PUSH")
    permitir_email: bool = Field(..., description="Habilita canal EMAIL")
    categorias:     CategoriasPreferencia = Field(default_factory=CategoriasPreferencia)


class DispositivoCreate(BaseModel):
    fcm_token: str = Field(..., description="Token FCM o APNs del dispositivo")

    # ── REGLA DE NEGOCIO: token no vacío, sin espacios y válido ─
    @field_validator("fcm_token")
    @classmethod
    def validar_token(cls, v: str) -> str:
        limpio = (v or "").strip()
        if not limpio or len(limpio) < 8:
            raise ValueError("El token FCM de dispositivo suministrado ha expirado o es sintácticamente inválido.")
        lower = limpio.lower()
        if "invalido" in lower or "inválido" in lower or "expirado" in lower:
            raise ValueError("El token FCM de dispositivo suministrado ha expirado o es sintácticamente inválido.")
        return limpio


class EventoNotificacionCreate(BaseModel):
    id_usuario:          str           = Field(default="USR-8831", min_length=1)
    tipo_evento:         str           = Field(..., min_length=2)
    prioridad:           str           = Field(default="ALTA")
    titulo:              str           = Field(..., min_length=2)
    mensaje:             str           = Field(..., min_length=2)
    enlace_accion:       str           = Field(default="/notificaciones")
    simular_fallo_email: bool          = Field(default=False)

    # ── REGLA DE NEGOCIO: prioridad y enlace sanitizado ───────
    @field_validator("prioridad")
    @classmethod
    def validar_prioridad(cls, v: str) -> str:
        p = (v or "").strip().upper()
        if p not in {"ALTA", "MEDIA", "BAJA"}:
            raise ValueError("La prioridad debe ser ALTA, MEDIA o BAJA.")
        return p

    @field_validator("enlace_accion")
    @classmethod
    def sanear_enlace(cls, v: str) -> str:
        enlace = (v or "").strip()
        if enlace.lower().startswith(("javascript:", "data:")):
            raise ValueError("Enlace de acción no permitido.")
        return enlace or "/notificaciones"


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ──────
class NotificacionResponse(BaseModel):
    id_notificacion:  str
    tipo_evento:      str
    prioridad:        str
    titulo:           str
    mensaje:          str
    enlace_accion:    str
    leido:            bool
    canales_enviados: List[str]
    fecha_creacion:   str

    model_config = ConfigDict(from_attributes=True)


class PaginationResponse(BaseModel):
    page:          int
    limit:         int
    total_pages:   int
    total_records: int


class HistorialNotificacionesResponse(BaseModel):
    no_leidas_count: int
    pagination:      PaginationResponse
    notificaciones:  List[NotificacionResponse]


class PreferenciasResponse(BaseModel):
    id_usuario:          str
    permitir_push:       bool
    permitir_email:      bool
    categorias:          CategoriasPreferencia
    fecha_actualizacion: str


# ── Modelos internos del dominio (las "entidades reales") ───────
class PreferenciasUsuario:
    def __init__(
        self,
        id_usuario: str,
        permitir_push: bool = True,
        permitir_email: bool = True,
        categorias: Optional[CategoriasPreferencia] = None,
        fecha_actualizacion: Optional[str] = None,
    ):
        self.id_usuario          = id_usuario
        self.permitir_push       = permitir_push
        self.permitir_email      = permitir_email
        self.categorias          = categorias or CategoriasPreferencia()
        self.fecha_actualizacion = fecha_actualizacion or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # REGLA DE NEGOCIO: ¿está habilitada la categoría del evento?
    def categoria_habilitada(self, tipo_evento: str) -> bool:
        tipo = (tipo_evento or "").upper()
        if "CLIMA" in tipo or "WEATHER" in tipo:
            return self.categorias.alertas_clima
        if "VUELO" in tipo or "FLIGHT" in tipo:
            return self.categorias.cambios_vuelo
        if "INVITACION" in tipo or "ITINERARIO" in tipo:
            return self.categorias.colaboracion_itinerario
        if "PROMO" in tipo:
            return self.categorias.promociones
        return True

    # REGLA DE NEGOCIO: canales a despachar según prioridad y preferencias
    def canales_para_evento(self, tipo_evento: str, prioridad: str) -> List[str]:
        if not self.categoria_habilitada(tipo_evento):
            return []
        prio = (prioridad or "MEDIA").upper()
        canales: List[str] = []
        if prio == "ALTA":
            if self.permitir_push:
                canales.append("PUSH")
            if self.permitir_email:
                canales.append("EMAIL")
        else:
            if self.permitir_push:
                canales.append("PUSH")
            elif self.permitir_email:
                canales.append("EMAIL")
        return canales

    def actualizar(self, data: PreferenciasUpdate) -> None:
        self.permitir_push       = data.permitir_push
        self.permitir_email      = data.permitir_email
        self.categorias          = data.categorias
        self.fecha_actualizacion = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def to_response(self) -> dict:
        return {
            "id_usuario":          self.id_usuario,
            "permitir_push":       self.permitir_push,
            "permitir_email":      self.permitir_email,
            "categorias":          self.categorias.model_dump(),
            "fecha_actualizacion": self.fecha_actualizacion,
        }


class Notificacion:
    def __init__(
        self,
        id_notificacion: str,
        tipo_evento: str,
        prioridad: str,
        titulo: str,
        mensaje: str,
        enlace_accion: str,
        canales_enviados: List[str],
        leido: bool = False,
        fecha_creacion: Optional[str] = None,
    ):
        self.id_notificacion  = id_notificacion
        self.tipo_evento      = tipo_evento.upper()
        self.prioridad        = prioridad.upper()
        self.titulo           = titulo
        self.mensaje          = mensaje
        self.enlace_accion    = enlace_accion
        self.leido            = leido
        self.canales_enviados = list(canales_enviados)
        self.fecha_creacion   = fecha_creacion or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # REGLA DE NEGOCIO: marcar como leída
    def marcar_leida(self) -> None:
        self.leido = True

    def to_response(self) -> dict:
        return {
            "id_notificacion":  self.id_notificacion,
            "tipo_evento":      self.tipo_evento,
            "prioridad":        self.prioridad,
            "titulo":           self.titulo,
            "mensaje":          self.mensaje,
            "enlace_accion":    self.enlace_accion,
            "leido":            self.leido,
            "canales_enviados": self.canales_enviados,
            "fecha_creacion":   self.fecha_creacion,
        }