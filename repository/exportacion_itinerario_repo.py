# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Optional
from domain.exportacion_itinerario import ActividadItinerario, Itinerario


class ExportacionItinerarioRepository:

    def __init__(self):
        # Almacén en memoria: lista de objetos Itinerario y tokens de suscripción
        self._datos: list[Itinerario] = []
        self._tokens_suscripcion: dict[str, str] = {}

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        iniciales = [
            Itinerario(
                id_itinerario="ITIN-2026-8841",
                titulo="Ruta por el Caribe Colombiano",
                propietario_id="USR-10293",
                es_publico_o_compartido=False,
                zona_horaria="America/Bogota",
                actividades=[
                    ActividadItinerario(
                        id_actividad="ACT-2026-101",
                        titulo="Vuelo BOG -> CTG (AV8520)",
                        descripcion="Confirmación: C78K1B.\nSalida: El Dorado Terminal 1.\nLlegada: Rafael Núñez.",
                        ubicacion="Aeropuerto El Dorado, Bogotá",
                        inicio_utc=datetime(2026, 11, 10, 14, 0, 0, tzinfo=timezone.utc),
                        fin_utc=datetime(2026, 11, 10, 16, 0, 0, tzinfo=timezone.utc),
                        alerta_minutos_antes=120,
                        dia_numero=1,
                        vale_reserva="RES-AV8520-C78K1B",
                    ),
                    ActividadItinerario(
                        id_actividad="ACT-2026-102",
                        titulo="Check-in Hotel Centro Histórico",
                        descripcion="Reserva confirmada para 2 noches.\nPresentar pasaporte o cédula.",
                        ubicacion="Centro Histórico, Cartagena",
                        inicio_utc=datetime(2026, 11, 10, 19, 0, 0, tzinfo=timezone.utc),
                        fin_utc=datetime(2026, 11, 10, 20, 0, 0, tzinfo=timezone.utc),
                        alerta_minutos_antes=60,
                        dia_numero=1,
                        vale_reserva="HTL-CTG-4490",
                    ),
                    ActividadItinerario(
                        id_actividad="ACT-2026-103",
                        titulo="Tour Islas del Rosario",
                        descripcion="Embarque en muelle turístico a las 08:00 hora local.",
                        ubicacion="Muelle de la Bodeguita, Cartagena",
                        inicio_utc=datetime(2026, 11, 11, 13, 0, 0, tzinfo=timezone.utc),
                        fin_utc=datetime(2026, 11, 11, 21, 0, 0, tzinfo=timezone.utc),
                        alerta_minutos_antes=90,
                        dia_numero=2,
                        vale_reserva="TUR-ROS-7712",
                    ),
                ],
            ),
            Itinerario(
                id_itinerario="ITIN-PRIVADO-999",
                titulo="Expedición Privada Amazónica",
                propietario_id="USR-8831",
                es_publico_o_compartido=False,
                zona_horaria="America/Bogota",
                actividades=[
                    ActividadItinerario(
                        id_actividad="ACT-2026-901",
                        titulo="Vuelo Privado Leticia",
                        descripcion="Itinerario privado no compartido.",
                        ubicacion="Aeropuerto Alfredo Vásquez Cobo",
                        inicio_utc=datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc),
                        fin_utc=datetime(2026, 12, 5, 14, 0, 0, tzinfo=timezone.utc),
                        alerta_minutos_antes=120,
                        dia_numero=1,
                    ),
                ],
            ),
        ]
        self._datos = iniciales

    # ── CRUD / consultas básicas ──────────────────────────────

    def obtener_todos(self) -> list[Itinerario]:
        return self._datos.copy()

    def obtener_por_id(self, id_itinerario: str) -> Optional[Itinerario]:
        limpio = id_itinerario.strip()
        return next((item for item in self._datos if item.id_itinerario == limpio), None)

    def crear(self, itinerario: Itinerario) -> Itinerario:
        existente = self.obtener_por_id(itinerario.id_itinerario)
        if existente:
            self._datos.remove(existente)
        self._datos.append(itinerario)
        return itinerario

    def eliminar(self, id_itinerario: str) -> bool:
        itinerario = self.obtener_por_id(id_itinerario)
        if not itinerario:
            return False
        self._datos.remove(itinerario)
        return True

    def obtener_token_suscripcion(self, id_itinerario: str, id_usuario: str) -> str:
        clave = f"{id_itinerario.strip()}:{id_usuario.strip()}"
        if clave not in self._tokens_suscripcion:
            self._tokens_suscripcion[clave] = (
                f"sub_{id_itinerario.strip().lower()}_{id_usuario.strip().lower()}"
            )
        return self._tokens_suscripcion[clave]


# Instancia única compartida (Singleton simple)
exportacion_itinerario_repository = ExportacionItinerarioRepository()