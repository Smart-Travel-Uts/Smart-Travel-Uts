# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import hashlib
import hmac
import json
import os
import re
from typing import Any, Optional
from domain.integracion_reservas import (
    ActividadVinculadaResponse,
    FirmaWebhookInvalidaError,
    OfertaNormalizadaResponse,
    ReservaDuplicadaError,
    SincronizarReservaRequest,
    WebhookReservaPayload,
)
from repository.integracion_reservas_repo import IntegracionReservasRepository


CLAVES_WEBHOOK_PROVEEDORES = {
    "AMADEUS": os.getenv("WEBHOOK_SECRET_AMADEUS", "secret-amadeus-2026"),
    "BOOKING_COM": os.getenv("WEBHOOK_SECRET_BOOKING", "secret-booking-2026"),
    "SKYSCANNER": os.getenv("WEBHOOK_SECRET_SKYSCANNER", "secret-skyscanner-2026"),
    "VIATOR": os.getenv("WEBHOOK_SECRET_VIATOR", "secret-viator-2026"),
}
REGEX_PNR_EN_TEXTO = re.compile(r"\b(?:PNR|CODE|LOCALIZADOR|BOOKING)[:\s#-]*([A-Z0-9\-]{5,20})\b", re.IGNORECASE)


class IntegracionReservasService:

    def __init__(self, repo: IntegracionReservasRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _calcular_firma_hmac(self, proveedor: str, cuerpo_raw: bytes) -> str:
        secreto = CLAVES_WEBHOOK_PROVEEDORES.get(proveedor.upper(), "secret-default-2026")
        return hmac.new(
            secreto.encode("utf-8"),
            cuerpo_raw,
            hashlib.sha256,
        ).hexdigest()

    def verificar_firma_webhook(
        self, proveedor: str, firma_recibida: Optional[str], cuerpo_raw: bytes
    ) -> None:
        prov_limpio = proveedor.strip().upper().replace(".", "_")
        if not firma_recibida or not firma_recibida.strip():
            raise FirmaWebhookInvalidaError(
                "La firma HMAC proporcionada en la cabecera 'X-Signature' está ausente."
            )

        firma_limpia = firma_recibida.strip()
        if firma_limpia.lower().startswith("sha256="):
            firma_limpia = firma_limpia.split("=", 1)[1].strip()

        firma_esperada = self._calcular_firma_hmac(prov_limpio, cuerpo_raw)
        if not hmac.compare_digest(firma_esperada.lower(), firma_limpia.lower()):
            raise FirmaWebhookInvalidaError(
                "La firma HMAC proporcionada en la cabecera 'X-Signature' no coincide con la clave secreta del proveedor."
            )

    def generar_firma_prueba(self, proveedor: str, payload: dict[str, Any]) -> str:
        prov_limpio = proveedor.strip().upper().replace(".", "_")
        cuerpo = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return self._calcular_firma_hmac(prov_limpio, cuerpo)

    def buscar_unificado(
        self,
        tipo: str,
        origen: Optional[str] = None,
        destino: Optional[str] = None,
        fecha_inicio: Optional[str] = None,
        pasajeros: int = 1,
    ) -> dict[str, Any]:
        tipo_limpio = tipo.strip().upper()
        degradados = set(self.repo.proveedores_degradados())
        ofertas_filtradas = self.repo.obtener_ofertas(tipo_limpio)

        resultados: list[dict[str, Any]] = []
        proveedores_consultados: list[str] = []
        proveedores_omitidos: list[dict[str, str]] = []

        for oferta in ofertas_filtradas:
            if oferta.proveedor in degradados:
                if not any(p["proveedor"] == oferta.proveedor for p in proveedores_omitidos):
                    proveedores_omitidos.append(
                        {
                            "proveedor": oferta.proveedor,
                            "estado": "CIRCUIT_BREAKER_OPEN",
                            "motivo": "Proveedor aislado por timeouts o errores consecutivos (> 3s).",
                        }
                    )
                continue

            if not oferta.es_reservable():
                continue

            if origen and oferta.salida and oferta.salida.get("aeropuerto") != origen.strip().upper():
                continue
            if destino and oferta.llegada and oferta.llegada.get("aeropuerto") != destino.strip().upper():
                continue

            resultados.append(OfertaNormalizadaResponse(**oferta.to_response()).model_dump())
            if oferta.proveedor not in proveedores_consultados:
                proveedores_consultados.append(oferta.proveedor)

        return {
            "criterios_busqueda": {
                "tipo_servicio": tipo_limpio,
                "origen": origen.strip().upper() if origen else None,
                "destino": destino.strip().upper() if destino else None,
                "fecha_inicio": fecha_inicio,
                "pasajeros": pasajeros,
            },
            "resultados": resultados,
            "metadata": {
                "proveedores_activos": proveedores_consultados,
                "proveedores_degradados": proveedores_omitidos,
                "total_resultados": len(resultados),
            },
        }

    def sincronizar_reserva(self, datos: SincronizarReservaRequest) -> ActividadVinculadaResponse:
        codigo_detectado = datos.codigo_confirmacion
        if datos.texto_confirmacion and not codigo_detectado:
            match = REGEX_PNR_EN_TEXTO.search(datos.texto_confirmacion)
            if match:
                codigo_detectado = match.group(1).strip().upper()

        id_tx = (
            datos.id_transaccion.strip()
            if datos.id_transaccion and datos.id_transaccion.strip()
            else f"SYNC-{codigo_detectado}"
        )

        existente = self.repo.buscar_existente(id_tx, codigo_detectado)
        if existente:
            raise ReservaDuplicadaError(
                f"La reserva con código '{codigo_detectado}' ya fue vinculada previamente.",
                existente.to_response(),
            )

        tipo_actividad = {
            "VUELO": "VUELO",
            "HOTEL": "ALOJAMIENTO",
            "TOUR": "ACTIVIDAD",
        }.get(datos.tipo_servicio or "", "RESERVA_EXTERNA")

        reserva = self.repo.crear(
            id_itinerario=datos.id_itinerario.strip().upper(),
            tipo_actividad=tipo_actividad,
            proveedor=datos.proveedor or "AMADEUS",
            codigo_confirmacion=codigo_detectado,
            id_transaccion=id_tx,
            estado_reserva="CONFIRMADO",
            detalles={"texto_confirmacion": datos.texto_confirmacion or ""},
        )
        return ActividadVinculadaResponse(**reserva.to_response())

    def procesar_webhook(
        self, proveedor_ruta: str, payload: WebhookReservaPayload
    ) -> ActividadVinculadaResponse:
        prov_limpio = proveedor_ruta.strip().upper().replace(".", "_")
        data_dict = payload.data or {}
        codigo_confirmacion = str(
            data_dict.get("booking_code")
            or data_dict.get("codigo_confirmacion")
            or data_dict.get("pnr")
            or ""
        ).strip().upper()

        if not codigo_confirmacion:
            raise ValueError("El payload del webhook no incluye 'booking_code' ni 'codigo_confirmacion'.")

        existente = self.repo.buscar_existente(payload.transaction_id, codigo_confirmacion)
        if existente:
            raise ReservaDuplicadaError(
                f"Reserva '{codigo_confirmacion}' ya procesada (transacción {payload.transaction_id}).",
                existente.to_response(),
            )

        id_itinerario = str(data_dict.get("id_itinerario") or "ITIN-2026-8841").strip().upper()
        tipo_actividad = "ALOJAMIENTO" if prov_limpio == "BOOKING_COM" else str(
            data_dict.get("tipo_actividad") or "RESERVA_EXTERNA"
        ).strip().upper()

        reserva = self.repo.crear(
            id_itinerario=id_itinerario,
            tipo_actividad=tipo_actividad,
            proveedor=prov_limpio,
            codigo_confirmacion=codigo_confirmacion,
            id_transaccion=payload.transaction_id,
            estado_reserva="CONFIRMADO",
            detalles=data_dict,
        )
        return ActividadVinculadaResponse(**reserva.to_response())

    def configurar_circuit_breaker(self, proveedor: str, degradado: bool) -> dict[str, Any]:
        self.repo.configurar_proveedor_degradado(proveedor, degradado)
        return {
            "proveedores_degradados": self.repo.proveedores_degradados(),
        }