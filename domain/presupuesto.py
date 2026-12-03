# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from pydantic import BaseModel, Field, field_validator


TASAS_A_COP = {
    "COP": 1.0,
    "USD": 4000.0,
    "EUR": 4350.0,
}

MONEDAS_SOPORTADAS = tuple(TASAS_A_COP.keys())


# ── Excepciones de reglas de negocio e infraestructura ───────
class PresupuestoInvalidoError(Exception):
    """Error cuando el monto del presupuesto asignado es menor o igual a cero (400)."""

    def __init__(self, mensaje: str = "El presupuesto asignado debe ser un valor numérico mayor a cero."):
        super().__init__(mensaje)


class ItinerarioNoEncontradoError(Exception):
    """Error cuando el itinerario no existe (404)."""

    def __init__(self, id_itinerario: str):
        super().__init__(f"El itinerario '{id_itinerario}' no existe en el sistema.")
        self.id_itinerario = id_itinerario


class AccesoItinerarioDenegadoError(Exception):
    """Error cuando el usuario autenticado no tiene permisos sobre el itinerario (403)."""

    def __init__(self, id_itinerario: str):
        super().__init__(f"No tienes permisos para consultar o modificar el itinerario '{id_itinerario}'.")
        self.id_itinerario = id_itinerario


class ServicioPresupuestoNoDisponibleError(Exception):
    """Error cuando la base de datos o servicio de divisas no responde (503)."""

    def __init__(self):
        super().__init__("No fue posible calcular el presupuesto del itinerario en este momento")


# ── Schema de ENTRADA (lo que recibe la API del cliente) ──────
class PresupuestoUpdate(BaseModel):
    presupuesto_asignado: float = Field(..., description="Monto límite del presupuesto del itinerario")
    moneda: Optional[str] = Field(default=None, description="Moneda base opcional (COP, USD, EUR)")

    # ── REGLA DE NEGOCIO: redondear monto a dos decimales ───
    @field_validator("presupuesto_asignado")
    @classmethod
    def monto_redondeado(cls, v):
        return round(float(v), 2)

    # ── REGLA DE NEGOCIO: normalizar moneda si se envía ─────
    @field_validator("moneda")
    @classmethod
    def moneda_normalizada(cls, v):
        if v is None:
            return None
        limpia = v.strip().upper()
        if limpia not in MONEDAS_SOPORTADAS:
            raise ValueError(
                f"Moneda '{limpia}' no soportada. Use: {', '.join(MONEDAS_SOPORTADAS)}"
            )
        return limpia


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class AlertaPresupuestoResponse(BaseModel):
    activa:    bool
    nivel:     Optional[str]   = None
    excedente: Optional[float] = None
    mensaje:   Optional[str]   = None

    class Config:
        from_attributes = True


class DesgloseCategoriaResponse(BaseModel):
    categoria:  str
    monto:      float
    porcentaje: float

    class Config:
        from_attributes = True


class PresupuestoResumenResponse(BaseModel):
    id_itinerario:        str
    moneda:               str
    presupuesto_asignado: float
    gasto_acumulado:      float
    saldo_disponible:     float
    porcentaje_consumido: float
    estado_presupuesto:   str
    alerta:               AlertaPresupuestoResponse
    desglose_categorias:  list[DesgloseCategoriaResponse]

    class Config:
        from_attributes = True


# ── Modelos internos del dominio (las "entidades reales") ────
class ItemGastoItinerario:
    def __init__(self, categoria: str, monto: float, moneda: str = "COP"):
        self.categoria = categoria.strip().upper()
        self.monto     = round(float(monto), 2)
        self.moneda    = moneda.strip().upper()

    # REGLA DE NEGOCIO: convertir costo del ítem a la moneda base del itinerario
    def monto_en_moneda(self, moneda_destino: str) -> float:
        origen  = self.moneda if self.moneda in TASAS_A_COP else "COP"
        destino = moneda_destino if moneda_destino in TASAS_A_COP else "COP"
        if origen == destino:
            return round(self.monto, 2)
        en_cop = self.monto * TASAS_A_COP[origen]
        return round(en_cop / TASAS_A_COP[destino], 2)


class ItinerarioPresupuesto:
    def __init__(
        self,
        id_itinerario: str,
        propietario: str,
        colaboradores: list[str],
        moneda: str,
        presupuesto_asignado: float,
        items: list[ItemGastoItinerario],
    ):
        self.id_itinerario        = id_itinerario
        self.propietario          = propietario
        self.colaboradores        = colaboradores
        self.moneda               = moneda.strip().upper()
        self.presupuesto_asignado = round(float(presupuesto_asignado), 2)
        self.items                = items

    # REGLA DE NEGOCIO: verificar si el usuario es propietario o colaborador
    def usuario_autorizado(self, usuario: str) -> bool:
        limpio = (usuario or "").strip().upper()
        autorizados = {self.propietario.upper()} | {c.upper() for c in self.colaboradores}
        return limpio in autorizados

    # REGLA DE NEGOCIO: actualizar monto límite validando que sea > 0
    def actualizar_presupuesto(self, nuevo_monto: float, nueva_moneda: Optional[str] = None) -> None:
        if nuevo_monto is None or float(nuevo_monto) <= 0:
            raise PresupuestoInvalidoError(
                "El presupuesto asignado debe ser un valor numérico mayor a cero."
            )
        self.presupuesto_asignado = round(float(nuevo_monto), 2)
        if nueva_moneda:
            mon = nueva_moneda.strip().upper()
            if mon not in TASAS_A_COP:
                raise PresupuestoInvalidoError(f"Moneda '{mon}' no soportada.")
            self.moneda = mon

    # REGLA DE NEGOCIO: consolidar gastos, porcentaje, alertas y desglose por categoría
    def calcular_resumen(self) -> dict:
        totales_categoria: dict[str, float] = {}
        orden_categorias: list[str] = []

        for item in self.items:
            valor = item.monto_en_moneda(self.moneda)
            if item.categoria not in totales_categoria:
                totales_categoria[item.categoria] = 0.0
                orden_categorias.append(item.categoria)
            totales_categoria[item.categoria] = round(
                totales_categoria[item.categoria] + valor, 2
            )

        gasto_acumulado = round(sum(totales_categoria.values()), 2)
        saldo_disponible = round(self.presupuesto_asignado - gasto_acumulado, 2)
        porcentaje_consumido = round(
            (gasto_acumulado / self.presupuesto_asignado) * 100, 2
        )

        if porcentaje_consumido > 100.0:
            estado_presupuesto = "SOBRECOSTO"
            excedente = round(gasto_acumulado - self.presupuesto_asignado, 2)
            alerta = {
                "activa": True,
                "nivel": "CRITICO",
                "excedente": excedente,
                "mensaje": (
                    f"El gasto acumulado supera el presupuesto establecido por "
                    f"{excedente:,.2f} {self.moneda}."
                ),
            }
        elif porcentaje_consumido >= 80.0:
            estado_presupuesto = "ALERTA_PREVENTIVA"
            porcentaje_texto = (
                f"{int(porcentaje_consumido)}%"
                if porcentaje_consumido.is_integer()
                else f"{porcentaje_consumido}%"
            )
            alerta = {
                "activa": True,
                "nivel": "ADVERTENCIA",
                "mensaje": (
                    f"Has alcanzado el {porcentaje_texto} de tu presupuesto total "
                    f"asignado para este viaje."
                ),
            }
        else:
            estado_presupuesto = "DENTRO_PRESUPUESTO"
            alerta = {
                "activa": False,
                "nivel": None,
                "mensaje": None,
            }

        desglose = [
            {
                "categoria": cat,
                "monto": totales_categoria[cat],
                "porcentaje": round(
                    (totales_categoria[cat] / self.presupuesto_asignado) * 100, 2
                ),
            }
            for cat in orden_categorias
        ]

        return {
            "id_itinerario":        self.id_itinerario,
            "moneda":               self.moneda,
            "presupuesto_asignado": self.presupuesto_asignado,
            "gasto_acumulado":      gasto_acumulado,
            "saldo_disponible":     saldo_disponible,
            "porcentaje_consumido": porcentaje_consumido,
            "estado_presupuesto":   estado_presupuesto,
            "alerta":               alerta,
            "desglose_categorias":  desglose,
        }