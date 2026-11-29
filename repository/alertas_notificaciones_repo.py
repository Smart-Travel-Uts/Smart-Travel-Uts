# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.alertas_notificaciones import (
    CategoriasPreferencia,
    Notificacion,
    PreferenciasUsuario,
)


class AlertasNotificacionesRepository:

    def __init__(self):
        # Almacén en memoria por usuario: id_usuario -> lista de Notificacion
        self._notificaciones: dict[str, list[Notificacion]] = {}
        # Preferencias en memoria por usuario: id_usuario -> PreferenciasUsuario
        self._preferencias: dict[str, PreferenciasUsuario] = {}
        # Dispositivos vinculados por usuario: id_usuario -> lista de tokens FCM/APNs
        self._dispositivos: dict[str, list[str]] = {}
        # Cola de reintentos fallidos (Dead Letter Queue en memoria)
        self._dead_letter_queue: list[dict] = []
        self._siguiente_correlativo: int = 8802

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._notificaciones["USR-8831"] = [
            Notificacion(
                id_notificacion="NOTIF-2026-8801",
                tipo_evento="ALERTA_CLIMA",
                prioridad="ALTA",
                titulo="Alerta Meteorológica en Bucaramanga",
                mensaje="Se prevén fuertes lluvias en las próximas 3 horas. Te sugerimos reprogramar tus actividades al aire libre.",
                enlace_accion="/itinerario/ITIN-2026-8841/alertas",
                leido=False,
                canales_enviados=["PUSH", "EMAIL"],
                fecha_creacion="2026-10-25T21:30:00Z",
            ),
            Notificacion(
                id_notificacion="NOTIF-2026-8795",
                tipo_evento="INVITACION_ITINERARIO",
                prioridad="MEDIA",
                titulo="Nueva invitación de viaje",
                mensaje="Carolina Mendoza te ha invitado a colaborar en el itinerario 'Ruta por el Caribe'.",
                enlace_accion="/itinerarios/compartidos/COL-001",
                leido=True,
                canales_enviados=["PUSH"],
                fecha_creacion="2026-10-25T18:15:00Z",
            ),
        ]
        self._preferencias["USR-8831"] = PreferenciasUsuario(
            id_usuario="USR-8831",
            permitir_push=True,
            permitir_email=True,
            categorias=CategoriasPreferencia(
                alertas_clima=True,
                cambios_vuelo=True,
                colaboracion_itinerario=True,
                promociones=False,
            ),
            fecha_actualizacion="2026-10-25T21:37:00Z",
        )
        self._dispositivos["USR-8831"] = []
        self._dead_letter_queue = []
        self._siguiente_correlativo = 8802

    # ── Notificaciones (CRUD / consulta) ──────────────────────

    def obtener_por_usuario(self, id_usuario: str) -> list[Notificacion]:
        return self._notificaciones.setdefault(id_usuario, []).copy()

    def obtener_por_id(self, id_usuario: str, id_notificacion: str) -> Optional[Notificacion]:
        lista = self._notificaciones.get(id_usuario, [])
        return next((n for n in lista if n.id_notificacion == id_notificacion), None)

    def crear_notificacion(
        self,
        id_usuario: str,
        tipo_evento: str,
        prioridad: str,
        titulo: str,
        mensaje: str,
        enlace_accion: str,
        canales_enviados: list[str],
        fecha_creacion: str,
    ) -> Notificacion:
        id_notificacion = f"NOTIF-2026-{self._siguiente_correlativo}"
        self._siguiente_correlativo += 1

        nueva = Notificacion(
            id_notificacion=id_notificacion,
            tipo_evento=tipo_evento,
            prioridad=prioridad,
            titulo=titulo,
            mensaje=mensaje,
            enlace_accion=enlace_accion,
            leido=False,
            canales_enviados=canales_enviados,
            fecha_creacion=fecha_creacion,
        )
        lista = self._notificaciones.setdefault(id_usuario, [])
        lista.insert(0, nueva)
        return nueva

    def actualizar_notificacion(self, notificacion: Notificacion) -> Notificacion:
        return notificacion

    def eliminar_notificacion(self, id_usuario: str, id_notificacion: str) -> bool:
        notificacion = self.obtener_por_id(id_usuario, id_notificacion)
        if not notificacion:
            return False
        self._notificaciones[id_usuario].remove(notificacion)
        return True

    # ── Preferencias y dispositivos ───────────────────────────

    def obtener_preferencias(self, id_usuario: str) -> Optional[PreferenciasUsuario]:
        return self._preferencias.get(id_usuario)

    def guardar_preferencias(self, prefs: PreferenciasUsuario) -> PreferenciasUsuario:
        self._preferencias[prefs.id_usuario] = prefs
        return prefs

    def agregar_dispositivo(self, id_usuario: str, fcm_token: str) -> list[str]:
        tokens = self._dispositivos.setdefault(id_usuario, [])
        if fcm_token not in tokens:
            tokens.append(fcm_token)
        return tokens.copy()

    def obtener_dispositivos(self, id_usuario: str) -> list[str]:
        return self._dispositivos.get(id_usuario, []).copy()

    # ── Cola de reintentos ────────────────────────────────────

    def registrar_fallo_entrega(self, registro: dict) -> None:
        self._dead_letter_queue.append(registro)

    def obtener_fallos_entrega(self) -> list[dict]:
        return self._dead_letter_queue.copy()


# Instancia única compartida (Singleton simple)
alertas_notificaciones_repository = AlertasNotificacionesRepository()