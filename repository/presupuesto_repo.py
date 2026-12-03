# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.presupuesto import (
    ItemGastoItinerario,
    ItinerarioPresupuesto,
)


class PresupuestoRepository:

    def __init__(self):
        # Almacén en memoria: lista de objetos ItinerarioPresupuesto
        self._datos: list[ItinerarioPresupuesto] = []
        self._servicio_disponible: bool = True

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._datos = [
            ItinerarioPresupuesto(
                id_itinerario="ITI-508",
                propietario="USR-10293",
                colaboradores=["USR-COL-01", "USR-88219"],
                moneda="COP",
                presupuesto_asignado=3_000_000.00,
                items=[
                    ItemGastoItinerario("VUELOS", 1_150_000.00, "COP"),
                    ItemGastoItinerario("ALOJAMIENTO", 1_161_000.00, "COP"),
                    ItemGastoItinerario("ACTIVIDADES", 239_000.00, "COP"),
                ],
            ),
            ItinerarioPresupuesto(
                id_itinerario="ITI-509",
                propietario="USR-10293",
                colaboradores=["USR-88219"],
                moneda="COP",
                presupuesto_asignado=3_000_000.00,
                items=[
                    ItemGastoItinerario("VUELOS", 500_000.00, "COP"),
                    ItemGastoItinerario("ALOJAMIENTO", 500_000.00, "COP"),
                    ItemGastoItinerario("ACTIVIDADES", 200_000.00, "COP"),
                ],
            ),
            ItinerarioPresupuesto(
                id_itinerario="ITI-PRIVADO-01",
                propietario="USR-OTRO-99",
                colaboradores=[],
                moneda="COP",
                presupuesto_asignado=2_000_000.00,
                items=[
                    ItemGastoItinerario("VUELOS", 800_000.00, "COP"),
                ],
            ),
        ]
        self._servicio_disponible = True

    # ── Consulta y persistencia de itinerarios ────────────────

    def obtener_todos(self) -> list[ItinerarioPresupuesto]:
        return self._datos.copy()

    def obtener_por_id(self, id_itinerario: str) -> Optional[ItinerarioPresupuesto]:
        objetivo = (id_itinerario or "").strip().upper()
        return next((i for i in self._datos if i.id_itinerario == objetivo), None)

    def guardar_presupuesto(
        self,
        id_itinerario: str,
        nuevo_monto: float,
        nueva_moneda: Optional[str] = None,
    ) -> Optional[ItinerarioPresupuesto]:
        itinerario = self.obtener_por_id(id_itinerario)
        if not itinerario:
            return None
        itinerario.actualizar_presupuesto(
            nuevo_monto=nuevo_monto,
            nueva_moneda=nueva_moneda,
        )
        return itinerario

    def agregar_item_gasto(
        self,
        id_itinerario: str,
        categoria: str,
        monto: float,
        moneda: Optional[str] = None,
    ) -> Optional[ItinerarioPresupuesto]:
        itinerario = self.obtener_por_id(id_itinerario)
        if not itinerario:
            return None
        itinerario.items.append(
            ItemGastoItinerario(
                categoria=categoria,
                monto=monto,
                moneda=moneda or itinerario.moneda,
            )
        )
        return itinerario

    # ── Estado del servicio / base de datos ───────────────────

    def servicio_esta_disponible(self) -> bool:
        return self._servicio_disponible

    def configurar_servicio(self, disponible: bool) -> bool:
        self._servicio_disponible = disponible
        return self._servicio_disponible


# Instancia única compartida (Singleton simple)
presupuesto_repository = PresupuestoRepository()