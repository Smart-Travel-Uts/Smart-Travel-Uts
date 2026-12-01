# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — define la entidad y sus reglas de negocio
# No importa nada de FastAPI ni de base de datos aquí.
# ─────────────────────────────────────────────────────────────

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


DIVISAS_SOPORTADAS = {"USD", "EUR", "COP", "GBP"}
PASARELAS_SOPORTADAS = {"STRIPE", "PAYPAL"}
METODOS_PAGO_SOPORTADOS = {"TARJETA_CREDITO", "TARJETA_DEBITO", "WALLET", "TRANSFERENCIA"}


# ── Excepciones de reglas de negocio e infraestructura ───────
class PagoRechazadoError(Exception):
    """Error cuando la pasarela externa rechaza el cobro."""

    def __init__(self, codigo_error: str, motivo: str):
        super().__init__(motivo)
        self.codigo_error = codigo_error
        self.motivo = motivo


class ReservaYaPagadaError(Exception):
    """Error cuando se intenta cobrar una reserva ya liquidada."""

    def __init__(self, id_reserva: str):
        super().__init__(f"La reserva '{id_reserva}' ya se encuentra en estado PAGADA.")
        self.id_reserva = id_reserva


class PasarelaNoDisponibleError(Exception):
    """Error cuando la pasarela externa presenta timeout o caída."""

    def __init__(self, pasarela: str):
        super().__init__(
            f"La pasarela de pagos '{pasarela}' no respondió a tiempo o está temporalmente fuera de línea."
        )
        self.pasarela = pasarela


# ── Schema de ENTRADA (lo que recibe la API del cliente) ──────
class PagoCreate(BaseModel):
    id_reserva:     str   = Field(..., min_length=3, description="Identificador de la reserva")
    monto:          float = Field(..., gt=0,         description="Monto mayor a 0")
    divisa:         str   = Field(..., min_length=3, max_length=3, description="Divisa: USD, EUR, COP, GBP")
    metodo_pago:    str   = Field(..., min_length=3, description="Método de pago")
    pasarela:       str   = Field(..., min_length=3, description="Pasarela: STRIPE o PAYPAL")
    token_pasarela: str   = Field(..., min_length=6, description="Token seguro PCI-DSS de la pasarela")

    # ── REGLA DE NEGOCIO: normalizar identificador de reserva ──
    @field_validator("id_reserva")
    @classmethod
    def limpiar_id_reserva(cls, v: str) -> str:
        limpio = v.strip().upper()
        if not limpio:
            raise ValueError("El id_reserva no puede estar vacío")
        return limpio

    # ── REGLA DE NEGOCIO: validar divisas habilitadas ─────────
    @field_validator("divisa")
    @classmethod
    def validar_divisa(cls, v: str) -> str:
        limpio = v.strip().upper()
        if limpio not in DIVISAS_SOPORTADAS:
            raise ValueError(
                f"La divisa '{limpio}' no está habilitada en el sistema."
            )
        return limpio

    # ── REGLA DE NEGOCIO: validar pasarela soportada ──────────
    @field_validator("pasarela")
    @classmethod
    def validar_pasarela(cls, v: str) -> str:
        limpio = v.strip().upper()
        if limpio not in PASARELAS_SOPORTADAS:
            raise ValueError(
                f"Pasarela '{limpio}' no soportada. Use STRIPE o PAYPAL"
            )
        return limpio

    # ── REGLA DE NEGOCIO: validar método de pago ──────────────
    @field_validator("metodo_pago")
    @classmethod
    def validar_metodo_pago(cls, v: str) -> str:
        limpio = v.strip().upper()
        if limpio not in METODOS_PAGO_SOPORTADOS:
            raise ValueError(f"Método de pago '{limpio}' no soportado")
        return limpio

    # ── REGLA DE NEGOCIO PCI-DSS: bloquear datos planos ──────
    @field_validator("token_pasarela")
    @classmethod
    def validar_token_pci(cls, v: str) -> str:
        limpio = v.strip()
        solo_digitos = limpio.replace(" ", "").replace("-", "")
        if solo_digitos.isdigit() and len(solo_digitos) >= 12:
            raise ValueError(
                "Cumplimiento PCI-DSS: no envíe números de tarjeta planos; utilice un token de pasarela."
            )
        return limpio

    # ── REGLA DE NEGOCIO: monto con dos decimales máximo ──────
    @field_validator("monto")
    @classmethod
    def redondear_monto(cls, v: float) -> float:
        return round(v, 2)


# ── Schemas de SALIDA (lo que devuelve la API al cliente) ────
class PagoResponse(BaseModel):
    id_transaccional: str
    id_reserva:       str
    monto_pagado:     float
    divisa:           str
    estado_pago:      str
    fecha_transaccion: str
    recibo_url:       str

    model_config = ConfigDict(from_attributes=True)


class TasasCambioResponse(BaseModel):
    moneda_base:  str
    actualizacion: str
    tasas:        dict[str, float]

    model_config = ConfigDict(from_attributes=True)


# ── Modelos internos del dominio (las "entidades reales") ────
class ReservaPago:
    def __init__(self, id_reserva: str, monto_usd: float, estado: str = "PENDIENTE"):
        self.id_reserva = id_reserva
        self.monto_usd  = monto_usd
        self.estado     = estado

    # REGLA DE NEGOCIO: ¿la reserva está pendiente de pago?
    def esta_pendiente(self) -> bool:
        return self.estado.upper() == "PENDIENTE"

    # REGLA DE NEGOCIO: marcar reserva como pagada si no está liquidada
    def marcar_pagada(self) -> None:
        if not self.esta_pendiente():
            raise ReservaYaPagadaError(self.id_reserva)
        self.estado = "PAGADA"


class TransaccionPago:
    def __init__(
        self,
        id_transaccional: str,
        id_reserva: str,
        monto_pagado: float,
        divisa: str,
        pasarela: str,
        metodo_pago: str,
        estado_pago: str = "APROBADO",
        fecha_transaccion: Optional[str] = None,
    ):
        self.id_transaccional  = id_transaccional
        self.id_reserva        = id_reserva
        self.monto_pagado      = round(monto_pagado, 2)
        self.divisa            = divisa
        self.pasarela          = pasarela
        self.metodo_pago       = metodo_pago
        self.estado_pago       = estado_pago
        self.fecha_transaccion = fecha_transaccion or datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        self.recibo_url = (
            f"https://api.smarttravel.com/v1/pagos/recibos/{self.id_transaccional}.pdf"
        )

    def to_response(self) -> dict:
        return {
            "id_transaccional":  self.id_transaccional,
            "id_reserva":        self.id_reserva,
            "monto_pagado":      self.monto_pagado,
            "divisa":            self.divisa,
            "estado_pago":       self.estado_pago,
            "fecha_transaccion": self.fecha_transaccion,
            "recibo_url":        self.recibo_url,
        }