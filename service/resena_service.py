# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import math
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional
from domain.resena import (
    ResenaCreate,
    ResenaResponse,
    ResenaUpdate,
    ResumenEntidadResponse,
    TipoEntidadResena,
)
from repository.resena_repository import ResenaRepository


class ResenaDuplicadaError(Exception):
    def __init__(self, id_entidad: str):
        self.id_entidad = id_entidad
        super().__init__(
            f"El usuario ya ha publicado una reseña para esta entidad ({id_entidad}). "
            "Puede actualizar su reseña existente mediante PUT."
        )


class ResenaNoEncontradaError(Exception):
    pass


class PermisoResenaError(Exception):
    pass


class ContenidoNoPermitidoError(Exception):
    pass


class ServicioResenasNoDisponibleError(Exception):
    def __init__(self):
        super().__init__("Servicio de reseñas temporalmente no disponible")


class ResenaService:

    PALABRAS_PROHIBIDAS = {
        "spam",
        "idiota",
        "estupido",
        "estúpido",
        "basura",
        "fraude",
    }

    def __init__(self, repo: ResenaRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    # ── Helpers internos de dominio/flujo ────────────────────

    def _sanitizar_y_moderar(self, texto: str) -> str:
        # Sanitización básica anti-XSS removiendo etiquetas HTML/scripts
        limpio = re.sub(r"<[^>]*?>", "", texto).strip()
        minuscula = limpio.lower()
        for palabra in self.PALABRAS_PROHIBIDAS:
            if re.search(rf"\b{re.escape(palabra)}\b", minuscula):
                raise ContenidoNoPermitidoError(
                    "El contenido contiene lenguaje ofensivo o no permitido"
                )
        return limpio

    def _calcular_resumen(self, id_entidad: str, resenas: list) -> ResumenEntidadResponse:
        desglose: Dict[str, int] = {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
        suma = 0
        for r in resenas:
            clave = str(r.puntuacion)
            desglose[clave] = desglose.get(clave, 0) + 1
            suma += r.puntuacion

        total = len(resenas)
        promedio = round(suma / total, 1) if total > 0 else 0.0
        return ResumenEntidadResponse(
            id_entidad=id_entidad,
            promedio_calificacion=promedio,
            total_resenas=total,
            desglose_estrellas=desglose,
        )

    # ── Operaciones del servicio ──────────────────────────────

    def crear(
        self,
        datos: ResenaCreate,
        id_usuario: str,
        nombre_usuario: str,
    ) -> ResenaResponse:
        try:
            comentario_limpio = self._sanitizar_y_moderar(datos.comentario)
            if len(comentario_limpio) < 10:
                raise ValueError("El comentario debe tener al menos 10 caracteres")

            etiquetas_limpias = [
                self._sanitizar_y_moderar(tag)
                for tag in datos.etiquetas
                if tag and tag.strip()
            ]

            # Regla de unicidad: máximo una reseña por (id_usuario, id_entidad, tipo_entidad)
            existente = self.repo.obtener_por_usuario_y_entidad(
                id_usuario=id_usuario,
                id_entidad=datos.id_entidad,
                tipo_entidad=datos.tipo_entidad,
            )
            if existente:
                raise ResenaDuplicadaError(datos.id_entidad)

            creada = self.repo.crear(
                id_entidad=datos.id_entidad,
                tipo_entidad=datos.tipo_entidad,
                id_usuario=id_usuario,
                nombre_usuario=nombre_usuario,
                puntuacion=datos.puntuacion,
                comentario=comentario_limpio,
                etiquetas=etiquetas_limpias,
            )
            return ResenaResponse(**creada.to_response())
        except (
            ResenaDuplicadaError,
            ContenidoNoPermitidoError,
            ValueError,
            ServicioResenasNoDisponibleError,
        ):
            raise
        except Exception as exc:
            raise ServicioResenasNoDisponibleError() from exc

    def listar_por_entidad(
        self,
        id_entidad: str,
        tipo_entidad: TipoEntidadResena,
        page: int = 1,
        limit: int = 10,
        orden: str = "recientes",
    ) -> dict:
        try:
            filtradas = self.repo.obtener_por_entidad(
                id_entidad=id_entidad,
                tipo_entidad=tipo_entidad,
            )
            resumen = self._calcular_resumen(id_entidad, filtradas)

            if orden == "mayor_puntuacion":
                ordenadas = sorted(filtradas, key=lambda r: r.puntuacion, reverse=True)
            elif orden == "menor_puntuacion":
                ordenadas = sorted(filtradas, key=lambda r: r.puntuacion)
            else:
                ordenadas = list(reversed(filtradas))

            total = len(ordenadas)
            total_pages = math.ceil(total / limit) if total > 0 else 1
            inicio = (page - 1) * limit
            fin = inicio + limit
            pagina = [ResenaResponse(**r.to_response()) for r in ordenadas[inicio:fin]]

            return {
                "resumen_entidad": resumen.model_dump(),
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total_pages": total_pages,
                    "total_records": total,
                },
                "resenas": [item.model_dump() for item in pagina],
            }
        except ServicioResenasNoDisponibleError:
            raise
        except Exception as exc:
            raise ServicioResenasNoDisponibleError() from exc

    def obtener(self, id_resena: str) -> ResenaResponse:
        try:
            r = self.repo.obtener_por_id(id_resena)
            if not r:
                raise ResenaNoEncontradaError(f"Reseña '{id_resena}' no encontrada")
            return ResenaResponse(**r.to_response())
        except (ResenaNoEncontradaError, ServicioResenasNoDisponibleError):
            raise
        except Exception as exc:
            raise ServicioResenasNoDisponibleError() from exc

    def actualizar(
        self,
        id_resena: str,
        datos: ResenaUpdate,
        id_usuario: str,
    ) -> ResenaResponse:
        try:
            actual = self.repo.obtener_por_id(id_resena)
            if not actual:
                raise ResenaNoEncontradaError(f"Reseña '{id_resena}' no encontrada")
            if not actual.es_autor(id_usuario):
                raise PermisoResenaError("Solo el autor puede actualizar esta reseña")

            nueva_puntuacion = (
                datos.puntuacion if datos.puntuacion is not None else actual.puntuacion
            )
            nuevo_comentario = (
                self._sanitizar_y_moderar(datos.comentario)
                if datos.comentario is not None
                else actual.comentario
            )
            if len(nuevo_comentario) < 10:
                raise ValueError("El comentario debe tener al menos 10 caracteres")

            nuevas_etiquetas: Optional[List[str]] = (
                [
                    self._sanitizar_y_moderar(tag)
                    for tag in datos.etiquetas
                    if tag and tag.strip()
                ]
                if datos.etiquetas is not None
                else list(actual.etiquetas)
            )
            fecha_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

            actualizada = self.repo.actualizar(
                id_resena=id_resena,
                puntuacion=nueva_puntuacion,
                comentario=nuevo_comentario,
                etiquetas=nuevas_etiquetas or [],
                fecha_publicacion=fecha_utc,
            )
            if not actualizada:
                raise ResenaNoEncontradaError(f"Reseña '{id_resena}' no encontrada")
            return ResenaResponse(**actualizada.to_response())
        except (
            ResenaNoEncontradaError,
            PermisoResenaError,
            ContenidoNoPermitidoError,
            ValueError,
            ServicioResenasNoDisponibleError,
        ):
            raise
        except Exception as exc:
            raise ServicioResenasNoDisponibleError() from exc

    def eliminar(
        self,
        id_resena: str,
        id_usuario: str,
        es_admin: bool = False,
    ) -> dict:
        try:
            actual = self.repo.obtener_por_id(id_resena)
            if not actual:
                raise ResenaNoEncontradaError(f"Reseña '{id_resena}' no encontrada")
            if not actual.puede_eliminar(id_usuario, es_admin=es_admin):
                raise PermisoResenaError(
                    "Solo el autor o un administrador puede eliminar esta reseña"
                )

            ok = self.repo.eliminar(id_resena)
            if not ok:
                raise ResenaNoEncontradaError(f"Reseña '{id_resena}' no encontrada")
            return {"id_resena": id_resena, "eliminada": True}
        except (
            ResenaNoEncontradaError,
            PermisoResenaError,
            ServicioResenasNoDisponibleError,
        ):
            raise
        except Exception as exc:
            raise ServicioResenasNoDisponibleError() from exc