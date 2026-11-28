# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import List, Optional
from domain.resena import EstadoResena, Resena, TipoEntidadResena


class ResenaRepository:

    def __init__(self):
        # Almacén en memoria: lista de objetos Resena
        self._datos: list[Resena] = []
        self._siguiente_numero: int = 99412
        self.simular_fallo_bd: bool = False

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        iniciales = [
            Resena(
                id_resena="RES-2026-99401",
                id_entidad="POI-BUC-084",
                tipo_entidad=TipoEntidadResena.POI,
                id_usuario="USR-1001",
                nombre_usuario="Camila Rojas",
                puntuacion=5,
                comentario="Excelente vista y muy buena organización en todo el recorrido.",
                etiquetas=["Familiar", "Recomendado"],
                fecha_publicacion="2026-10-20T15:10:00Z",
                estado=EstadoResena.PUBLICADO,
            ),
            Resena(
                id_resena="RES-2026-99402",
                id_entidad="POI-BUC-084",
                tipo_entidad=TipoEntidadResena.POI,
                id_usuario="USR-1002",
                nombre_usuario="Andrés Pardo",
                puntuacion=4,
                comentario="Muy buen lugar para ir el fin de semana, aunque en horas pico hay fila.",
                etiquetas=["Accesible"],
                fecha_publicacion="2026-10-21T18:25:00Z",
                estado=EstadoResena.PUBLICADO,
            ),
            Resena(
                id_resena="RES-2026-99403",
                id_entidad="POI-BUC-084",
                tipo_entidad=TipoEntidadResena.POI,
                id_usuario="USR-1003",
                nombre_usuario="Valentina Ortiz",
                puntuacion=5,
                comentario="La atención del personal fue impecable y el entorno está muy limpio.",
                etiquetas=["Familiar"],
                fecha_publicacion="2026-10-22T12:00:00Z",
                estado=EstadoResena.PUBLICADO,
            ),
        ]
        self._datos = iniciales
        self._siguiente_numero = 99412

    def _verificar_bd(self):
        if self.simular_fallo_bd:
            raise ConnectionError("Fallo de conexión o agregación en base de datos")

    def _generar_id(self) -> str:
        self._siguiente_numero += 1
        return f"RES-2026-{self._siguiente_numero}"

    # ── CRUD básico ───────────────────────────────────────────

    def obtener_todos(self) -> list[Resena]:
        self._verificar_bd()
        return self._datos.copy()

    def obtener_por_id(self, id_resena: str) -> Optional[Resena]:
        self._verificar_bd()
        return next((r for r in self._datos if r.id_resena == id_resena), None)

    def obtener_por_usuario_y_entidad(
        self,
        id_usuario: str,
        id_entidad: str,
        tipo_entidad: TipoEntidadResena,
    ) -> Optional[Resena]:
        self._verificar_bd()
        return next(
            (
                r
                for r in self._datos
                if r.id_usuario == id_usuario
                and r.id_entidad == id_entidad
                and r.tipo_entidad == tipo_entidad
                and r.estado == EstadoResena.PUBLICADO
            ),
            None,
        )

    def obtener_por_entidad(
        self,
        id_entidad: str,
        tipo_entidad: TipoEntidadResena,
    ) -> list[Resena]:
        self._verificar_bd()
        return [
            r
            for r in self._datos
            if r.id_entidad == id_entidad
            and r.tipo_entidad == tipo_entidad
            and r.estado == EstadoResena.PUBLICADO
        ]

    def crear(
        self,
        id_entidad: str,
        tipo_entidad: TipoEntidadResena,
        id_usuario: str,
        nombre_usuario: str,
        puntuacion: int,
        comentario: str,
        etiquetas: Optional[List[str]] = None,
    ) -> Resena:
        self._verificar_bd()
        nueva = Resena(
            id_resena=self._generar_id(),
            id_entidad=id_entidad,
            tipo_entidad=tipo_entidad,
            id_usuario=id_usuario,
            nombre_usuario=nombre_usuario,
            puntuacion=puntuacion,
            comentario=comentario,
            etiquetas=etiquetas or [],
            estado=EstadoResena.PUBLICADO,
        )
        self._datos.append(nueva)
        return nueva

    def actualizar(
        self,
        id_resena: str,
        puntuacion: int,
        comentario: str,
        etiquetas: List[str],
        fecha_publicacion: str,
    ) -> Optional[Resena]:
        self._verificar_bd()
        resena = self.obtener_por_id(id_resena)
        if not resena:
            return None
        resena.puntuacion = puntuacion
        resena.comentario = comentario
        resena.etiquetas = etiquetas
        resena.fecha_publicacion = fecha_publicacion
        return resena

    def eliminar(self, id_resena: str) -> bool:
        self._verificar_bd()
        resena = self.obtener_por_id(id_resena)
        if not resena:
            return False
        self._datos.remove(resena)
        return True


# Instancia única compartida (Singleton simple)
resena_repository = ResenaRepository()