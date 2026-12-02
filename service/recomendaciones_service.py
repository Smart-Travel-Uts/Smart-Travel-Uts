# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

import logging
from domain.recomendaciones import (
    FeedbackCreate,
    FeedbackResponse,
    ItemRecomendacionResponse,
    MotorIANoDisponibleError,
    RecomendacionesUsuarioResponse,
    UsuarioNoEncontradoError,
)
from repository.recomendaciones_repo import RecomendacionesRepository

logger = logging.getLogger(__name__)


class RecomendacionesService:

    def __init__(self, repo: RecomendacionesRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def obtener_personalizadas(self, id_usuario: str) -> RecomendacionesUsuarioResponse:
        # Regla: verificar que el motor de IA esté disponible (503)
        if not self.repo.motor_esta_disponible():
            logger.warning("Motor de recomendaciones IA fuera de servicio para '%s'.", id_usuario)
            raise MotorIANoDisponibleError()

        limpio_id = (id_usuario or "").strip().upper()
        if not limpio_id:
            raise ValueError("El parámetro id_usuario es obligatorio.")

        # Regla: verificar que el perfil exista en el sistema de analítica (404)
        usuario = self.repo.obtener_usuario_por_id(limpio_id)
        if not usuario:
            raise UsuarioNoEncontradoError(limpio_id)

        items = self.repo.obtener_items()

        # Regla: si el usuario es nuevo y no tiene historial, usar fallback de populares
        if usuario.requiere_fallback():
            candidatos = [i for i in items if i.es_popular] or items
            recomendaciones = [
                ItemRecomendacionResponse(
                    **i.to_response(ajuste_usuario=usuario.ajustes_item.get(i.id_item, 0.0))
                )
                for i in candidatos
            ]
        else:
            recomendaciones = [
                ItemRecomendacionResponse(
                    **i.to_response(ajuste_usuario=usuario.ajustes_item.get(i.id_item, 0.0))
                )
                for i in items
            ]

        recomendaciones.sort(key=lambda r: r.porcentaje_afinidad, reverse=True)

        return RecomendacionesUsuarioResponse(
            id_usuario=usuario.id_usuario,
            modelo_version=self.repo.obtener_version_modelo(),
            recomendaciones=recomendaciones,
        )

    def registrar_feedback(self, datos: FeedbackCreate) -> FeedbackResponse:
        # Regla: verificar que el motor de IA esté disponible
        if not self.repo.motor_esta_disponible():
            raise MotorIANoDisponibleError()

        # Regla: verificar que el usuario y el ítem existan
        usuario = self.repo.obtener_usuario_por_id(datos.id_usuario)
        if not usuario:
            raise UsuarioNoEncontradoError(datos.id_usuario)

        item = self.repo.obtener_item_por_id(datos.id_item)
        if not item:
            raise ValueError(f"El ítem '{datos.id_item}' no existe en el catálogo.")

        usuario.registrar_interaccion(
            id_item=item.id_item,
            tipo_interaccion=datos.tipo_interaccion,
            util=datos.util,
        )

        feedback = self.repo.crear_feedback(
            id_usuario=usuario.id_usuario,
            id_item=item.id_item,
            tipo_interaccion=datos.tipo_interaccion,
            util=datos.util,
        )
        return FeedbackResponse(**feedback.to_response())

    def configurar_motor_ia(self, disponible: bool) -> dict:
        estado = self.repo.configurar_motor_ia(disponible)
        return {
            "disponible": estado,
            "mensaje": (
                "Motor de recomendaciones IA habilitado"
                if estado
                else "Motor de recomendaciones IA marcado como fuera de servicio"
            ),
        }

    def listar_feedbacks(self) -> list[dict]:
        return [
            {
                "id_feedback":      fb.id_feedback,
                "id_usuario":       fb.id_usuario,
                "id_item":          fb.id_item,
                "tipo_interaccion": fb.tipo_interaccion,
                "util":             fb.util,
                "estado":           fb.estado,
                "creado_en":        fb.creado_en,
            }
            for fb in self.repo.obtener_feedbacks()
        ]