# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.pagos import ReservaPago, TransaccionPago


class PagosRepository:

    def __init__(self):
        # Almacén en memoria: reservas, transacciones, tasas y estado de pasarelas
        self._reservas: list[ReservaPago] = []
        self._transacciones: list[TransaccionPago] = []
        self._tasas_usd: dict[str, float] = {}
        self._actualizacion_tasas: str = "2026-10-25T00:00:00Z"
        self._siguiente_tx: int = 8849201
        self._pasarelas_caidas: set[str] = set()

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._reservas = [
            ReservaPago(id_reserva="RES-2026-9921", monto_usd=450.0, estado="PENDIENTE"),
            ReservaPago(id_reserva="RES-2026-9922", monto_usd=320.0, estado="PENDIENTE"),
            ReservaPago(id_reserva="RES-2026-PAGADA", monto_usd=210.0, estado="PAGADA"),
        ]
        self._transacciones = []
        self._tasas_usd = {
            "USD": 1.0,
            "EUR": 0.92,
            "COP": 4150.50,
            "GBP": 0.79,
        }
        self._actualizacion_tasas = "2026-10-25T00:00:00Z"
        self._siguiente_tx = 8849201
        self._pasarelas_caidas = set()

    # ── Reservas y transacciones ──────────────────────────────

    def obtener_reservas(self) -> list[ReservaPago]:
        return self._reservas.copy()

    def obtener_reserva_por_id(self, id_reserva: str) -> Optional[ReservaPago]:
        objetivo = id_reserva.strip().upper()
        return next((r for r in self._reservas if r.id_reserva == objetivo), None)

    def obtener_transacciones(self) -> list[TransaccionPago]:
        return self._transacciones.copy()

    def crear_transaccion(
        self,
        id_reserva: str,
        monto_pagado: float,
        divisa: str,
        pasarela: str,
        metodo_pago: str,
        estado_pago: str = "APROBADO",
    ) -> TransaccionPago:
        id_tx = f"TXN-{self._siguiente_tx}-2026"
        self._siguiente_tx += 1

        nueva = TransaccionPago(
            id_transaccional=id_tx,
            id_reserva=id_reserva,
            monto_pagado=monto_pagado,
            divisa=divisa,
            pasarela=pasarela,
            metodo_pago=metodo_pago,
            estado_pago=estado_pago,
        )
        self._transacciones.append(nueva)
        return nueva

    # ── Divisas y estado de pasarelas ─────────────────────────

    def obtener_tasas_desde_usd(self) -> tuple[str, dict[str, float]]:
        return self._actualizacion_tasas, self._tasas_usd.copy()

    def obtener_tasa_divisa(self, divisa: str) -> Optional[float]:
        return self._tasas_usd.get(divisa.strip().upper())

    def pasarela_esta_disponible(self, pasarela: str) -> bool:
        return pasarela.strip().upper() not in self._pasarelas_caidas

    def configurar_pasarela_disponible(self, pasarela: str, disponible: bool) -> bool:
        nombre = pasarela.strip().upper()
        if disponible:
            self._pasarelas_caidas.discard(nombre)
            return True
        self._pasarelas_caidas.add(nombre)
        return False


# Instancia única compartida (Singleton simple)
pagos_repository = PagosRepository()