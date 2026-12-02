# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.recomendaciones import (
    ItemRecomendable,
    PerfilUsuarioIA,
    RegistroFeedback,
)


class RecomendacionesRepository:

    def __init__(self):
        # Almacén en memoria: perfiles de usuario, catálogo de ítems y feedbacks
        self._usuarios: list[PerfilUsuarioIA] = []
        self._items: list[ItemRecomendable] = []
        self._feedbacks: list[RegistroFeedback] = []
        self._modelo_version: str = "v2.4-ia"
        self._siguiente_feedback_id: int = 9901
        self._motor_ia_disponible: bool = True

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._usuarios = [
            PerfilUsuarioIA(
                id_usuario="USR-88219",
                tiene_historial=True,
                categorias_favoritas=["Cultura", "Tranquilidad", "Gastronomía", "Eco-friendly"],
            ),
            PerfilUsuarioIA(
                id_usuario="USR-NUEVO-01",
                tiene_historial=False,
                categorias_favoritas=[],
            ),
        ]
        self._items = [
            ItemRecomendable(
                id_item="DST-042",
                tipo="DESTINO",
                titulo="Kioto, Japón",
                descripcion="Ideal para amantes de la cultura tradicional y arquitectura ancestral.",
                afinidad_base=96.5,
                etiquetas=["Cultura", "Tranquilidad", "Gastronomía"],
                es_popular=True,
            ),
            ItemRecomendable(
                id_item="HOT-109",
                tipo="ALOJAMIENTO",
                titulo="Ryokan Tradicional Higashiyama",
                descripcion="Alojamiento con aguas termales y cercanía a templos históricos.",
                afinidad_base=91.2,
                etiquetas=["Eco-friendly", "Lujo", "Spa"],
                es_popular=True,
            ),
            ItemRecomendable(
                id_item="ACT-215",
                tipo="ACTIVIDAD",
                titulo="Tour Gastronómico por Mercados Locales",
                descripcion="Recorrido guiado de degustación con cocineros locales y mercados tradicionales.",
                afinidad_base=88.4,
                etiquetas=["Gastronomía", "Cultura"],
                es_popular=True,
            ),
            ItemRecomendable(
                id_item="DST-088",
                tipo="DESTINO",
                titulo="Cartagena y Valle de Cocora",
                descripcion="Ruta combinada de costa histórica, naturaleza andina y café de especialidad.",
                afinidad_base=85.0,
                etiquetas=["Naturaleza", "Cultura", "Aventura"],
                es_popular=True,
            ),
        ]
        self._feedbacks = []
        self._modelo_version = "v2.4-ia"
        self._siguiente_feedback_id = 9901
        self._motor_ia_disponible = True

    # ── Consulta de perfiles, catálogo y feedbacks ────────────

    def obtener_version_modelo(self) -> str:
        return self._modelo_version

    def obtener_usuario_por_id(self, id_usuario: str) -> Optional[PerfilUsuarioIA]:
        objetivo = id_usuario.strip().upper()
        return next((u for u in self._usuarios if u.id_usuario == objetivo), None)

    def obtener_items(self) -> list[ItemRecomendable]:
        return self._items.copy()

    def obtener_item_por_id(self, id_item: str) -> Optional[ItemRecomendable]:
        objetivo = id_item.strip().upper()
        return next((i for i in self._items if i.id_item == objetivo), None)

    def crear_feedback(
        self,
        id_usuario: str,
        id_item: str,
        tipo_interaccion: str,
        util: bool,
    ) -> RegistroFeedback:
        id_fb = f"FDB-{self._siguiente_feedback_id}-2026"
        self._siguiente_feedback_id += 1

        nuevo = RegistroFeedback(
            id_feedback=id_fb,
            id_usuario=id_usuario,
            id_item=id_item,
            tipo_interaccion=tipo_interaccion,
            util=util,
            estado="PROCESADO",
        )
        self._feedbacks.append(nuevo)
        return nuevo

    def obtener_feedbacks(self) -> list[RegistroFeedback]:
        return self._feedbacks.copy()

    # ── Estado del motor de IA ────────────────────────────────

    def motor_esta_disponible(self) -> bool:
        return self._motor_ia_disponible

    def configurar_motor_ia(self, disponible: bool) -> bool:
        self._motor_ia_disponible = disponible
        return self._motor_ia_disponible


# Instancia única compartida (Singleton simple)
recomendaciones_repository = RecomendacionesRepository()