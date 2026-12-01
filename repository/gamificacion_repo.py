# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.gamificacion import Medalla, Nivel, Recompensa, TransaccionPuntos


class GamificacionRepository:

    def __init__(self):
        # Almacenes en memoria
        self._niveles: list[Nivel] = []
        self._medallas_por_usuario: dict[str, list[Medalla]] = {}
        self._recompensas: list[Recompensa] = []
        self._transacciones: list[TransaccionPuntos] = []
        self._eventos_procesados: dict[str, dict] = {}
        self._saldos_puntos: dict[str, int] = {}
        self._puntos_totales_ganados: dict[str, int] = {}
        self._puntos_canjeados: dict[str, int] = {}
        self._xp_usuarios: dict[str, int] = {}
        self._siguiente_tx_num: int = 92

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        usuario_base = "USR-8831"

        self._niveles = [
            Nivel(1, "Viajero Bronce", 0, 1000),
            Nivel(2, "Aventurero Plata", 1000, 2500),
            Nivel(3, "Explorador Oro", 2500, 5000),
            Nivel(4, "Trotamundos Platino", 5000, 10000),
            Nivel(5, "Leyenda Smart Travel", 10000, 20000),
        ]

        self._saldos_puntos[usuario_base] = 1250
        self._puntos_totales_ganados[usuario_base] = 3400
        self._puntos_canjeados[usuario_base] = 2150
        self._xp_usuarios[usuario_base] = 4200

        self._medallas_por_usuario[usuario_base] = [
            Medalla(
                id_medalla="MED-GASTRO-01",
                nombre="Paladar Aventurero",
                categoria="GASTRONOMIA",
                descripcion="Publicaste 5 reseñas de restaurantes locales",
                icon_url="https://cdn.smarttravel.app/badges/gastro_01.png",
                evento_objetivo="RESENA_PUBLICADA",
                meta=5,
                puntos_recompensa=200,
                xp_recompensa=300,
                actual=4,
                desbloqueada=False,
                fecha_desbloqueo=None,
            ),
            Medalla(
                id_medalla="MED-DESPLAZA-05",
                nombre="Trotamundos",
                categoria="EXPLORACION",
                descripcion="Visita al menos 5 países diferentes con la app",
                icon_url="https://cdn.smarttravel.app/badges/trotamundos.png",
                evento_objetivo="LUGAR_VISITADO",
                meta=5,
                puntos_recompensa=250,
                xp_recompensa=400,
                actual=3,
                desbloqueada=False,
                fecha_desbloqueo=None,
            ),
            Medalla(
                id_medalla="MED-ITIN-01",
                nombre="Planificador Experto",
                categoria="VIAJES",
                descripcion="Completa 3 itinerarios en la plataforma",
                icon_url="https://cdn.smarttravel.app/badges/itin_01.png",
                evento_objetivo="ITINERARIO_COMPLETADO",
                meta=3,
                puntos_recompensa=150,
                xp_recompensa=250,
                actual=3,
                desbloqueada=True,
                fecha_desbloqueo="2026-10-20T18:30:00Z",
            ),
        ]

        self._recompensas = [
            Recompensa(
                id_recompensa="REC-DESC-10PCT",
                titulo="Bono de 10% de Descuento en Toures",
                puntos_requeridos=1000,
                stock_disponible=15,
                activa=True,
                fecha_expiracion="2026-12-31T23:59:59Z",
            ),
            Recompensa(
                id_recompensa="REC-VIP-LOUNGE",
                titulo="Acceso a Sala VIP en Aeropuerto",
                puntos_requeridos=2500,
                stock_disponible=8,
                activa=True,
                fecha_expiracion="2026-12-31T23:59:59Z",
            ),
            Recompensa(
                id_recompensa="REC-AGOTADA-01",
                titulo="Pase Especial Edición Limitada",
                puntos_requeridos=500,
                stock_disponible=0,
                activa=True,
                fecha_expiracion="2026-12-31T23:59:59Z",
            ),
        ]

        self._transacciones = [
            TransaccionPuntos(
                id_transaccion="TX-GANO-2026-0089",
                id_usuario=usuario_base,
                tipo="GANADO",
                puntos=500,
                xp=750,
                concepto="Itinerario completado: Ruta Caribe",
                id_evento="EVT-ITIN-101",
                fecha="2026-10-15T14:20:00Z",
            ),
            TransaccionPuntos(
                id_transaccion="TX-CANJE-2026-0090",
                id_usuario=usuario_base,
                tipo="CANJEADO",
                puntos=-1150,
                xp=0,
                concepto="Canje anterior de beneficio de viaje",
                codigo_promocional="SMART-OLD-0090",
                fecha="2026-10-22T09:10:00Z",
            ),
        ]

    # ── Niveles, saldos y XP ────────────────────────────────

    def obtener_niveles(self) -> list[Nivel]:
        return self._niveles.copy()

    def asegurar_usuario(self, id_usuario: str) -> None:
        if id_usuario not in self._saldos_puntos:
            self._saldos_puntos[id_usuario] = 0
        if id_usuario not in self._puntos_totales_ganados:
            self._puntos_totales_ganados[id_usuario] = 0
        if id_usuario not in self._puntos_canjeados:
            self._puntos_canjeados[id_usuario] = 0
        if id_usuario not in self._xp_usuarios:
            self._xp_usuarios[id_usuario] = 0
        if id_usuario not in self._medallas_por_usuario:
            self._medallas_por_usuario[id_usuario] = [
                Medalla(
                    m.id_medalla,
                    m.nombre,
                    m.categoria,
                    m.descripcion,
                    m.icon_url,
                    m.evento_objetivo,
                    m.meta,
                    m.puntos_recompensa,
                    m.xp_recompensa,
                )
                for m in self._medallas_por_usuario.get("USR-8831", [])
            ]

    def obtener_saldo_puntos(self, id_usuario: str) -> int:
        self.asegurar_usuario(id_usuario)
        return self._saldos_puntos[id_usuario]

    def actualizar_saldo_puntos(self, id_usuario: str, nuevo_saldo: int) -> None:
        self.asegurar_usuario(id_usuario)
        self._saldos_puntos[id_usuario] = nuevo_saldo

    def obtener_metricas_puntos(self, id_usuario: str) -> dict[str, int]:
        self.asegurar_usuario(id_usuario)
        return {
            "saldo_actual": self._saldos_puntos[id_usuario],
            "puntos_totales_ganados": self._puntos_totales_ganados[id_usuario],
            "puntos_canjeados": self._puntos_canjeados[id_usuario],
        }

    def sumar_puntos_ganados(self, id_usuario: str, puntos: int) -> int:
        self.asegurar_usuario(id_usuario)
        self._puntos_totales_ganados[id_usuario] += puntos
        self._saldos_puntos[id_usuario] += puntos
        return self._saldos_puntos[id_usuario]

    def registrar_canje_puntos(self, id_usuario: str, puntos: int) -> int:
        self.asegurar_usuario(id_usuario)
        self._puntos_canjeados[id_usuario] += puntos
        self._saldos_puntos[id_usuario] -= puntos
        return self._saldos_puntos[id_usuario]

    def obtener_xp(self, id_usuario: str) -> int:
        self.asegurar_usuario(id_usuario)
        return self._xp_usuarios[id_usuario]

    def sumar_xp(self, id_usuario: str, xp: int) -> int:
        self.asegurar_usuario(id_usuario)
        self._xp_usuarios[id_usuario] += xp
        return self._xp_usuarios[id_usuario]

    # ── Medallas ──────────────────────────────────────────────

    def obtener_medallas_usuario(self, id_usuario: str) -> list[Medalla]:
        self.asegurar_usuario(id_usuario)
        return self._medallas_por_usuario[id_usuario].copy()

    # ── Recompensas ───────────────────────────────────────────

    def obtener_recompensas(self) -> list[Recompensa]:
        return self._recompensas.copy()

    def obtener_recompensa_por_id(self, id_recompensa: str) -> Optional[Recompensa]:
        return next(
            (r for r in self._recompensas if r.id_recompensa.upper() == id_recompensa.upper()),
            None,
        )

    # ── Transacciones e idempotencia de eventos ───────────────

    def generar_id_transaccion(self, prefijo: str) -> str:
        tx_id = f"{prefijo}-2026-{self._siguiente_tx_num:04d}"
        self._siguiente_tx_num += 1
        return tx_id

    def registrar_transaccion(self, transaccion: TransaccionPuntos) -> TransaccionPuntos:
        self._transacciones.append(transaccion)
        return transaccion

    def obtener_transacciones_usuario(self, id_usuario: str) -> list[TransaccionPuntos]:
        return [t for t in self._transacciones if t.id_usuario == id_usuario]

    def obtener_evento_procesado(self, event_id: str) -> Optional[dict]:
        return self._eventos_procesados.get(event_id)

    def guardar_evento_procesado(self, event_id: str, resumen: dict) -> None:
        self._eventos_procesados[event_id] = resumen


# Instancia única compartida (Singleton simple)
gamificacion_repository = GamificacionRepository()