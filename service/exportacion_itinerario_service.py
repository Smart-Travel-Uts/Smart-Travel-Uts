# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from domain.exportacion_itinerario import (
    AccesoItinerarioDenegadoError,
    ExportacionICalResponse,
    Itinerario,
    ItinerarioNoEncontradoError,
    OfflineBundleResponse,
)
from repository.exportacion_itinerario_repo import ExportacionItinerarioRepository


class ExportacionItinerarioService:

    def __init__(self, repo: ExportacionItinerarioRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _obtener_itinerario_autorizado(
        self, id_itinerario: str, id_usuario: str
    ) -> Itinerario:
        itinerario = self.repo.obtener_por_id(id_itinerario)
        if not itinerario:
            raise ItinerarioNoEncontradoError(
                f"El itinerario '{id_itinerario}' no existe"
            )
        if not itinerario.puede_exportar(id_usuario):
            raise AccesoItinerarioDenegadoError(
                "El itinerario especificado no existe o no se tienen permisos para su exportación."
            )
        return itinerario

    @staticmethod
    def _escapar_ics(texto: str) -> str:
        return (
            texto.replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace("\r\n", "\\n")
            .replace("\n", "\\n")
        )

    @staticmethod
    def _formatear_dt_ics(dt: datetime) -> str:
        return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def generar_ical(
        self, id_itinerario: str, id_usuario: str
    ) -> tuple[str, ExportacionICalResponse]:
        itinerario = self._obtener_itinerario_autorizado(id_itinerario, id_usuario)
        if not itinerario.tiene_actividades_programadas():
            raise ValueError("El itinerario no tiene actividades programadas para exportar")

        token_sub = self.repo.obtener_token_suscripcion(
            itinerario.id_itinerario, id_usuario
        )
        ahora_utc = datetime.now(timezone.utc)
        dtstamp = self._formatear_dt_ics(ahora_utc)

        lineas = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Smart Travel App//NONSGML v1.0//ES",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            f"X-WR-CALNAME:Smart Travel - {self._escapar_ics(itinerario.titulo)}",
            f"X-WR-TIMEZONE:{itinerario.zona_horaria}",
        ]

        for act in itinerario.actividades:
            aviso_min = act.alerta_minutos_antes if act.alerta_minutos_antes > 0 else 30
            lineas.extend([
                "BEGIN:VEVENT",
                f"UID:{act.id_actividad}@smarttravel.app",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{self._formatear_dt_ics(act.inicio_utc)}",
                f"DTEND:{self._formatear_dt_ics(act.fin_utc)}",
                f"SUMMARY:{self._escapar_ics(act.titulo)}",
                f"DESCRIPTION:{self._escapar_ics(act.descripcion)}",
                f"LOCATION:{self._escapar_ics(act.ubicacion)}",
                "STATUS:CONFIRMED",
                "BEGIN:VALARM",
                f"TRIGGER:-PT{aviso_min}M",
                "ACTION:DISPLAY",
                f"DESCRIPTION:Recordatorio: {self._escapar_ics(act.titulo)}",
                "END:VALARM",
                "END:VEVENT",
            ])

        lineas.append("END:VCALENDAR")
        contenido_ics = "\r\n".join(lineas) + "\r\n"

        respuesta = ExportacionICalResponse(
            id_itinerario=itinerario.id_itinerario,
            titulo=itinerario.titulo,
            url_sincronizacion=f"https://smarttravel.app/api/v1/calendars/sub/{token_sub}.ics",
            formato="text/calendar",
            total_eventos_exportados=len(itinerario.actividades),
            fecha_generacion=ahora_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        return contenido_ics, respuesta

    @staticmethod
    def _escapar_pdf(texto: str) -> str:
        ascii_texto = texto.encode("latin-1", errors="replace").decode("latin-1")
        return ascii_texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def generar_pdf(self, id_itinerario: str, id_usuario: str) -> bytes:
        itinerario = self._obtener_itinerario_autorizado(id_itinerario, id_usuario)

        lineas_texto: list[str] = [
            f"SMART TRAVEL - ITINERARIO: {itinerario.titulo}",
            f"ID: {itinerario.id_itinerario} | Zona Horaria: {itinerario.zona_horaria}",
            "------------------------------------------------------------",
        ]
        for act in itinerario.actividades:
            fecha_str = act.inicio_utc.strftime("%Y-%m-%d %H:%M UTC")
            lineas_texto.append(f"Dia {act.dia_numero} | {fecha_str} | {act.titulo}")
            lineas_texto.append(f"  Ubicacion: {act.ubicacion}")
            if act.vale_reserva:
                lineas_texto.append(f"  Reserva/Vale: {act.vale_reserva}")

        comandos = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
        for indice, linea in enumerate(lineas_texto):
            escapada = self._escapar_pdf(linea[:95])
            if indice == 0:
                comandos.append(f"({escapada}) Tj")
            else:
                comandos.append(f"T* ({escapada}) Tj")
        comandos.append("ET")
        stream_content = "\n".join(comandos).encode("latin-1")

        obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        obj3 = (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        )
        obj4 = b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        obj5 = (
            f"5 0 obj\n<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
            + stream_content
            + b"\nendstream\nendobj\n"
        )

        header = b"%PDF-1.4\n"
        objetos = [obj1, obj2, obj3, obj4, obj5]
        offsets = []
        cursor = len(header)
        for obj in objetos:
            offsets.append(cursor)
            cursor += len(obj)

        xref_inicio = cursor
        xref = [f"xref\n0 {len(objetos) + 1}\n".encode("ascii"), b"0000000000 65535 f \n"]
        for off in offsets:
            xref.append(f"{off:010d} 00000 n \n".encode("ascii"))

        trailer = (
            f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_inicio}\n%%EOF\n"
        ).encode("ascii")

        return header + b"".join(objetos) + b"".join(xref) + trailer

    def generar_offline_bundle(
        self, id_itinerario: str, id_usuario: str
    ) -> OfflineBundleResponse:
        itinerario = self._obtener_itinerario_autorizado(id_itinerario, id_usuario)
        ahora_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        actividades_dicts = [act.to_dict() for act in itinerario.actividades]
        vales = [
            {
                "id_actividad": act.id_actividad,
                "titulo": act.titulo,
                "codigo_vale": act.vale_reserva,
            }
            for act in itinerario.actividades
            if act.vale_reserva
        ]

        return OfflineBundleResponse(
            id_itinerario=itinerario.id_itinerario,
            titulo=itinerario.titulo,
            zona_horaria=itinerario.zona_horaria,
            version_bundle=f"v1-{itinerario.id_itinerario}-{len(actividades_dicts)}",
            generado_en=ahora_iso,
            modo_offline_soportado=["Service Worker", "IndexedDB", "LocalStorage"],
            sincronizacion_diferida=True,
            total_actividades=len(actividades_dicts),
            actividades=actividades_dicts,
            vales_y_reservas=vales,
        )