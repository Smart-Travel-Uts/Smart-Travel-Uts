# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import logging
from domain.pagos import (
    DIVISAS_SOPORTADAS,
    PagoCreate,
    PagoRechazadoError,
    PagoResponse,
    PasarelaNoDisponibleError,
    TasasCambioResponse,
)
from repository.pagos_repo import PagosRepository

logger = logging.getLogger(__name__)


class PagosService:

    def __init__(self, repo: PagosRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def obtener_tasas_cambio(self, base: str = "USD") -> TasasCambioResponse:
        moneda_base = (base or "").strip().upper()
        if moneda_base not in DIVISAS_SOPORTADAS:
            raise ValueError(
                f"La divisa base '{moneda_base}' no está habilitada en el sistema."
            )

        actualizacion, tasas_usd = self.repo.obtener_tasas_desde_usd()
        tasa_base_en_usd = tasas_usd[moneda_base]

        if moneda_base == "USD":
            tasas_calculadas = {
                div: tasa for div, tasa in tasas_usd.items() if div != "USD"
            }
        else:
            tasas_calculadas = {
                div: round(tasa / tasa_base_en_usd, 6)
                for div, tasa in tasas_usd.items()
                if div != moneda_base
            }

        return TasasCambioResponse(
            moneda_base=moneda_base,
            actualizacion=actualizacion,
            tasas=tasas_calculadas,
        )

    def procesar_pago(self, datos: PagoCreate) -> PagoResponse:
        # Regla: verificar que la reserva exista
        reserva = self.repo.obtener_reserva_por_id(datos.id_reserva)
        if not reserva:
            raise ValueError(f"La reserva '{datos.id_reserva}' no existe.")

        # Regla: verificar disponibilidad de la pasarela externa primero (503)
        if not self.repo.pasarela_esta_disponible(datos.pasarela):
            logger.warning(
                "Pasarela '%s' no disponible al procesar pago para reserva '%s'.",
                datos.pasarela,
                datos.id_reserva,
            )
            raise PasarelaNoDisponibleError(datos.pasarela)

        # Regla: no permitir cobro sobre una reserva ya liquidada (409)
        if not reserva.esta_pendiente():
            reserva.marcar_pagada()

        # Regla: simular rechazo de pasarela para tokens de prueba de declinación (400)
        token_limpio = datos.token_pasarela.strip().lower()
        if (
            "declin" in token_limpio
            or "insufficient" in token_limpio
            or "rechaz" in token_limpio
        ):
            logger.info(
                "Pago rechazado por pasarela '%s' para reserva '%s'.",
                datos.pasarela,
                datos.id_reserva,
            )
            raise PagoRechazadoError(
                codigo_error="card_declined",
                motivo="Fondos insuficientes en la cuenta del tarjetahabiente.",
            )

        # Marcar reserva como pagada solo cuando el cobro pasa validaciones y rechazo
        reserva.marcar_pagada()

        transaccion = self.repo.crear_transaccion(
            id_reserva=reserva.id_reserva,
            monto_pagado=datos.monto,
            divisa=datos.divisa,
            pasarela=datos.pasarela,
            metodo_pago=datos.metodo_pago,
            estado_pago="APROBADO",
        )
        return PagoResponse(**transaccion.to_response())

    def configurar_pasarela(self, pasarela: str, disponible: bool) -> dict:
        nombre = (pasarela or "").strip().upper()
        if nombre not in {"STRIPE", "PAYPAL"}:
            raise ValueError("Pasarela inválida. Use STRIPE o PAYPAL.")
        estado = self.repo.configurar_pasarela_disponible(nombre, disponible)
        return {
            "pasarela": nombre,
            "disponible": estado,
            "mensaje": (
                f"Pasarela {nombre} habilitada"
                if estado
                else f"Pasarela {nombre} marcada como fuera de línea"
            ),
        }

    def listar_transacciones(self) -> list[PagoResponse]:
        return [
            PagoResponse(**tx.to_response()) for tx in self.repo.obtener_transacciones()
        ]