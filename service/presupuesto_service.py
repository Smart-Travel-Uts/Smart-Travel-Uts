# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import logging
from typing import Optional
from domain.presupuesto import (
    AccesoItinerarioDenegadoError,
    ItinerarioNoEncontradoError,
    PresupuestoInvalidoError,
    PresupuestoResumenResponse,
    PresupuestoUpdate,
    ServicioPresupuestoNoDisponibleError,
)
from repository.presupuesto_repo import PresupuestoRepository

logger = logging.getLogger(__name__)


class PresupuestoService:

    def __init__(self, repo: PresupuestoRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _obtener_itinerario_validado(
        self, id_itinerario: str, usuario_actual: Optional[str] = None
    ):
        # Regla: verificar disponibilidad de base de datos / servicio de divisas (503)
        if not self.repo.servicio_esta_disponible():
            logger.warning(
                "Servicio de presupuesto no disponible al consultar '%s'.",
                id_itinerario,
            )
            raise ServicioPresupuestoNoDisponibleError()

        limpio_id = (id_itinerario or "").strip().upper()
        itinerario = self.repo.obtener_por_id(limpio_id)
        if not itinerario:
            raise ItinerarioNoEncontradoError(limpio_id)

        if usuario_actual and not itinerario.usuario_autorizado(usuario_actual):
            raise AccesoItinerarioDenegadoError(limpio_id)

        return itinerario

    def consultar_presupuesto(
        self, id_itinerario: str, usuario_actual: Optional[str] = None
    ) -> tuple[str, PresupuestoResumenResponse]:
        itinerario = self._obtener_itinerario_validado(
            id_itinerario=id_itinerario,
            usuario_actual=usuario_actual,
        )
        resumen = itinerario.calcular_resumen()

        if resumen["estado_presupuesto"] == "SOBRECOSTO":
            mensaje = "Alerta de sobrecosto detectada en el presupuesto del itinerario"
        else:
            mensaje = "Consulta de presupuesto de itinerario exitosa"

        return mensaje, PresupuestoResumenResponse(**resumen)

    def actualizar_presupuesto(
        self,
        id_itinerario: str,
        datos: PresupuestoUpdate,
        usuario_actual: Optional[str] = None,
    ) -> tuple[str, PresupuestoResumenResponse]:
        itinerario = self._obtener_itinerario_validado(
            id_itinerario=id_itinerario,
            usuario_actual=usuario_actual,
        )

        # Regla: el presupuesto asignado debe ser un valor numérico mayor a cero (400)
        if datos.presupuesto_asignado is None or float(datos.presupuesto_asignado) <= 0:
            raise PresupuestoInvalidoError(
                "El presupuesto asignado debe ser un valor numérico mayor a cero."
            )

        actualizado = self.repo.guardar_presupuesto(
            id_itinerario=itinerario.id_itinerario,
            nuevo_monto=datos.presupuesto_asignado,
            nueva_moneda=datos.moneda,
        )
        if not actualizado:
            raise ItinerarioNoEncontradoError(id_itinerario)

        resumen = actualizado.calcular_resumen()
        return (
            "Presupuesto del itinerario actualizado exitosamente",
            PresupuestoResumenResponse(**resumen),
        )

    def configurar_servicio(self, disponible: bool) -> dict:
        estado = self.repo.configurar_servicio(disponible)
        return {
            "disponible": estado,
            "mensaje": (
                "Servicio de presupuesto habilitado"
                if estado
                else "Servicio de presupuesto marcado como no disponible"
            ),
        }