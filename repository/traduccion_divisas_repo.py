# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.traduccion_divisas import LugarTuristico, TasaCambio


class TraduccionDivisasRepository:

    def __init__(self):
        # Almacenes en memoria: lugares, tasas, respaldo y caché de traducciones
        self._lugares: list[LugarTuristico] = []
        self._tasas: dict[tuple[str, str], TasaCambio] = {}
        self._ultima_tasa_valida: dict[tuple[str, str], TasaCambio] = {}
        self._cache_traducciones: dict[tuple[str, str, str], str] = {}
        self._simular_caida_proveedor_tasas: bool = False

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        fecha_base = "2026-10-25T21:00:00Z"

        self._lugares = [
            LugarTuristico(
                id_lugar="LUG-2026-901",
                nombre="Musée du Louvre",
                idioma_original="fr",
                descripcion_original=(
                    "Le musée du Louvre est le musée national de France consacré "
                    "à l'art antérieur à l'impressionnisme, situé au cœur de Paris."
                ),
                moneda_original="EUR",
                precio_original=22.00,
            ),
            LugarTuristico(
                id_lugar="LUG-2026-902",
                nombre="Castillo de San Felipe de Barajas",
                idioma_original="es",
                descripcion_original=(
                    "Fortificación histórica ubicada en Cartagena de Indias con vistas "
                    "panorámicas sobre la bahía y el centro histórico."
                ),
                moneda_original="USD",
                precio_original=18.50,
            ),
        ]

        tasas_iniciales = [
            ("EUR", "COP", 4475.00),
            ("COP", "EUR", 1 / 4475.00),
            ("USD", "COP", 4200.00),
            ("COP", "USD", 1 / 4200.00),
            ("USD", "EUR", 0.92),
            ("EUR", "USD", 1.087),
            ("MXN", "COP", 215.00),
            ("COP", "MXN", 1 / 215.00),
            ("USD", "MXN", 19.50),
            ("MXN", "USD", 1 / 19.50),
        ]

        for origen, destino, valor in tasas_iniciales:
            tasa_obj = TasaCambio(origen, destino, valor, fecha_base)
            self._tasas[(origen, destino)] = tasa_obj
            self._ultima_tasa_valida[(origen, destino)] = tasa_obj

        self._cache_traducciones[
            (
                "fr",
                "es",
                "Le musée du Louvre est le musée national de France consacré "
                "à l'art antérieur à l'impressionnisme, situé au cœur de Paris.",
            )
        ] = (
            "El Museo del Louvre es el museo nacional de Francia consagrado al arte "
            "anterior al impresionismo, ubicado en el corazón de París."
        )

    # ── CRUD / consultas básicas ──────────────────────────────

    def obtener_todos_lugares(self) -> list[LugarTuristico]:
        return self._lugares.copy()

    def obtener_lugar_por_id(self, id_lugar: str) -> Optional[LugarTuristico]:
        limpio = id_lugar.strip()
        return next((l for l in self._lugares if l.id_lugar == limpio), None)

    def crear_lugar(self, lugar: LugarTuristico) -> LugarTuristico:
        existente = self.obtener_lugar_por_id(lugar.id_lugar)
        if existente:
            self._lugares.remove(existente)
        self._lugares.append(lugar)
        return lugar

    def eliminar_lugar(self, id_lugar: str) -> bool:
        lugar = self.obtener_lugar_por_id(id_lugar)
        if not lugar:
            return False
        self._lugares.remove(lugar)
        return True

    def obtener_tasa(self, origen: str, destino: str) -> Optional[TasaCambio]:
        return self._tasas.get((origen.strip().upper(), destino.strip().upper()))

    def obtener_ultima_tasa_valida(self, origen: str, destino: str) -> Optional[TasaCambio]:
        return self._ultima_tasa_valida.get((origen.strip().upper(), destino.strip().upper()))

    def guardar_tasa(
        self, origen: str, destino: str, tasa: float, actualizada_en: str
    ) -> TasaCambio:
        origen_u = origen.strip().upper()
        destino_u = destino.strip().upper()
        tasa_obj = TasaCambio(origen_u, destino_u, tasa, actualizada_en)
        self._tasas[(origen_u, destino_u)] = tasa_obj
        self._ultima_tasa_valida[(origen_u, destino_u)] = tasa_obj
        return tasa_obj

    def listar_tasas(self) -> list[TasaCambio]:
        return list(self._tasas.values())

    def obtener_traduccion_cache(
        self, idioma_origen: str, idioma_destino: str, texto: str
    ) -> Optional[str]:
        return self._cache_traducciones.get(
            (idioma_origen.strip().lower(), idioma_destino.strip().lower(), texto.strip())
        )

    def guardar_traduccion_cache(
        self, idioma_origen: str, idioma_destino: str, texto: str, traducido: str
    ) -> None:
        self._cache_traducciones[
            (idioma_origen.strip().lower(), idioma_destino.strip().lower(), texto.strip())
        ] = traducido

    def configurar_fallo_proveedor_tasas(self, fallar: bool) -> None:
        self._simular_caida_proveedor_tasas = bool(fallar)

    def proveedor_tasas_caido(self) -> bool:
        return self._simular_caida_proveedor_tasas


# Instancia única compartida (Singleton simple)
traduccion_divisas_repository = TraduccionDivisasRepository()