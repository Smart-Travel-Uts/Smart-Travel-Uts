# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import hashlib
from typing import Any, Optional
from domain.gamificacion import (
    CanjeRecompensaCreate,
    CanjeRecompensaResponse,
    EventoDuplicadoError,
    EventoGamificacionCreate,
    MedallaResponse,
    Nivel,
    RecompensaNoDisponibleError,
    SaldoInsuficienteError,
    TransaccionPuntos,
    TransaccionPuntosResponse,
)
from repository.gamificacion_repo import GamificacionRepository


class GamificacionService:

    REGLAS_EVENTOS: dict[str, dict[str, int]] = {
        "ITINERARIO_COMPLETADO": {"puntos": 300, "xp": 450},
        "RESENA_PUBLICADA": {"puntos": 120, "xp": 200},
        "LUGAR_VISITADO": {"puntos": 150, "xp": 250},
    }

    def __init__(self, repo: GamificacionRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _calcular_nivel(self, xp_actual: int) -> dict[str, Any]:
        niveles = self.repo.obtener_niveles()
        nivel_actual: Optional[Nivel] = None
        for nivel in niveles:
            if xp_actual >= nivel.xp_minimo:
                nivel_actual = nivel
        if not nivel_actual and niveles:
            nivel_actual = niveles[0]
        if not nivel_actual:
            return {
                "id_nivel": 1,
                "nombre": "Viajero Bronce",
                "xp_actual": xp_actual,
                "xp_siguiente_nivel": 1000,
                "porcentaje_progreso": 0.0,
            }
        return {
            "id_nivel": nivel_actual.id_nivel,
            "nombre": nivel_actual.nombre,
            "xp_actual": xp_actual,
            "xp_siguiente_nivel": nivel_actual.xp_siguiente_nivel,
            "porcentaje_progreso": nivel_actual.porcentaje_progreso(xp_actual),
        }

    def _generar_codigo_promocional(self, id_recompensa: str, id_tx: str) -> str:
        semilla = f"{id_recompensa}:{id_tx}".encode("utf-8")
        sufijo = hashlib.sha256(semilla).hexdigest()[:6].upper()
        prefijo = id_recompensa.split("-")[0][:6]
        return f"{prefijo}-{sufijo}"

    def obtener_resumen(self, id_usuario: str) -> dict[str, Any]:
        self.repo.asegurar_usuario(id_usuario)
        metricas_puntos = self.repo.obtener_metricas_puntos(id_usuario)
        xp_actual = self.repo.obtener_xp(id_usuario)
        nivel_info = self._calcular_nivel(xp_actual)

        medallas = self.repo.obtener_medallas_usuario(id_usuario)
        desbloqueadas = [m for m in medallas if m.desbloqueada]
        ultimas_ordenadas = sorted(
            desbloqueadas,
            key=lambda m: m.fecha_desbloqueo or "",
            reverse=True,
        )
        ultimas_obtenidas = [
            {
                "id_medalla": m.id_medalla,
                "nombre": m.nombre,
                "descripcion": m.descripcion,
                "icon_url": m.icon_url,
                "fecha_desbloqueo": m.fecha_desbloqueo,
            }
            for m in ultimas_ordenadas[:3]
        ]

        return {
            "id_usuario": id_usuario,
            "puntos_fidelidad": metricas_puntos,
            "nivel_actual": nivel_info,
            "medallas_resumen": {
                "total_desbloqueadas": len(desbloqueadas),
                "total_disponibles": len(medallas),
                "ultimas_obtenidas": ultimas_obtenidas,
            },
        }

    def listar_medallas(
        self, id_usuario: str, estado: Optional[str] = None
    ) -> list[MedallaResponse]:
        medallas = self.repo.obtener_medallas_usuario(id_usuario)
        if estado:
            filtro = estado.strip().lower()
            if filtro == "desbloqueadas":
                medallas = [m for m in medallas if m.desbloqueada]
            elif filtro == "bloqueadas":
                medallas = [m for m in medallas if not m.desbloqueada]
            else:
                raise ValueError(
                    "Filtro 'estado' inválido. Use 'desbloqueadas' o 'bloqueadas'"
                )
        return [MedallaResponse(**m.to_response()) for m in medallas]

    def canjear_recompensa(
        self, id_usuario: str, datos: CanjeRecompensaCreate
    ) -> CanjeRecompensaResponse:
        recompensa = self.repo.obtener_recompensa_por_id(datos.id_recompensa)
        if not recompensa:
            raise ValueError(f"Recompensa '{datos.id_recompensa}' no encontrada")

        # Regla: validar vigencia, estado activo y stock disponible
        recompensa.validar_disponibilidad()

        if (
            datos.puntos_requeridos is not None
            and datos.puntos_requeridos != recompensa.puntos_requeridos
        ):
            raise ValueError(
                f"Los puntos requeridos ({datos.puntos_requeridos}) no coinciden con el catálogo ({recompensa.puntos_requeridos})"
            )

        # Regla: validar saldo suficiente antes de descontar stock o saldo
        saldo_actual = self.repo.obtener_saldo_puntos(id_usuario)
        if saldo_actual < recompensa.puntos_requeridos:
            raise SaldoInsuficienteError(
                f"El usuario posee {saldo_actual} puntos disponibles, pero la recompensa requiere {recompensa.puntos_requeridos} puntos.",
                saldo_actual=saldo_actual,
                puntos_requeridos=recompensa.puntos_requeridos,
            )

        recompensa.consumir_stock()
        saldo_restante = self.repo.registrar_canje_puntos(
            id_usuario, recompensa.puntos_requeridos
        )

        id_tx = self.repo.generar_id_transaccion("TX-CANJE")
        codigo_promo = self._generar_codigo_promocional(recompensa.id_recompensa, id_tx)

        tx = TransaccionPuntos(
            id_transaccion=id_tx,
            id_usuario=id_usuario,
            tipo="CANJEADO",
            puntos=-recompensa.puntos_requeridos,
            xp=0,
            concepto=f"Canje: {recompensa.titulo}",
            codigo_promocional=codigo_promo,
        )
        self.repo.registrar_transaccion(tx)

        return CanjeRecompensaResponse(
            id_transaccion=id_tx,
            id_recompensa=recompensa.id_recompensa,
            titulo_recompensa=recompensa.titulo,
            codigo_promocional=codigo_promo,
            puntos_descontados=recompensa.puntos_requeridos,
            saldo_restante=saldo_restante,
            fecha_expiracion_codigo=recompensa.fecha_expiracion,
        )

    def procesar_evento(self, evento: EventoGamificacionCreate) -> dict[str, Any]:
        # Regla de idempotencia: si event_id ya fue procesado, no otorgar puntos dobles
        existente = self.repo.obtener_evento_procesado(evento.event_id)
        if existente:
            raise EventoDuplicadoError(
                f"El evento '{evento.event_id}' ya fue procesado anteriormente.",
                evento_existente=existente,
            )

        regla = self.REGLAS_EVENTOS.get(evento.event_type)
        if not regla:
            raise ValueError(f"Tipo de evento no configurado: {evento.event_type}")

        puntos_ganados = regla["puntos"]
        xp_ganada = regla["xp"]
        medallas_desbloqueadas: list[dict[str, Any]] = []

        for medalla in self.repo.obtener_medallas_usuario(evento.id_usuario):
            if medalla.evento_objetivo == evento.event_type and not medalla.desbloqueada:
                recien_desbloqueada = medalla.registrar_avance(1)
                if recien_desbloqueada:
                    puntos_ganados += medalla.puntos_recompensa
                    xp_ganada += medalla.xp_recompensa
                    medallas_desbloqueadas.append(medalla.to_response())

        nuevo_saldo = self.repo.sumar_puntos_ganados(evento.id_usuario, puntos_ganados)
        nuevo_xp = self.repo.sumar_xp(evento.id_usuario, xp_ganada)
        nivel_actual = self._calcular_nivel(nuevo_xp)

        id_tx = self.repo.generar_id_transaccion("TX-GANO")
        tx = TransaccionPuntos(
            id_transaccion=id_tx,
            id_usuario=evento.id_usuario,
            tipo="GANADO",
            puntos=puntos_ganados,
            xp=xp_ganada,
            concepto=f"Evento {evento.event_type}",
            id_evento=evento.event_id,
        )
        self.repo.registrar_transaccion(tx)

        resultado = {
            "event_id": evento.event_id,
            "event_type": evento.event_type,
            "id_usuario": evento.id_usuario,
            "id_transaccion": id_tx,
            "puntos_otorgados": puntos_ganados,
            "xp_otorgada": xp_ganada,
            "saldo_actual": nuevo_saldo,
            "nivel_actual": nivel_actual,
            "medallas_desbloqueadas": medallas_desbloqueadas,
        }
        self.repo.guardar_evento_procesado(evento.event_id, resultado)
        return resultado

    def obtener_historial_puntos(
        self, id_usuario: str, pagina: int = 1, tamano: int = 10
    ) -> dict[str, Any]:
        if pagina < 1 or tamano < 1:
            raise ValueError("La página y el tamaño deben ser mayores o iguales a 1")

        transacciones = list(
            reversed(self.repo.obtener_transacciones_usuario(id_usuario))
        )
        total = len(transacciones)
        inicio = (pagina - 1) * tamano
        fin = inicio + tamano
        items = [
            TransaccionPuntosResponse(**t.to_response()).model_dump()
            for t in transacciones[inicio:fin]
        ]

        return {
            "id_usuario": id_usuario,
            "pagina": pagina,
            "tamano": tamano,
            "total_registros": total,
            "transacciones": items,
        }