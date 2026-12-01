# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.integracion_reservas import (
    OfertaNormalizada,
    ReservaSincronizada,
)


class IntegracionReservasRepository:

    def __init__(self):
        # Almacén en memoria: reservas sincronizadas e historial de ofertas/estado de proveedores
        self._datos: list[ReservaSincronizada] = []
        self._ofertas_catalogo: list[OfertaNormalizada] = []
        self._proveedores_degradados: set[str] = set()
        self._siguiente_id: int = 1

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        self._ofertas_catalogo = [
            OfertaNormalizada(
                id_oferta="OFFER-AMD-9941",
                proveedor="AMADEUS",
                tipo_servicio="VUELO",
                titulo="Vuelo Bogotá a Cartagena - Avianca",
                aerolinea="Avianca (AV)",
                numero_vuelo="AV8520",
                salida={"aeropuerto": "BOG", "fecha_hora": "2026-11-10T14:00:00Z"},
                llegada={"aeropuerto": "CTG", "fecha_hora": "2026-11-10T15:25:00Z"},
                monto=350000.00,
                moneda="COP",
                enlace_reserva="https://partner.amadeus.com/checkout?ref=ST-8831",
            ),
            OfertaNormalizada(
                id_oferta="OFFER-SKY-4410",
                proveedor="SKYSCANNER",
                tipo_servicio="VUELO",
                titulo="Vuelo Bogotá a Cartagena - LATAM",
                aerolinea="LATAM Airlines (LA)",
                numero_vuelo="LA4082",
                salida={"aeropuerto": "BOG", "fecha_hora": "2026-11-10T16:30:00Z"},
                llegada={"aeropuerto": "CTG", "fecha_hora": "2026-11-10T17:55:00Z"},
                monto=325000.00,
                moneda="COP",
                enlace_reserva="https://partner.skyscanner.com/checkout?ref=ST-8831",
            ),
            OfertaNormalizada(
                id_oferta="OFFER-BKG-7720",
                proveedor="BOOKING_COM",
                tipo_servicio="HOTEL",
                titulo="Hotel Casa San Agustín - Estadía",
                ubicacion="Centro Histórico, Cartagena",
                monto=2400000.00,
                moneda="COP",
                enlace_reserva="https://partner.booking.com/checkout?ref=ST-8831",
            ),
            OfertaNormalizada(
                id_oferta="OFFER-VTR-5501",
                proveedor="VIATOR",
                tipo_servicio="TOUR",
                titulo="Tour Privado Ciudad Amurallada y Getsemaní",
                ubicacion="Cartagena de Indias",
                monto=180000.00,
                moneda="COP",
                enlace_reserva="https://partner.viator.com/checkout?ref=ST-8831",
            ),
        ]

        iniciales = [
            ReservaSincronizada(
                id_actividad_creada="ACT-2026-9901",
                id_itinerario="ITIN-2026-8841",
                tipo_actividad="ALOJAMIENTO",
                proveedor="BOOKING_COM",
                codigo_confirmacion="HOTEL-CTG-8821",
                id_transaccion="TX-2026-881920",
                estado_reserva="CONFIRMADO",
                fecha_vinculacion="2026-10-25T21:44:00Z",
                detalles={
                    "user_email": "samuel.gonzalez@example.com",
                    "property_name": "Hotel Casa San Agustín",
                    "location": "Centro Histórico, Cartagena",
                    "check_in": "2026-11-10T15:00:00Z",
                    "check_out": "2026-11-15T11:00:00Z",
                    "total_paid": 2400000.00,
                    "currency": "COP",
                },
            ),
        ]
        self._datos = iniciales
        self._proveedores_degradados = set()
        self._siguiente_id = 9902

    # ── CRUD / consultas básicas ──────────────────────────────

    def obtener_todos(self) -> list[ReservaSincronizada]:
        return self._datos.copy()

    def obtener_por_id(self, id_actividad: str) -> Optional[ReservaSincronizada]:
        return next(
            (r for r in self._datos if r.id_actividad_creada == id_actividad), None
        )

    def buscar_existente(
        self, id_transaccion: Optional[str], codigo_confirmacion: str
    ) -> Optional[ReservaSincronizada]:
        codigo_limpio = codigo_confirmacion.strip().upper()
        tx_limpio = (id_transaccion or "").strip()

        for reserva in self._datos:
            if tx_limpio and reserva.id_transaccion == tx_limpio:
                return reserva
            if reserva.codigo_confirmacion == codigo_limpio:
                return reserva
        return None

    def crear(
        self,
        id_itinerario: str,
        tipo_actividad: str,
        proveedor: str,
        codigo_confirmacion: str,
        id_transaccion: str,
        estado_reserva: str = "CONFIRMADO",
        detalles: Optional[dict] = None,
    ) -> ReservaSincronizada:
        nuevo = ReservaSincronizada(
            id_actividad_creada=f"ACT-2026-{self._siguiente_id}",
            id_itinerario=id_itinerario,
            tipo_actividad=tipo_actividad,
            proveedor=proveedor,
            codigo_confirmacion=codigo_confirmacion,
            id_transaccion=id_transaccion,
            estado_reserva=estado_reserva,
            detalles=detalles or {},
        )
        self._datos.append(nuevo)
        self._siguiente_id += 1
        return nuevo

    def guardar(self, reserva: ReservaSincronizada) -> ReservaSincronizada:
        existente = self.obtener_por_id(reserva.id_actividad_creada)
        if not existente:
            self._datos.append(reserva)
        return reserva

    def eliminar(self, id_actividad: str) -> bool:
        reserva = self.obtener_por_id(id_actividad)
        if not reserva:
            return False
        self._datos.remove(reserva)
        return True

    def obtener_ofertas(self, tipo_servicio: Optional[str] = None) -> list[OfertaNormalizada]:
        if not tipo_servicio:
            return self._ofertas_catalogo.copy()
        tipo_limpio = tipo_servicio.strip().upper()
        return [
            o for o in self._ofertas_catalogo if o.tipo_servicio == tipo_limpio
        ]

    def configurar_proveedor_degradado(self, proveedor: str, degradado: bool) -> None:
        prov_limpio = proveedor.strip().upper().replace(".", "_")
        if degradado:
            self._proveedores_degradados.add(prov_limpio)
        else:
            self._proveedores_degradados.discard(prov_limpio)

    def proveedores_degradados(self) -> list[str]:
        return sorted(self._proveedores_degradados)


# Instancia única compartida (Singleton simple)
integracion_reservas_repository = IntegracionReservasRepository()