# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define las entidades y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from enum import Enum
import html
import re
from typing import Any, List, Optional
from pydantic import BaseModel, Field, field_validator


class PrioridadTicket(str, Enum):
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
    CRITICA = "CRITICA"


class EstadoTicket(str, Enum):
    ABIERTO = "ABIERTO"
    EN_PROCESO = "EN_PROCESO"
    RESUELTO = "RESUELTO"


class CategoriaTicket(str, Enum):
    PAGOS_Y_REEMBOLSOS = "PAGOS_Y_REEMBOLSOS"
    VUELOS_Y_RESERVAS = "VUELOS_Y_RESERVAS"
    HOSPEDAJE = "HOSPEDAJE"
    EMERGENCIAS_VIAJE = "EMERGENCIAS_VIAJE"
    GENERAL = "GENERAL"


def _sanitizar_texto(valor: str) -> str:
    # REGLA DE NEGOCIO: sanitizar entradas para evitar inyección de etiquetas HTML/scripts
    sin_etiquetas = re.sub(r"<[^>]*?>", "", valor)
    return html.escape(sin_etiquetas, quote=True).strip()


# ── Schemas de ENTRADA (lo que recibe la API del cliente) ────
class MensajeChatCreate(BaseModel):
    id_usuario: str            = Field(..., min_length=1, description="ID del usuario autenticado")
    mensaje:    str            = Field(..., min_length=1, max_length=1000, description="Consulta al chatbot")
    id_sesion:  Optional[str]  = Field(default=None, description="Sesión activa para mantener contexto")

    @field_validator("id_usuario", "mensaje")
    @classmethod
    def validar_y_limpiar_texto(cls, v: str) -> str:
        limpio = _sanitizar_texto(v)
        if not limpio:
            raise ValueError("El campo es obligatorio y no puede estar vacío.")
        return limpio


class TicketCreate(BaseModel):
    id_usuario:  str                     = Field(..., min_length=1, description="ID del usuario")
    asunto:      str                     = Field(..., min_length=1, max_length=150, description="Asunto del ticket")
    categoria:   Optional[CategoriaTicket] = Field(default=CategoriaTicket.GENERAL, description="Categoría de soporte")
    prioridad:   Optional[PrioridadTicket] = Field(default=None, description="Prioridad opcional; si no viene, se clasifica")
    descripcion: str                     = Field(..., min_length=1, max_length=2000, description="Detalle de la incidencia")

    # ── REGLA DE NEGOCIO: campos obligatorios no vacíos y sanitizados ──
    @field_validator("id_usuario", "asunto", "descripcion")
    @classmethod
    def validar_campos_obligatorios(cls, v: str) -> str:
        limpio = _sanitizar_texto(v)
        if not limpio:
            raise ValueError("El campo es obligatorio y no puede estar vacío.")
        return limpio


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class ChatResponse(BaseModel):
    message: str
    data:    dict[str, Any]
    success: bool = True

    class Config:
        from_attributes = True


class TicketCreadoResponse(BaseModel):
    message: str
    data:    dict[str, Any]
    success: bool = True

    class Config:
        from_attributes = True


class TicketResponse(BaseModel):
    id_ticket:                str
    id_usuario:               str
    asunto:                   str
    categoria:                CategoriaTicket
    prioridad:                PrioridadTicket
    departamento_responsable: str
    descripcion:              str
    estado:                   EstadoTicket
    fecha_creacion:           str
    fecha_actualizacion:        str
    notificacion_correo:      bool

    class Config:
        from_attributes = True


class HistorialTicketsResponse(BaseModel):
    message: str
    data:    dict[str, Any]
    success: bool = True

    class Config:
        from_attributes = True


class ErrorSoporteResponse(BaseModel):
    message: str
    data:    dict[str, Any]
    success: bool = False

    class Config:
        from_attributes = True


# ── Modelos internos del dominio (las "entidades reales") ────
class ConversacionChat:
    def __init__(self, id_sesion: str, id_usuario: str, mensajes: Optional[List[dict]] = None):
        self.id_sesion  = id_sesion
        self.id_usuario = id_usuario
        self.mensajes   = mensajes if mensajes is not None else []

    # REGLA DE NEGOCIO: registrar turno manteniendo contexto de sesión
    def agregar_turno(self, rol: str, contenido: str) -> None:
        self.mensajes.append({
            "rol":       rol,
            "contenido": contenido,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    # REGLA DE NEGOCIO: responder preguntas frecuentes y detectar escalamiento humano
    def responder_consulta(self, mensaje_usuario: str) -> tuple[str, bool]:
        self.agregar_turno("usuario", mensaje_usuario)
        texto = mensaje_usuario.lower()

        if any(k in texto for k in ["cancelacion", "cancelación", "reembolso", "politica", "política"]):
            respuesta = (
                "Las cancelaciones realizadas con más de 48 horas de anticipación tienen un reembolso del 100%. "
                "¿Desea que le ayude a gestionar una reserva específica?"
            )
            requiere_humano = False
        elif any(k in texto for k in ["equipaje", "maleta", "peso"]):
            respuesta = (
                "Cada pasajero puede llevar 1 artículo personal y 1 equipaje de mano de hasta 10 kg sin costo adicional."
            )
            requiere_humano = False
        elif any(k in texto for k in ["check-in", "checkin", "abordaje"]):
            respuesta = (
                "El check-in en línea se habilita 24 horas antes de la salida de su vuelo desde la sección Mis Viajes."
            )
            requiere_humano = False
        elif len(self.mensajes) > 1 and any(k in texto for k in ["si", "sí", "ayuda", "por favor", "reserva"]):
            respuesta = (
                "Continuamos con su sesión activa. Indíqueme su código de reserva o abra un ticket si requiere gestión directa."
            )
            requiere_humano = False
        else:
            respuesta = (
                "No encontré una respuesta automática para su consulta. "
                "Puede crear un ticket de soporte humano en POST /api/v1/soporte/tickets para atención personalizada."
            )
            requiere_humano = True

        self.agregar_turno("asistente", respuesta)
        return respuesta, requiere_humano

    def to_response(self, respuesta: str, requiere_humano: bool) -> dict:
        return {
            "id_sesion":       self.id_sesion,
            "respuesta":       respuesta,
            "requiere_humano": requiere_humano,
        }


class Ticket:
    def __init__(
        self,
        id_ticket: str,
        id_usuario: str,
        asunto: str,
        categoria: CategoriaTicket,
        prioridad: PrioridadTicket,
        departamento_responsable: str,
        descripcion: str,
        estado: EstadoTicket = EstadoTicket.ABIERTO,
        fecha_creacion: Optional[str] = None,
        fecha_actualizacion: Optional[str] = None,
        notificacion_correo: bool = True,
    ):
        ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.id_ticket                = id_ticket
        self.id_usuario               = id_usuario
        self.asunto                   = asunto
        self.categoria                = categoria
        self.prioridad                = prioridad
        self.departamento_responsable = departamento_responsable
        self.descripcion              = descripcion
        self.estado                   = estado
        self.fecha_creacion           = fecha_creacion or ahora
        self.fecha_actualizacion        = fecha_actualizacion or ahora
        self.notificacion_correo      = notificacion_correo

    # REGLA DE NEGOCIO: clasificar prioridad automáticamente por palabras clave
    @staticmethod
    def clasificar_prioridad(asunto: str, descripcion: str) -> PrioridadTicket:
        texto = f"{asunto} {descripcion}".lower()
        if any(k in texto for k in ["emergencia", "accidente", "hospital", "varado", "urgente"]):
            return PrioridadTicket.CRITICA
        if any(k in texto for k in ["vuelo perdido", "vuelos perdidos", "reembolso", "cobro duplicado", "cancelado"]):
            return PrioridadTicket.ALTA
        if any(k in texto for k in ["cambio", "equipaje", "demora", "reserva"]):
            return PrioridadTicket.MEDIA
        return PrioridadTicket.BAJA

    # REGLA DE NEGOCIO: asignar departamento según categoría
    @staticmethod
    def asignar_departamento(categoria: CategoriaTicket) -> str:
        departamentos = {
            CategoriaTicket.PAGOS_Y_REEMBOLSOS: "Facturación y Reembolsos",
            CategoriaTicket.VUELOS_Y_RESERVAS:  "Atención de Vuelos y Reservas",
            CategoriaTicket.HOSPEDAJE:          "Soporte de Alojamiento",
            CategoriaTicket.EMERGENCIAS_VIAJE:  "Asistencia de Emergencias 24/7",
            CategoriaTicket.GENERAL:            "Atención al Cliente General",
        }
        return departamentos.get(categoria, "Atención al Cliente General")

    # REGLA DE NEGOCIO: ¿pertenece el ticket al usuario solicitante?
    def pertenece_a_usuario(self, id_usuario: str) -> bool:
        return self.id_usuario == id_usuario

    # REGLA DE NEGOCIO: marcar ticket como resuelto al responder agente humano
    def marcar_resuelto(self) -> None:
        self.estado = EstadoTicket.RESUELTO
        self.fecha_actualizacion = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def to_creado_response(self) -> dict:
        return {
            "id_ticket":      self.id_ticket,
            "estado":         self.estado.value,
            "prioridad":      self.prioridad.value,
            "fecha_creacion": self.fecha_creacion,
        }

    def to_response(self) -> dict:
        return {
            "id_ticket":                self.id_ticket,
            "id_usuario":               self.id_usuario,
            "asunto":                   self.asunto,
            "categoria":                self.categoria.value,
            "prioridad":                self.prioridad.value,
            "departamento_responsable": self.departamento_responsable,
            "descripcion":              self.descripcion,
            "estado":                   self.estado.value,
            "fecha_creacion":           self.fecha_creacion,
            "fecha_actualizacion":        self.fecha_actualizacion,
            "notificacion_correo":      self.notificacion_correo,
        }