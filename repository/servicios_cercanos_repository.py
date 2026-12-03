# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — única responsabilidad: guardar y recuperar
# Solo manipula datos. Sin lógica de negocio aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.servicio_emergencia import ServicioEmergencia, TipoServicio


class ServicioGeoespacialNoDisponibleError(Exception):
    """Error técnico de conectividad o indisponibilidad del almacén/proveedor."""


class ServiciosCercanosRepository:

    def __init__(self, simular_fallo: bool = False):
        # Almacén en memoria: lista de objetos ServicioEmergencia
        self._datos: list[ServicioEmergencia] = []
        self._siguiente_numero: int = 1
        self._simular_fallo: bool = simular_fallo

        # Datos de ejemplo para arrancar el sistema
        self._seed()

    def _seed(self):
        """Carga datos iniciales de ejemplo."""
        iniciales = [
            ServicioEmergencia(
                id_servicio="SRV-014",
                nombre="Hospital Universitario de Santander",
                tipo_servicio=TipoServicio.HOSPITAL,
                direccion="Carrera 33 # 28-126, Bucaramanga",
                telefono_emergencia="+57 607 6346110",
                atencion_24h=True,
                latitud=7.1211,
                longitud=-73.1185,
                activo=True,
            ),
            ServicioEmergencia(
                id_servicio="SRV-029",
                nombre="CAI Cabecera",
                tipo_servicio=TipoServicio.COMISARIA,
                direccion="Calle 48 # 35A-10, Bucaramanga",
                telefono_emergencia="123",
                atencion_24h=True,
                latitud=7.1168,
                longitud=-73.1112,
                activo=True,
            ),
            ServicioEmergencia(
                id_servicio="SRV-031",
                nombre="Droguería y Farmacia 24 Horas San Pío",
                tipo_servicio=TipoServicio.FARMACIA,
                direccion="Calle 36 # 29-45, Bucaramanga",
                telefono_emergencia="+57 607 6458820",
                atencion_24h=True,
                latitud=7.1204,
                longitud=-73.1240,
                activo=True,
            ),
            ServicioEmergencia(
                id_servicio="SRV-042",
                nombre="Cajero Automático Bancolombia Cabecera",
                tipo_servicio=TipoServicio.CAJERO,
                direccion="Carrera 36 # 46-18, Bucaramanga",
                telefono_emergencia="+57 607 6972525",
                atencion_24h=True,
                latitud=7.1155,
                longitud=-73.1135,
                activo=True,
            ),
            ServicioEmergencia(
                id_servicio="SRV-055",
                nombre="Consulado Honorario de Referencia",
                tipo_servicio=TipoServicio.CONSULADO,
                direccion="Carrera 35 # 52-10, Bucaramanga",
                telefono_emergencia="+57 607 6801122",
                atencion_24h=False,
                latitud=7.1098,
                longitud=-73.1102,
                activo=True,
            ),
            ServicioEmergencia(
                id_servicio="SRV-099",
                nombre="Puesto de Salud Inactivo Temporal",
                tipo_servicio=TipoServicio.HOSPITAL,
                direccion="Calle 10 # 15-20, Bucaramanga",
                telefono_emergencia="125",
                atencion_24h=False,
                latitud=7.1195,
                longitud=-73.1220,
                activo=False,
            ),
        ]
        self._datos = iniciales
        self._siguiente_numero = 100

    def configurar_fallo(self, simular_fallo: bool) -> None:
        """Permite activar o desactivar la simulación de fallo de conectividad."""
        self._simular_fallo = simular_fallo

    def _verificar_disponibilidad(self) -> None:
        if self._simular_fallo:
            raise ServicioGeoespacialNoDisponibleError(
                "No fue posible consultar los servicios cercanos en este momento."
            )

    # ── Consultas y CRUD básico ───────────────────────────────

    def obtener_todos(self) -> list[ServicioEmergencia]:
        self._verificar_disponibilidad()
        return self._datos.copy()

    def obtener_activos(self) -> list[ServicioEmergencia]:
        self._verificar_disponibilidad()
        return [s for s in self._datos if s.activo]

    def obtener_por_id(self, id_servicio: str) -> Optional[ServicioEmergencia]:
        self._verificar_disponibilidad()
        return next((s for s in self._datos if s.id_servicio == id_servicio), None)

    def obtener_por_tipo(
        self, tipo_servicio: str, solo_activos: bool = True
    ) -> list[ServicioEmergencia]:
        self._verificar_disponibilidad()
        tipo_normalizado = tipo_servicio.strip().upper()
        return [
            s
            for s in self._datos
            if s.tipo_servicio.value == tipo_normalizado
            and (s.activo or not solo_activos)
        ]

    def crear(
        self,
        nombre: str,
        tipo_servicio: TipoServicio | str,
        direccion: str,
        telefono_emergencia: str,
        atencion_24h: bool,
        latitud: float,
        longitud: float,
        activo: bool = True,
    ) -> ServicioEmergencia:
        self._verificar_disponibilidad()
        nuevo_id = f"SRV-{self._siguiente_numero:03d}"
        nuevo = ServicioEmergencia(
            id_servicio=nuevo_id,
            nombre=nombre,
            tipo_servicio=tipo_servicio,
            direccion=direccion,
            telefono_emergencia=telefono_emergencia,
            atencion_24h=atencion_24h,
            latitud=latitud,
            longitud=longitud,
            activo=activo,
        )
        self._datos.append(nuevo)
        self._siguiente_numero += 1
        return nuevo

    def actualizar(
        self,
        id_servicio: str,
        nombre: str,
        tipo_servicio: TipoServicio | str,
        direccion: str,
        telefono_emergencia: str,
        atencion_24h: bool,
        latitud: float,
        longitud: float,
        activo: bool,
    ) -> Optional[ServicioEmergencia]:
        self._verificar_disponibilidad()
        servicio = self.obtener_por_id(id_servicio)
        if not servicio:
            return None
        servicio.nombre = nombre
        servicio.tipo_servicio = (
            tipo_servicio
            if isinstance(tipo_servicio, TipoServicio)
            else TipoServicio(tipo_servicio.strip().upper())
        )
        servicio.direccion = direccion
        servicio.telefono_emergencia = telefono_emergencia
        servicio.atencion_24h = atencion_24h
        servicio.latitud = latitud
        servicio.longitud = longitud
        servicio.activo = activo
        return servicio

    def eliminar(self, id_servicio: str) -> bool:
        self._verificar_disponibilidad()
        servicio = self.obtener_por_id(id_servicio)
        if not servicio:
            return False
        self._datos.remove(servicio)
        return True


# Instancia única compartida (Singleton simple)
servicios_cercanos_repository = ServiciosCercanosRepository()