# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.traduccion_divisas import (
    ConversionMonedaCreate,
    ConversionMonedaResponse,
    DivisaNoSoportadaError,
    IDIOMAS_SOPORTADOS,
    LugarNoEncontradoError,
    LugarTraducidoResponse,
    MONEDAS_SOPORTADAS,
    TraduccionTextoCreate,
    TraduccionTextoResponse,
    timestamp_actual_iso,
)
from repository.traduccion_divisas_repo import TraduccionDivisasRepository


class TraduccionDivisasService:

    def __init__(self, repo: TraduccionDivisasRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def _detectar_idioma(self, texto: str, idioma_explicitado: Optional[str]) -> str:
        if idioma_explicitado:
            return idioma_explicitado.strip().lower()
        minuscula = texto.lower()
        if any(p in minuscula for p in ["musée", "le ", "est ", "paris", "bonjour"]):
            return "fr"
        if any(p in minuscula for p in ["the ", "museum", "tour", "flight", "hotel"]):
            return "en"
        if any(p in minuscula for p in ["museo", "el ", "la ", "viaje", "precio", "ubicación", "castillo"]):
            return "es"
        return "en"

    def _traducir_con_proveedor(self, texto: str, origen: str, destino: str) -> str:
        if origen == destino:
            return texto
        prefijos = {
            "es": "[ES]",
            "en": "[EN]",
            "fr": "[FR]",
            "pt": "[PT]",
            "de": "[DE]",
            "it": "[IT]",
        }
        marca = prefijos.get(destino.lower(), f"[{destino.upper()}]")
        return f"{marca} {texto}"

    def listar_tasas(self) -> list[dict]:
        return [t.to_response() for t in self.repo.listar_tasas()]

    def traducir_texto(self, datos: TraduccionTextoCreate) -> TraduccionTextoResponse:
        # datos ya validó idiomas y texto en el dominio (Pydantic)
        origen = self._detectar_idioma(datos.texto, datos.idioma_origen)
        destino = datos.idioma_destino.lower()

        # Regla: si el texto ya está en el idioma solicitado, omitir traducción
        if origen == destino:
            return TraduccionTextoResponse(
                texto_original=datos.texto,
                texto_traducido=datos.texto,
                idioma_origen=origen,
                idioma_destino=destino,
                traducido_por_ia=False,
                desde_cache=False,
            )

        # Regla: consultar caché antes de llamar al proveedor externo
        en_cache = self.repo.obtener_traduccion_cache(origen, destino, datos.texto)
        if en_cache is not None:
            return TraduccionTextoResponse(
                texto_original=datos.texto,
                texto_traducido=en_cache,
                idioma_origen=origen,
                idioma_destino=destino,
                traducido_por_ia=True,
                desde_cache=True,
            )

        traducido = self._traducir_con_proveedor(datos.texto, origen, destino)
        self.repo.guardar_traduccion_cache(origen, destino, datos.texto, traducido)

        return TraduccionTextoResponse(
            texto_original=datos.texto,
            texto_traducido=traducido,
            idioma_origen=origen,
            idioma_destino=destino,
            traducido_por_ia=True,
            desde_cache=False,
        )

    def convertir_moneda(self, datos: ConversionMonedaCreate) -> ConversionMonedaResponse:
        # datos ya validó códigos de divisa y monto > 0 en el dominio (Pydantic)
        origen = datos.moneda_origen.upper()
        destino = datos.moneda_destino.upper()

        if origen not in MONEDAS_SOPORTADAS or destino not in MONEDAS_SOPORTADAS:
            raise DivisaNoSoportadaError(
                f"El código de moneda '{origen}' o '{destino}' no es válido o no cuenta con tasa de cambio disponible."
            )

        if origen == destino:
            return ConversionMonedaResponse(
                moneda_origen=origen,
                moneda_destino=destino,
                monto_origen=round(datos.monto, 2),
                monto_convertido=round(datos.monto, 2),
                tasa_aplicada=1.0,
                fecha_actualizacion_tasa=timestamp_actual_iso(),
                usando_tasa_respaldo=False,
                advertencia=None,
            )

        tasa_obj = self.repo.obtener_tasa(origen, destino)
        if not tasa_obj:
            raise DivisaNoSoportadaError(
                f"No existe tasa de cambio configurada entre '{origen}' y '{destino}'."
            )

        # Regla de resiliencia: si falla el proveedor externo, usar última tasa válida guardada
        if self.repo.proveedor_tasas_caido():
            respaldo = self.repo.obtener_ultima_tasa_valida(origen, destino)
            if not respaldo:
                raise DivisaNoSoportadaError(
                    "Proveedor externo no disponible y sin tasa de respaldo registrada."
                )
            return ConversionMonedaResponse(
                moneda_origen=origen,
                moneda_destino=destino,
                monto_origen=round(datos.monto, 2),
                monto_convertido=respaldo.convertir_monto(datos.monto),
                tasa_aplicada=round(respaldo.tasa, 2),
                fecha_actualizacion_tasa=respaldo.actualizada_en,
                usando_tasa_respaldo=True,
                advertencia=(
                    f"Proveedor externo de tasas no disponible; se utilizó la última tasa "
                    f"válida registrada ({respaldo.actualizada_en})."
                ),
            )

        return ConversionMonedaResponse(
            moneda_origen=origen,
            moneda_destino=destino,
            monto_origen=round(datos.monto, 2),
            monto_convertido=tasa_obj.convertir_monto(datos.monto),
            tasa_aplicada=round(tasa_obj.tasa, 2),
            fecha_actualizacion_tasa=tasa_obj.actualizada_en,
            usando_tasa_respaldo=False,
            advertencia=None,
        )

    def obtener_lugar(
        self, id_lugar: str, lang: str = "es", currency: str = "COP"
    ) -> LugarTraducidoResponse:
        lang_limpio = lang.strip().lower()
        currency_limpio = currency.strip().upper()

        if lang_limpio not in IDIOMAS_SOPORTADOS:
            raise ValueError(f"Idioma '{lang}' no soportado")

        if currency_limpio not in MONEDAS_SOPORTADAS:
            raise DivisaNoSoportadaError(
                f"El código de moneda '{currency}' no es válido o no cuenta con tasa de cambio disponible."
            )

        lugar = self.repo.obtener_lugar_por_id(id_lugar)
        if not lugar:
            raise LugarNoEncontradoError(f"Lugar turístico '{id_lugar}' no encontrado")

        if not lugar.requiere_traduccion(lang_limpio):
            descripcion_mostrada = lugar.descripcion_original
            traducido_por_ia = False
            desde_cache = False
        else:
            cache = self.repo.obtener_traduccion_cache(
                lugar.idioma_original, lang_limpio, lugar.descripcion_original
            )
            if cache is not None:
                descripcion_mostrada = cache
                traducido_por_ia = True
                desde_cache = True
            else:
                descripcion_mostrada = self._traducir_con_proveedor(
                    lugar.descripcion_original, lugar.idioma_original, lang_limpio
                )
                self.repo.guardar_traduccion_cache(
                    lugar.idioma_original,
                    lang_limpio,
                    lugar.descripcion_original,
                    descripcion_mostrada,
                )
                traducido_por_ia = True
                desde_cache = False

        conversion = self.convertir_moneda(
            ConversionMonedaCreate(
                moneda_origen=lugar.moneda_original,
                moneda_destino=currency_limpio,
                monto=lugar.precio_original,
            )
        )

        return LugarTraducidoResponse(
            id_lugar=lugar.id_lugar,
            nombre=lugar.nombre,
            idioma_original=lugar.idioma_original,
            idioma_mostrado=lang_limpio,
            traduccion={
                "descripcion": descripcion_mostrada,
                "traducido_por_ia": traducido_por_ia,
                "desde_cache": desde_cache,
            },
            precios={
                "moneda_original": lugar.moneda_original,
                "monto_original": round(lugar.precio_original, 2),
                "moneda_convertida": conversion.moneda_destino,
                "monto_convertido": conversion.monto_convertido,
                "tasa_cambio": conversion.tasa_aplicada,
                "fecha_tasa_cambio": conversion.fecha_actualizacion_tasa,
                "usando_tasa_respaldo": conversion.usando_tasa_respaldo,
                "advertencia": conversion.advertencia,
            },
        )

    def configurar_fallo_tasas(self, fallar: bool) -> dict:
        self.repo.configurar_fallo_proveedor_tasas(fallar)
        return {"simular_caida_proveedor_tasas": self.repo.proveedor_tasas_caido()}