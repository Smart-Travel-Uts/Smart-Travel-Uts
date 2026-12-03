# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.soporte import (
    CategoriaTicket,
    ConversacionChat,
    EstadoTicket,
    PrioridadTicket,
    Ticket,
)


class SoporteRepository:

    def __init__(self):
        # Almacén en memoria: listas de objetos Ticket y ConversacionChat
        self._tickets: list[Ticket] = []
        self._conversaciones: list[ConversacionChat] = []
        self._siguiente_numero_ticket: int = 9901
        self._siguiente_numero_sesion: int = 4401
        self._simular_caida_ia: bool = False

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        iniciales = [
            Ticket(
                id_ticket="TCK-9901-2026",
                id_usuario="USR-10293",
                asunto="Cambio de asiento en vuelo internacional",
                categoria=CategoriaTicket.VUELOS_Y_RESERVAS,
                prioridad=PrioridadTicket.MEDIA,
                departamento_responsable="Atención de Vuelos y Reservas",
                descripcion="Solicito asignación de asiento de pasillo para mi vuelo.",
                estado=EstadoTicket.RESUELTO,
                fecha_creacion="2026-10-20T14:30:00Z",
                fecha_actualizacion="2026-10-21T09:15:00Z",
                notificacion_correo=True,
            ),
        ]
        self._tickets = iniciales
        self._siguiente_numero_ticket = 9902

    # ── Estado del motor IA (simulación de caída 503) ─────────

    def configurar_caida_ia(self, activa: bool) -> None:
        self._simular_caida_ia = activa

    def motor_ia_no_disponible(self) -> bool:
        return self._simular_caida_ia

    # ── CRUD de Conversaciones / Chat ─────────────────────────

    def obtener_conversacion_por_id(self, id_sesion: str) -> Optional[ConversacionChat]:
        return next((c for c in self._conversaciones if c.id_sesion == id_sesion), None)

    def crear_conversacion(self, id_usuario: str, id_sesion: Optional[str] = None) -> ConversacionChat:
        sesion_id = id_sesion or f"SESS-{self._siguiente_numero_sesion}-2026"
        if not id_sesion:
            self._siguiente_numero_sesion += 1
        nueva = ConversacionChat(id_sesion=sesion_id, id_usuario=id_usuario)
        self._conversaciones.append(nueva)
        return nueva

    # ── CRUD de Tickets ───────────────────────────────────────

    def obtener_todos_tickets(self) -> list[Ticket]:
        return self._tickets.copy()

    def obtener_ticket_por_id(self, id_ticket: str) -> Optional[Ticket]:
        return next((t for t in self._tickets if t.id_ticket == id_ticket), None)

    def obtener_tickets_por_usuario(self, id_usuario: str) -> list[Ticket]:
        return [t for t in self._tickets if t.id_usuario == id_usuario]

    def crear_ticket(
        self,
        id_usuario: str,
        asunto: str,
        categoria: CategoriaTicket,
        prioridad: PrioridadTicket,
        departamento_responsable: str,
        descripcion: str,
        estado: EstadoTicket = EstadoTicket.ABIERTO,
        notificacion_correo: bool = True,
    ) -> Ticket:
        nuevo_id = f"TCK-{self._siguiente_numero_ticket}-2026"
        nuevo = Ticket(
            id_ticket=nuevo_id,
            id_usuario=id_usuario,
            asunto=asunto,
            categoria=categoria,
            prioridad=prioridad,
            departamento_responsable=departamento_responsable,
            descripcion=descripcion,
            estado=estado,
            notificacion_correo=notificacion_correo,
        )
        self._tickets.append(nuevo)
        self._siguiente_numero_ticket += 1
        return nuevo

    def actualizar_estado_ticket(self, id_ticket: str, estado: EstadoTicket) -> Optional[Ticket]:
        ticket = self.obtener_ticket_por_id(id_ticket)
        if not ticket:
            return None
        ticket.estado = estado
        return ticket

    def eliminar_ticket(self, id_ticket: str) -> bool:
        ticket = self.obtener_ticket_por_id(id_ticket)
        if not ticket:
            return False
        self._tickets.remove(ticket)
        return True


# Instancia única compartida (Singleton simple)
soporte_repository = SoporteRepository()