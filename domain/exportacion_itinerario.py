# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, field_validator


# ── Excepciones de dominio ────────────────────────────────────
class ItinerarioNoEncontradoError(Exception):
    """Se lanza cuando el itinerario solicitado no existe."""


class AccesoItinerarioDenegadoError(Exception):
    """Se lanza cuando el usuario no tiene permisos sobre el itinerario."""


# ── Schema de ENTRADA (parámetros/filtros de exportación) ────
class ExportacionItinerarioRequest(BaseModel):
    id_itinerario: str = Field(..., min_length=3, description="Identificador del itinerario")
    formato:       str = Field(default="json", description="Formato solicitado: json, ics, pdf o offline")

    # ── REGLA DE NEGOCIO: normalizar y validar formato ──────
    @field_validator("id_itinerario")
    @classmethod
    def id_itinerario_valido(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("El identificador del itinerario no puede estar vacío")
        return limpio

    @field_validator("formato")
    @classmethod
    def formato_valido(cls, v: str) -> str:
        fmt = v.strip().lower()
        permitidos = {"json", "ics", "pdf", "offline"}
        if fmt not in permitidos:
            raise ValueError(f"Formato no soportado '{v}'. Use: {', '.join(sorted(permitidos))}")
        return fmt


# ── Schema de SALIDA (contratos de respuesta al cliente) ────
class ExportacionICalResponse(BaseModel):
    id_itinerario:          str
    titulo:                 str
    url_sincronizacion:     str
    formato:                str = "text/calendar"
    total_eventos_exportados: int
    fecha_generacion:       str

    class Config:
        from_attributes = True


class OfflineBundleResponse(BaseModel):
    id_itinerario:          str
    titulo:                 str
    zona_horaria:           str
    version_bundle:         str
    generado_en:            str
    modo_offline_soportado: list[str]
    sincronizacion_diferida: bool
    total_actividades:      int
    actividades:            list[dict]
    vales_y_reservas:       list[dict]

    class Config:
        from_attributes = True


# ── Modelo interno de actividad dentro del dominio ────────────
class ActividadItinerario:
    def __init__(
        self,
        id_actividad: str,
        titulo: str,
        descripcion: str,
        ubicacion: str,
        inicio_utc: datetime,
        fin_utc: datetime,
        alerta_minutos_antes: int = 120,
        dia_numero: int = 1,
        vale_reserva: Optional[str] = None,
    ):
        self.id_actividad         = id_actividad
        self.titulo               = titulo.strip()
        self.descripcion          = descripcion.strip()
        self.ubicacion            = ubicacion.strip()
        self.inicio_utc           = inicio_utc
        self.fin_utc              = fin_utc
        self.alerta_minutos_antes = max(0, alerta_minutos_antes)
        self.dia_numero           = max(1, dia_numero)
        self.vale_reserva         = vale_reserva

    # REGLA DE NEGOCIO: rango horario válido
    def tiene_rango_valido(self) -> bool:
        return self.fin_utc > self.inicio_utc

    def to_dict(self) -> dict:
        return {
            "id_actividad": self.id_actividad,
            "dia_numero":   self.dia_numero,
            "titulo":       self.titulo,
            "descripcion":  self.descripcion,
            "ubicacion":    self.ubicacion,
            "inicio_utc":   self.inicio_utc.isoformat(),
            "fin_utc":      self.fin_utc.isoformat(),
            "vale_reserva": self.vale_reserva,
        }


# ── Modelo interno del dominio (la "entidad real") ────────────
class Itinerario:
    def __init__(
        self,
        id_itinerario: str,
        titulo: str,
        propietario_id: str,
        es_publico_o_compartido: bool = False,
        zona_horaria: str = "America/Bogota",
        actividades: Optional[list[ActividadItinerario]] = None,
    ):
        self.id_itinerario          = id_itinerario
        self.titulo                 = titulo.strip()
        self.propietario_id         = propietario_id.strip()
        self.es_publico_o_compartido = es_publico_o_compartido
        self.zona_horaria           = zona_horaria.strip() or "America/Bogota"
        self.actividades            = actividades or []

    # REGLA DE NEGOCIO: control de acceso para exportación/offline
    def puede_exportar(self, id_usuario: str) -> bool:
        usuario_limpio = id_usuario.strip()
        return self.propietario_id == usuario_limpio or self.es_publico_o_compartido

    # REGLA DE NEGOCIO: requiere al menos 1 actividad programada
    def tiene_actividades_programadas(self) -> bool:
        return len(self.actividades) > 0

    def to_response(self) -> dict:
        ahora_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "id_itinerario":          self.id_itinerario,
            "titulo":                 self.titulo,
            "zona_horaria":           self.zona_horaria,
            "total_actividades":      len(self.actividades),
            "tiene_actividades":      self.tiene_actividades_programadas(),
            "generado_en":            ahora_iso,
        }