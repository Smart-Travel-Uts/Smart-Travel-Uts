# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TipoEntidadResena(str, Enum):
    POI = "POI"
    VUELO = "VUELO"
    RUTA_TRANSPORTE = "RUTA_TRANSPORTE"
    DESTINO = "DESTINO"


class EstadoResena(str, Enum):
    PUBLICADO = "PUBLICADO"
    OCULTO = "OCULTO"


# ── Schema de ENTRADA (lo que recibe la API del cliente) ──────
class ResenaCreate(BaseModel):
    id_entidad:   str               = Field(..., min_length=1, description="ID de la entidad valorada")
    tipo_entidad: TipoEntidadResena = Field(..., description="Tipo de entidad: POI, VUELO, RUTA_TRANSPORTE, DESTINO")
    puntuacion:   int               = Field(..., ge=1, le=5, description="Calificación entera de 1 a 5")
    comentario:   str               = Field(..., min_length=10, max_length=1000, description="Comentario de 10 a 1000 caracteres")
    etiquetas:    List[str]         = Field(default_factory=list, description="Etiquetas descriptivas opcionales")

    # ── REGLA DE NEGOCIO: puntuación debe ser entero estricto (no bool)
    @field_validator("puntuacion", mode="before")
    @classmethod
    def puntuacion_entera_valida(cls, v):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("La puntuación debe ser un número entero entre 1 y 5")
        return v

    # ── REGLA DE NEGOCIO: comentario limpio y sin espacios vacíos
    @field_validator("comentario")
    @classmethod
    def comentario_valido(cls, v: str):
        limpio = v.strip()
        if len(limpio) < 10:
            raise ValueError("El comentario debe tener al menos 10 caracteres")
        return limpio

    # ── REGLA DE NEGOCIO: normalizar etiquetas sin vacíos ────
    @field_validator("etiquetas")
    @classmethod
    def etiquetas_validas(cls, v: List[str]):
        return [tag.strip() for tag in v if tag and tag.strip()]


class ResenaUpdate(BaseModel):
    puntuacion: Optional[int]       = Field(None, ge=1, le=5)
    comentario: Optional[str]       = Field(None, min_length=10, max_length=1000)
    etiquetas:  Optional[List[str]] = None

    @field_validator("puntuacion", mode="before")
    @classmethod
    def puntuacion_entera_valida(cls, v):
        if v is None:
            return v
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("La puntuación debe ser un número entero entre 1 y 5")
        return v

    @field_validator("comentario")
    @classmethod
    def comentario_valido(cls, v: Optional[str]):
        if v is None:
            return v
        limpio = v.strip()
        if len(limpio) < 10:
            raise ValueError("El comentario debe tener al menos 10 caracteres")
        return limpio


# ── Schema de SALIDA (lo que devuelve la API al cliente) ──────
class AutorResponse(BaseModel):
    id_usuario: str
    nombre:     str


class ResenaResponse(BaseModel):
    id_resena:         str
    id_entidad:        str
    tipo_entidad:      TipoEntidadResena
    autor:             AutorResponse
    puntuacion:        int
    comentario:        str
    etiquetas:         List[str]
    fecha_publicacion: str
    estado:            EstadoResena
    publicada:         bool  # calculado: estado == PUBLICADO

    model_config = ConfigDict(from_attributes=True)


class ResumenEntidadResponse(BaseModel):
    id_entidad:            str
    promedio_calificacion: float
    total_resenas:         int
    desglose_estrellas:    Dict[str, int]


# ── Modelo interno del dominio (la "entidad real") ────────────
class Resena:
    def __init__(
        self,
        id_resena: str,
        id_entidad: str,
        tipo_entidad: TipoEntidadResena,
        id_usuario: str,
        nombre_usuario: str,
        puntuacion: int,
        comentario: str,
        etiquetas: Optional[List[str]] = None,
        fecha_publicacion: Optional[str] = None,
        estado: EstadoResena = EstadoResena.PUBLICADO,
    ):
        self.id_resena         = id_resena
        self.id_entidad        = id_entidad
        self.tipo_entidad      = TipoEntidadResena(tipo_entidad)
        self.id_usuario        = id_usuario
        self.nombre_usuario    = nombre_usuario
        self.puntuacion        = puntuacion
        self.comentario        = comentario
        self.etiquetas         = etiquetas or []
        self.fecha_publicacion = fecha_publicacion or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.estado            = EstadoResena(estado)

    # REGLA DE NEGOCIO: ¿pertenece la reseña a este usuario?
    def es_autor(self, id_usuario: str) -> bool:
        return self.id_usuario == id_usuario

    # REGLA DE NEGOCIO: ¿puede eliminarse por el solicitante?
    def puede_eliminar(self, id_usuario: str, es_admin: bool = False) -> bool:
        return es_admin or self.es_autor(id_usuario)

    # REGLA DE NEGOCIO: ¿está visible públicamente?
    def esta_publicada(self) -> bool:
        return self.estado == EstadoResena.PUBLICADO

    def to_response(self) -> dict:
        return {
            "id_resena":         self.id_resena,
            "id_entidad":        self.id_entidad,
            "tipo_entidad":      self.tipo_entidad.value,
            "autor": {
                "id_usuario": self.id_usuario,
                "nombre":     self.nombre_usuario,
            },
            "puntuacion":        self.puntuacion,
            "comentario":        self.comentario,
            "etiquetas":         list(self.etiquetas),
            "fecha_publicacion": self.fecha_publicacion,
            "estado":            self.estado.value,
            "publicada":         self.esta_publicada(),
        }