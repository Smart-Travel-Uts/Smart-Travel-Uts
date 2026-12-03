# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

from domain.soporte import (
    CategoriaTicket,
    ChatResponse,
    EstadoTicket,
    HistorialTicketsResponse,
    MensajeChatCreate,
    Ticket,
    TicketCreadoResponse,
    TicketCreate,
    TicketResponse,
)
from repository.soporte_repository import SoporteRepository


class MotorIANoDisponibleError(Exception):
    """Se lanza cuando el motor de IA del chatbot no está disponible."""


class AccesoDenegadoError(PermissionError):
    """Se lanza cuando un usuario intenta acceder a recursos de otro usuario."""


class SoporteService:

    def __init__(self, repo: SoporteRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def enviar_mensaje_chat(self, datos: MensajeChatCreate) -> ChatResponse:
        # Regla: si el motor de IA está caído, lanzar error para respuesta 503 + fallback
        if self.repo.motor_ia_no_disponible():
            raise MotorIANoDisponibleError(
                "El servicio de asistencia virtual no está disponible temporalmente. "
                "Puede crear un ticket de soporte humano en POST /api/v1/soporte/tickets."
            )

        conversacion = None
        if datos.id_sesion:
            conversacion = self.repo.obtener_conversacion_por_id(datos.id_sesion)

        if not conversacion:
            conversacion = self.repo.crear_conversacion(
                id_usuario=datos.id_usuario,
                id_sesion=datos.id_sesion,
            )

        respuesta, requiere_humano = conversacion.responder_consulta(datos.mensaje)

        return ChatResponse(
            message="Respuesta generada por el asistente virtual",
            data=conversacion.to_response(respuesta, requiere_humano),
            success=True,
        )

    def crear_ticket(self, datos: TicketCreate) -> TicketCreadoResponse:
        categoria = datos.categoria or CategoriaTicket.GENERAL
        prioridad = datos.prioridad or Ticket.clasificar_prioridad(
            datos.asunto, datos.descripcion
        )
        departamento = Ticket.asignar_departamento(categoria)

        ticket = self.repo.crear_ticket(
            id_usuario=datos.id_usuario,
            asunto=datos.asunto,
            categoria=categoria,
            prioridad=prioridad,
            departamento_responsable=departamento,
            descripcion=datos.descripcion,
            estado=EstadoTicket.ABIERTO,
            notificacion_correo=True,
        )

        return TicketCreadoResponse(
            message="Ticket de soporte creado exitosamente",
            data=ticket.to_creado_response(),
            success=True,
        )

    def listar_tickets_usuario(
        self, id_usuario_solicitado: str, id_usuario_autenticado: str
    ) -> HistorialTicketsResponse:
        # Regla de seguridad: validar titularidad del historial de tickets
        if id_usuario_solicitado != id_usuario_autenticado:
            raise AccesoDenegadoError(
                f"El usuario '{id_usuario_autenticado}' no tiene permiso para consultar "
                f"los tickets de '{id_usuario_solicitado}'."
            )

        tickets = self.repo.obtener_tickets_por_usuario(id_usuario_solicitado)
        tickets_response = [TicketResponse(**t.to_response()).model_dump() for t in tickets]

        return HistorialTicketsResponse(
            message="Historial de tickets consultado exitosamente",
            data={
                "id_usuario": id_usuario_solicitado,
                "total_tickets": len(tickets_response),
                "tickets": tickets_response,
            },
            success=True,
        )

    def resolver_ticket(self, id_ticket: str) -> TicketResponse:
        ticket = self.repo.obtener_ticket_por_id(id_ticket)
        if not ticket:
            raise ValueError(f"Ticket con id '{id_ticket}' no encontrado")

        ticket.marcar_resuelto()
        return TicketResponse(**ticket.to_response())