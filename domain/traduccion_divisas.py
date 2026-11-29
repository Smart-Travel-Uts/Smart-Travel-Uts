# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


MONEDAS_SOPORTADAS = {"USD", "EUR", "COP", "MXN", "GBP", "CAD"}
IDIOMAS_SOPORTADOS = {"es", "en", "fr", "pt", "de", "it"}


# ── Excepciones de dominio ────────────────────────────────────
class LugarNoEncontradoError(Exception):
    """Se lanza cuando el lugar turístico solicitado no existe."""


class DivisaNoSoportadaError(Exception):
    """Se lanza cuando una moneda no es válida o no tiene tasa disponible."""


# ── Schemas de ENTRADA (lo que recibe la API del cliente) ──────
class ConversionMonedaCreate(BaseModel):
    moneda_origen:  str   = Field(..., min_length=3, max_length=3, description="Divisa origen ISO")
    moneda_destino: str   = Field(..., min_length=3, max_length=3, description="Divisa destino ISO")
    monto:          float = Field(..., gt=0, description="Monto mayor a 0")

    # ── REGLA DE NEGOCIO: códigos de divisa válidos ──────────
    @field_validator("moneda_origen", "moneda_destino")
    @classmethod
    def divisa_valida(cls, v: str) -> str:
        codigo = v.strip().upper()
        if codigo not in MONEDAS_SOPORTADAS:
            raise ValueError(
                f"El código de moneda '{v}' no es válido o no cuenta con tasa de cambio disponible."
            )
        return codigo

    # ── REGLA DE NEGOCIO: monto con dos decimales máximo ────
    @field_validator("monto")
    @classmethod
    def monto_valido(cls, v: float) -> float:
        return round(v, 2)


class TraduccionTextoCreate(BaseModel):
    texto:          str           = Field(..., min_length=1, description="Texto a traducir")
    idioma_destino: str           = Field(default="es", min_length=2, max_length=5, description="Idioma destino")
    idioma_origen:  Optional[str] = Field(default=None, description="Idioma origen opcional")

    # ── REGLA DE NEGOCIO: idiomas soportados ────────────────
    @field_validator("idioma_destino")
    @classmethod
    def idioma_destino_valido(cls, v: str) -> str:
        lang = v.strip().lower()
        if lang not in IDIOMAS_SOPORTADOS:
            raise ValueError(f"Idioma destino '{v}' no soportado")
        return lang

    @field_validator("idioma_origen")
    @classmethod
    def idioma_origen_valido(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        lang = v.strip().lower()
        if lang not in IDIOMAS_SOPORTADOS:
            raise ValueError(f"Idioma origen '{v}' no soportado")
        return lang


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ──────
class ConversionMonedaResponse(BaseModel):
    moneda_origen:            str
    moneda_destino:           str
    monto_origen:             float
    monto_convertido:         float
    tasa_aplicada:            float
    fecha_actualizacion_tasa: str
    usando_tasa_respaldo:     bool = False
    advertencia:              Optional[str] = None

    class Config:
        from_attributes = True


class TraduccionTextoResponse(BaseModel):
    texto_original:  str
    texto_traducido: str
    idioma_origen:   str
    idioma_destino:  str
    traducido_por_ia: bool
    desde_cache:     bool

    class Config:
        from_attributes = True


class LugarTraducidoResponse(BaseModel):
    id_lugar:        str
    nombre:          str
    idioma_original: str
    idioma_mostrado: str
    traduccion:      dict
    precios:         dict

    class Config:
        from_attributes = True


# ── Modelos internos del dominio (las "entidades reales") ────
class TasaCambio:
    def __init__(
        self,
        moneda_origen: str,
        moneda_destino: str,
        tasa: float,
        actualizada_en: str,
    ):
        self.moneda_origen  = moneda_origen.upper()
        self.moneda_destino = moneda_destino.upper()
        self.tasa           = float(tasa)
        self.actualizada_en = actualizada_en

    # REGLA DE NEGOCIO: conversión con redondeo a 2 decimales
    def convertir_monto(self, monto: float) -> float:
        if monto <= 0:
            raise ValueError("El monto a convertir debe ser mayor a 0")
        if self.moneda_origen == self.moneda_destino:
            return round(monto, 2)
        return round(monto * self.tasa, 2)

    def to_response(self) -> dict:
        return {
            "moneda_origen":  self.moneda_origen,
            "moneda_destino": self.moneda_destino,
            "tasa":           round(self.tasa, 4),
            "actualizada_en": self.actualizada_en,
        }


class LugarTuristico:
    def __init__(
        self,
        id_lugar: str,
        nombre: str,
        idioma_original: str,
        descripcion_original: str,
        moneda_original: str,
        precio_original: float,
    ):
        self.id_lugar             = id_lugar
        self.nombre               = nombre
        self.idioma_original      = idioma_original.lower()
        self.descripcion_original = descripcion_original
        self.moneda_original      = moneda_original.upper()
        self.precio_original      = round(float(precio_original), 2)

    # REGLA DE NEGOCIO: evitar llamada a traducción si ya está en el idioma solicitado
    def requiere_traduccion(self, idioma_destino: str) -> bool:
        return self.idioma_original != idioma_destino.strip().lower()

    # REGLA DE NEGOCIO: verificar si el precio ya está en la divisa solicitada
    def misma_moneda(self, moneda_destino: str) -> bool:
        return self.moneda_original == moneda_destino.strip().upper()

    def to_response(self) -> dict:
        return {
            "id_lugar":             self.id_lugar,
            "nombre":               self.nombre,
            "idioma_original":      self.idioma_original,
            "descripcion_original": self.descripcion_original,
            "moneda_original":      self.moneda_original,
            "precio_original":      self.precio_original,
            "consultado_en":        timestamp_actual_iso(),
        }


def timestamp_actual_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")