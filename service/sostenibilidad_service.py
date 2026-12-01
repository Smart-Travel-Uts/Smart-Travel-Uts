# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import logging
from typing import Optional
from domain.sostenibilidad import (
    AlternativaEcologicaResponse,
    AlternativasTrayectoResponse,
    DesgloseTrayectoResponse,
    HuellaItinerarioResponse,
    ItinerarioAmbiental,
    ItinerarioNoEncontradoError,
    MotorAmbientalNoDisponibleError,
    ResumenImpactoResponse,
    TransporteNoReconocidoError,
)
from repository.sostenibilidad_repo import SostenibilidadRepository

logger = logging.getLogger(__name__)


class SostenibilidadService:

    def __init__(self, repo: SostenibilidadRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _validar_motor(self) -> None:
        # Regla: verificar disponibilidad del servicio analítico de emisiones
        if not self.repo.esta_motor_disponible():
            logger.warning("Motor de factores de emisión fuera de línea.")
            raise MotorAmbientalNoDisponibleError()

    def calcular_huella(self, id_itinerario: str) -> HuellaItinerarioResponse:
        self._validar_motor()

        if not id_itinerario or not id_itinerario.strip():
            raise ValueError("El parámetro id_itinerario es obligatorio")

        itinerario = self.repo.obtener_itinerario_por_id(id_itinerario)
        if not itinerario:
            raise ItinerarioNoEncontradoError(id_itinerario.strip().upper())

        desglose: list[DesgloseTrayectoResponse] = []
        emision_total = 0.0
        emision_base_promedio = 0.0

        for trayecto in itinerario.trayectos:
            factor = self.repo.obtener_factor_emision(trayecto.tipo_transporte)
            if factor is None:
                logger.error(
                    "Tipo de transporte no reconocido '%s' en trayecto '%s'",
                    trayecto.tipo_transporte,
                    trayecto.id_trayecto,
                )
                raise TransporteNoReconocidoError(
                    tipo_transporte=trayecto.tipo_transporte,
                    id_trayecto=trayecto.id_trayecto,
                )

            emision_trayecto = trayecto.calcular_emision_kg(factor)
            emision_total = round(emision_total + emision_trayecto, 2)

            # Referencia base de comparación (p. ej. vehículo particular o avión)
            factor_base = max(factor, 0.22)
            emision_base_promedio = round(
                emision_base_promedio + (trayecto.distancia_km * factor_base), 2
            )

            desglose.append(
                DesgloseTrayectoResponse(**trayecto.to_desglose(emision_trayecto))
            )

        nivel_impacto = ItinerarioAmbiental.clasificar_impacto(emision_total)
        arboles = ItinerarioAmbiental.calcular_arboles_absorcion(emision_total)
        reduccion_pct = ItinerarioAmbiental.calcular_reduccion_vs_promedio(
            emision_total, emision_base_promedio
        )

        resumen = ResumenImpactoResponse(
            emision_total_kg_co2=emision_total,
            nivel_impacto=nivel_impacto,
            equivalente_arboles_absorcion=arboles,
            porcentaje_reduccion_vs_promedio=reduccion_pct,
        )

        return HuellaItinerarioResponse(
            id_itinerario=itinerario.id_itinerario,
            resumen_impacto=resumen,
            desglose_trayectos=desglose,
        )

    def obtener_alternativas(
        self, id_trayecto: str
    ) -> AlternativasTrayectoResponse:
        self._validar_motor()

        if not id_trayecto or not id_trayecto.strip():
            raise ValueError("El parámetro id_trayecto es obligatorio")

        hallazgo = self.repo.obtener_trayecto_por_id(id_trayecto)
        if not hallazgo:
            raise ValueError(f"Trayecto '{id_trayecto.strip().upper()}' no encontrado")

        _, trayecto = hallazgo
        factor_actual = self.repo.obtener_factor_emision(trayecto.tipo_transporte)
        if factor_actual is None:
            raise TransporteNoReconocidoError(
                tipo_transporte=trayecto.tipo_transporte,
                id_trayecto=trayecto.id_trayecto,
            )

        emision_actual = trayecto.calcular_emision_kg(factor_actual)

        # Regla: sugerir opciones de menor emisión y calcular ahorro de CO2
        candidatos = [
            ("TREN_ELECTRICO", 0.05, 65.0),
            ("AUTOBUS_COMPARTIDO", 0.07, 35.0),
            ("TRANSPORTE_PUBLICO", 0.08, 18.0),
        ]

        alternativas: list[AlternativaEcologicaResponse] = []
        for tipo_alt, tarifa_usd_km, tarifa_base in candidatos:
            factor_alt = self.repo.obtener_factor_emision(tipo_alt)
            if factor_alt is None or factor_alt >= factor_actual:
                continue

            emision_alt = trayecto.calcular_emision_kg(factor_alt)
            ahorro = round(max(0.0, emision_actual - emision_alt), 2)
            duracion_min = max(30, round((trayecto.distancia_km / 180.0) * 60))
            costo_usd = round(max(tarifa_base, trayecto.distancia_km * tarifa_usd_km), 2)

            alternativas.append(
                AlternativaEcologicaResponse(
                    tipo_transporte=tipo_alt,
                    emision_estimada_kg_co2=emision_alt,
                    ahorro_kg_co2=ahorro,
                    duracion_estimada_min=duracion_min,
                    costo_estimado_usd=costo_usd,
                )
            )

        return AlternativasTrayectoResponse(
            id_trayecto_original=trayecto.id_trayecto,
            emision_actual_kg_co2=emision_actual,
            alternativas=alternativas,
        )

    def configurar_motor(self, disponible: bool) -> dict:
        estado = self.repo.configurar_motor_disponible(disponible)
        return {
            "motor_disponible": estado,
            "mensaje": (
                "Motor ambiental activo"
                if estado
                else "Motor ambiental marcado como fuera de línea"
            ),
        }