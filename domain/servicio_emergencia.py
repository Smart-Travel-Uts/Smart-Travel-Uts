# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from enum import Enum
import math
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TipoServicio(str, Enum):
    HOSPITAL = "HOSPITAL"
    COMISARIA = "COMISARIA"
    FARMACIA = "FARMACIA"
    CAJERO = "CAJERO"
    CONSULADO = "CONSULADO"

    @classmethod
    def valores_permitidos(cls) -> List[str]:
        return [item.value for item in cls]


# ── Schema de ENTRADA (lo que recibe la API del cliente) ──────
class ConsultaServiciosCercanosQuery(BaseModel):
    latitud: float = Field(..., description="Latitud de referencia (-90 a 90)")
    longitud: float = Field(..., description="Longitud de referencia (-180 a 180)")
    radio_km: float = Field(
        default=5.0,
        description="Radio de búsqueda en kilómetros (mayor a 0 y máximo 50)",
    )
    tipo_servicio: Optional[str] = Field(
        default=None,
        description="Categoría opcional: HOSPITAL, COMISARIA, FARMACIA, CAJERO, CONSULADO",
    )

    # ── REGLA DE NEGOCIO: latitud entre -90 y 90 ────────────
    @field_validator("latitud")
    @classmethod
    def validar_latitud(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v) or not (-90.0 <= v <= 90.0):
            raise ValueError("La latitud debe estar comprendida entre -90 y 90.")
        return round(float(v), 6)

    # ── REGLA DE NEGOCIO: longitud entre -180 y 180 ──────────
    @field_validator("longitud")
    @classmethod
    def validar_longitud(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v) or not (-180.0 <= v <= 180.0):
            raise ValueError("La longitud debe estar comprendida entre -180 y 180.")
        return round(float(v), 6)

    # ── REGLA DE NEGOCIO: radio_km > 0 y <= 50 km ────────────
    @field_validator("radio_km")
    @classmethod
    def validar_radio_km(cls, v: float) -> float:
        if math.isnan(v) or math.isinf(v) or v <= 0 or v > 50.0:
            raise ValueError(
                "El radio_km debe ser mayor a 0 y menor o igual a 50 km."
            )
        return round(float(v), 2)

    # ── REGLA DE NEGOCIO: categoría del catálogo maestro ─────
    @field_validator("tipo_servicio")
    @classmethod
    def validar_tipo_servicio(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        normalizado = v.strip().upper()
        permitidos = TipoServicio.valores_permitidos()
        if normalizado not in permitidos:
            raise ValueError(
                f"Tipo de servicio '{v}' no válido. Categorías permitidas: {', '.join(permitidos)}."
            )
        return normalizado


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class CoordenadasGeoJSON(BaseModel):
    type: str = "Point"
    coordinates: List[float] = Field(
        ..., min_length=2, max_length=2, description="[longitud, latitud]"
    )


class UbicacionReferencia(BaseModel):
    latitud: float
    longitud: float


class ServicioCercanoResponse(BaseModel):
    id_servicio: str
    nombre: str
    tipo_servicio: TipoServicio
    direccion: str
    telefono_emergencia: str
    atencion_24h: bool
    distancia_km: float
    tiempo_estimado_min: int
    coordenadas: CoordenadasGeoJSON

    model_config = ConfigDict(from_attributes=True)


class DatosServiciosCercanos(BaseModel):
    ubicacion_referencia: UbicacionReferencia
    radio_km: float
    total_resultados: int
    servicios: List[ServicioCercanoResponse]


class RespuestaServiciosCercanos(BaseModel):
    message: str
    data: DatosServiciosCercanos
    success: bool = True


class ErrorGeolocalizacionData(BaseModel):
    errores: List[str]


class RespuestaErrorGeolocalizacion(BaseModel):
    message: str
    data: ErrorGeolocalizacionData
    success: bool = False


# ── Modelo interno del dominio (la "entidad real") ────────────
class ServicioEmergencia:
    def __init__(
        self,
        id_servicio: str,
        nombre: str,
        tipo_servicio: TipoServicio | str,
        direccion: str,
        telefono_emergencia: str,
        atencion_24h: bool,
        latitud: float,
        longitud: float,
        activo: bool = True,
        velocidad_promedio_kmh: float = 25.0,
    ):
        self.id_servicio = id_servicio
        self.nombre = nombre
        self.tipo_servicio = (
            tipo_servicio
            if isinstance(tipo_servicio, TipoServicio)
            else TipoServicio(tipo_servicio.strip().upper())
        )
        self.direccion = direccion
        self.telefono_emergencia = telefono_emergencia
        self.atencion_24h = bool(atencion_24h)
        self.latitud = float(latitud)
        self.longitud = float(longitud)
        self.activo = bool(activo)
        self.velocidad_promedio_kmh = float(velocidad_promedio_kmh)

    # REGLA DE NEGOCIO: calcular distancia en km (fórmula de Haversine)
    def calcular_distancia_km(self, lat_origen: float, lon_origen: float) -> float:
        radio_tierra_km = 6371.0
        phi_1 = math.radians(lat_origen)
        phi_2 = math.radians(self.latitud)
        delta_phi = math.radians(self.latitud - lat_origen)
        delta_lambda = math.radians(self.longitud - lon_origen)

        a = (
            math.sin(delta_phi / 2.0) ** 2
            + math.cos(phi_1) * math.cos(phi_2) * math.sin(delta_lambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return round(radio_tierra_km * c, 1)

    # REGLA DE NEGOCIO: estimar tiempo de llegada en minutos (mínimo 1 min)
    def calcular_tiempo_estimado_min(self, distancia_km: float) -> int:
        if distancia_km <= 0:
            return 1
        minutos = math.ceil((distancia_km / self.velocidad_promedio_kmh) * 60.0)
        return max(1, minutos)

    # REGLA DE NEGOCIO: verificar si está activo y dentro del radio y filtro
    def aplica_a_busqueda(
        self,
        lat_origen: float,
        lon_origen: float,
        radio_km: float,
        tipo_servicio: Optional[str] = None,
    ) -> tuple[bool, float]:
        distancia = self.calcular_distancia_km(lat_origen, lon_origen)
        if not self.activo:
            return False, distancia
        if distancia > radio_km:
            return False, distancia
        if tipo_servicio and self.tipo_servicio.value != tipo_servicio.strip().upper():
            return False, distancia
        return True, distancia

    def to_geojson(self) -> dict:
        # En GeoJSON el orden estándar es [longitud, latitud]
        return {
            "type": "Point",
            "coordinates": [self.longitud, self.latitud],
        }

    def to_response(self, lat_origen: float, lon_origen: float) -> dict:
        distancia = self.calcular_distancia_km(lat_origen, lon_origen)
        return {
            "id_servicio": self.id_servicio,
            "nombre": self.nombre,
            "tipo_servicio": self.tipo_servicio.value,
            "direccion": self.direccion,
            "telefono_emergencia": self.telefono_emergencia,
            "atencion_24h": self.atencion_24h,
            "distancia_km": distancia,
            "tiempo_estimado_min": self.calcular_tiempo_estimado_min(distancia),
            "coordenadas": self.to_geojson(),
        }