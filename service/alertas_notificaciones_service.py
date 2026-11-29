# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import math
import time
from datetime import datetime, timezone
from domain.alertas_notificaciones import (
    DispositivoCreate,
    EventoNotificacionCreate,
    HistorialNotificacionesResponse,
    NotificacionNoEncontradaError,
    NotificacionResponse,
    PaginationResponse,
    PreferenciasResponse,
    PreferenciasUpdate,
    PreferenciasUsuario,
    ProveedorEntregaError,
)
from repository.alertas_notificaciones_repo import AlertasNotificacionesRepository


class AlertasNotificacionesService:

    def __init__(self, repo: AlertasNotificacionesRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def listar_historial(
        self,
        id_usuario: str,
        page: int = 1,
        limit: int = 10,
    ) -> HistorialNotificacionesResponse:
        notificaciones = self.repo.obtener_por_usuario(id_usuario)
        no_leidas_count = sum(1 for n in notificaciones if not n.leido)

        total_records = len(notificaciones)
        total_pages = max(1, math.ceil(total_records / limit)) if total_records > 0 else 1
        inicio = (page - 1) * limit
        fin = inicio + limit

        items_response = [
            NotificacionResponse(**n.to_response())
            for n in notificaciones[inicio:fin]
        ]

        return HistorialNotificacionesResponse(
            no_leidas_count=no_leidas_count,
            pagination=PaginationResponse(
                page=page,
                limit=limit,
                total_pages=total_pages,
                total_records=total_records,
            ),
            notificaciones=items_response,
        )

    def marcar_como_leida(self, id_usuario: str, id_notificacion: str) -> dict:
        notificacion = self.repo.obtener_por_id(id_usuario, id_notificacion)
        if not notificacion:
            # El servicio lanza la excepción; la API la captura
            raise NotificacionNoEncontradaError(
                f"Notificación '{id_notificacion}' no encontrada para el usuario '{id_usuario}'"
            )

        notificacion.marcar_leida()
        self.repo.actualizar_notificacion(notificacion)

        todas = self.repo.obtener_por_usuario(id_usuario)
        no_leidas_count = sum(1 for n in todas if not n.leido)

        return {
            "id_notificacion": notificacion.id_notificacion,
            "leido": notificacion.leido,
            "no_leidas_count": no_leidas_count,
        }

    def registrar_dispositivo(self, id_usuario: str, datos: DispositivoCreate) -> dict:
        # DispositivoCreate ya validó formato/contenido del token en el dominio (Pydantic)
        tokens = self.repo.agregar_dispositivo(id_usuario, datos.fcm_token)
        return {
            "id_usuario": id_usuario,
            "fcm_token": datos.fcm_token,
            "dispositivos_registrados": len(tokens),
            "estado": "VINCULADO",
        }

    def obtener_preferencias(self, id_usuario: str) -> PreferenciasResponse:
        prefs = self.repo.obtener_preferencias(id_usuario)
        if not prefs:
            prefs = PreferenciasUsuario(id_usuario=id_usuario)
            self.repo.guardar_preferencias(prefs)
        return PreferenciasResponse(**prefs.to_response())

    def actualizar_preferencias(
        self,
        id_usuario: str,
        datos: PreferenciasUpdate,
    ) -> PreferenciasResponse:
        prefs = self.repo.obtener_preferencias(id_usuario)
        if not prefs:
            prefs = PreferenciasUsuario(id_usuario=id_usuario)

        prefs.actualizar(datos)
        self.repo.guardar_preferencias(prefs)
        return PreferenciasResponse(**prefs.to_response())

    def _enviar_por_canal_con_reintentos(
        self,
        canal: str,
        evento: EventoNotificacionCreate,
        max_intentos: int = 3,
    ) -> bool:
        for intento in range(1, max_intentos + 1):
            try:
                if canal == "EMAIL" and evento.simular_fallo_email:
                    raise ProveedorEntregaError("Fallo temporal en proveedor SMTP / SendGrid")
                return True
            except ProveedorEntregaError:
                if intento == max_intentos:
                    self.repo.registrar_fallo_entrega({
                        "canal": canal,
                        "id_usuario": evento.id_usuario,
                        "tipo_evento": evento.tipo_evento,
                        "intentos": intento,
                        "fecha_registro": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    })
                    return False
                # Backoff exponencial: 0.05s, 0.10s, ...
                time.sleep(0.05 * (2 ** (intento - 1)))
        return False

    def despachar_evento(self, evento: EventoNotificacionCreate) -> NotificacionResponse:
        prefs = self.repo.obtener_preferencias(evento.id_usuario)
        if not prefs:
            prefs = PreferenciasUsuario(id_usuario=evento.id_usuario)
            self.repo.guardar_preferencias(prefs)

        canales_candidatos = prefs.canales_para_evento(
            tipo_evento=evento.tipo_evento,
            prioridad=evento.prioridad,
        )

        canales_enviados: list[str] = []
        for canal in canales_candidatos:
            if self._enviar_por_canal_con_reintentos(canal, evento):
                canales_enviados.append(canal)

        fecha_creacion = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        creada = self.repo.crear_notificacion(
            id_usuario=evento.id_usuario,
            tipo_evento=evento.tipo_evento,
            prioridad=evento.prioridad,
            titulo=evento.titulo,
            mensaje=evento.mensaje,
            enlace_accion=evento.enlace_accion,
            canales_enviados=canales_enviados,
            fecha_creacion=fecha_creacion,
        )
        return NotificacionResponse(**creada.to_response())