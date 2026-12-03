# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — orquesta dominio + repositorio
# Contiene las reglas de negocio complejas y el flujo.
# No importa nada de FastAPI aquí.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from domain.servicio_emergencia import(
    ConsultaServiciosCercanosQuery,
    DatosServiciosCercanos,
    RespuestaServiciosCercanos,
    ServicioCercanoResponse,
    UbicacionReferencia,
)
from repository.servicios_cercanos_repository import (
    ServiciosCercanosRepository,
    servicios_cercanos_repository,
)


class ServiciosCercanosService:

    def __init__(self, repo: ServiciosCercanosRepository):
        # Inyección de dependencia: recibe el repositorio desde afuera
        self.repo = repo

    def consultar_cercanos(
        self,
        latitud: float,
        longitud: float,
        radio_km: float = 5.0,
        tipo_servicio: Optional[str] = None,
    ) -> RespuestaServiciosCercanos:
        # 1. Validar parámetros de entrada en el dominio (Pydantic)
        consulta = ConsultaServiciosCercanosQuery(
            latitud=latitud,
            longitud=longitud,
            radio_km=radio_km,
            tipo_servicio=tipo_servicio,
        )

        # 2. Consultar servicios activos en el repositorio
        # (si hay fallo de conexión o timeout, propaga ServicioGeoespacialNoDisponibleError)
        servicios_activos = self.repo.obtener_activos()

        # 3. Filtrar por radio y tipo_servicio, y calcular distancia/tiempo
        encontrados: list[tuple[float, ServicioCercanoResponse]] = []

        for servicio in servicios_activos:
            aplica, distancia = servicio.aplica_a_busqueda(
                lat_origen=consulta.latitud,
                lon_origen=consulta.longitud,
                radio_km=consulta.radio_km,
                tipo_servicio=consulta.tipo_servicio,
            )
            if aplica:
                respuesta_servicio = ServicioCercanoResponse(
                    **servicio.to_response(consulta.latitud, consulta.longitud)
                )
                encontrados.append((distancia, respuesta_servicio))

        # 4. Ordenar de menor a mayor distancia (distancia_km ascendente)
        encontrados.sort(key=lambda item: item[0])
        servicios_ordenados = [item[1] for item in encontrados]

        # 5. Construir respuesta según el contrato de la historia de usuario
        hay_resultados = len(servicios_ordenados) > 0
        mensaje = (
            "Consulta de servicios cercanos exitosa"
            if hay_resultados
            else "No se encontraron servicios cercanos en el radio especificado"
        )

        return RespuestaServiciosCercanos(
            message=mensaje,
            data=DatosServiciosCercanos(
                ubicacion_referencia=UbicacionReferencia(
                    latitud=consulta.latitud,
                    longitud=consulta.longitud,
                ),
                radio_km=consulta.radio_km,
                total_resultados=len(servicios_ordenados),
                servicios=servicios_ordenados,
            ),
            success=True,
        )


# Instancia compartida por defecto usando el repositorio singleton
servicios_cercanos_service = ServiciosCercanosService(servicios_cercanos_repository)