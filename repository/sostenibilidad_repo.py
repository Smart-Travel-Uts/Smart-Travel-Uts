# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.sostenibilidad import ItinerarioAmbiental, Trayecto


class SostenibilidadRepository:

    def __init__(self):
        # Almacén en memoria: itinerarios, factores de emisión y estado del motor
        self._itinerarios: dict[str, ItinerarioAmbiental] = {}
        self._factores_emision_kg_km: dict[str, float] = {}
        self._motor_disponible: bool = True

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._factores_emision_kg_km = {
            "AVION": 0.2583,
            "VEHICULO_PARTICULAR": 0.171,
            "AUTOBUS_COMPARTIDO": 0.068,
            "TRANSPORTE_PUBLICO": 0.0778,
            "TREN_ELECTRICO": 0.0377,
            "BICICLETA": 0.0,
            "CAMINATA": 0.0,
        }

        self._itinerarios = {
            "ITN-2026-881": ItinerarioAmbiental(
                id_itinerario="ITN-2026-881",
                trayectos=[
                    Trayecto(
                        id_trayecto="TRJ-01",
                        tipo_transporte="AVION",
                        distancia_km=1200.0,
                        sugerencia_alternativa="Tren de alta velocidad reduce emisiones en un 70%",
                    ),
                    Trayecto(
                        id_trayecto="TRJ-02",
                        tipo_transporte="TRANSPORTE_PUBLICO",
                        distancia_km=45.0,
                        sugerencia_alternativa=None,
                    ),
                ],
            ),
            "ITN-2026-CORRUPTO": ItinerarioAmbiental(
                id_itinerario="ITN-2026-CORRUPTO",
                trayectos=[
                    Trayecto(
                        id_trayecto="TRJ-99",
                        tipo_transporte="COHETE_SUPERSONICO",
                        distancia_km=500.0,
                        sugerencia_alternativa=None,
                    ),
                ],
            ),
        }
        self._motor_disponible = True

    # ── Consulta de itinerarios y trayectos ───────────────────

    def obtener_itinerarios(self) -> list[ItinerarioAmbiental]:
        return list(self._itinerarios.values())

    def obtener_itinerario_por_id(
        self, id_itinerario: str
    ) -> Optional[ItinerarioAmbiental]:
        return self._itinerarios.get(id_itinerario.strip().upper())

    def obtener_trayecto_por_id(
        self, id_trayecto: str
    ) -> Optional[tuple[str, Trayecto]]:
        objetivo = id_trayecto.strip().upper()
        for id_itinerario, itinerario in self._itinerarios.items():
            for trayecto in itinerario.trayectos:
                if trayecto.id_trayecto.upper() == objetivo:
                    return id_itinerario, trayecto
        return None

    # ── Factores de emisión y estado del motor ────────────────

    def obtener_factor_emision(self, tipo_transporte: str) -> Optional[float]:
        return self._factores_emision_kg_km.get(tipo_transporte.strip().upper())

    def obtener_factores_emision(self) -> dict[str, float]:
        return self._factores_emision_kg_km.copy()

    def esta_motor_disponible(self) -> bool:
        return self._motor_disponible

    def configurar_motor_disponible(self, disponible: bool) -> bool:
        self._motor_disponible = disponible
        return self._motor_disponible


# Instancia única compartida (Singleton simple)
sostenibilidad_repository = SostenibilidadRepository()