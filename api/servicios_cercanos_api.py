# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from domain.servicio_emergencia import (
    RespuestaErrorGeolocalizacion,
    RespuestaServiciosCercanos,
)
from repository.servicios_cercanos_repository import (
    ServicioGeoespacialNoDisponibleError,
    servicios_cercanos_repository,
)
from services.servicios_cercanos_service import ServiciosCercanosService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/hospedaje",
    tags=["Servicios Cercanos"],
)

# Instanciar el servicio con inyección del repositorio
service = ServiciosCercanosService(repo=servicios_cercanos_repository)


# ── GET /api/v1/hospedaje/servicios-cercanos ──────────────────
@router.get(
    "/servicios-cercanos",
    response_model=RespuestaServiciosCercanos,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": RespuestaErrorGeolocalizacion,
            "description": "Parámetros de geolocalización o filtro inválidos",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": RespuestaErrorGeolocalizacion,
            "description": "Servicio geoespacial o base de datos no disponible",
        },
    },
)
def consultar_servicios_cercanos(
    latitud: float = Query(..., description="Latitud de referencia (-90 a 90)"),
    longitud: float = Query(..., description="Longitud de referencia (-180 a 180)"),
    radio_km: float = Query(
        default=5.0,
        description="Radio de búsqueda en kilómetros (mayor a 0 y máximo 50)",
    ),
    tipo_servicio: Optional[str] = Query(
        default=None,
        description="Categoría opcional: HOSPITAL, COMISARIA, FARMACIA, CAJERO, CONSULADO",
    ),
):
    """Geolocaliza servicios de emergencia cercanos ordenados por distancia."""
    try:
        resultado = service.consultar_cercanos(
            latitud=latitud,
            longitud=longitud,
            radio_km=radio_km,
            tipo_servicio=tipo_servicio,
        )
        return resultado
    except ValidationError as e:
        errores = [err.get("msg", "Parámetro inválido") for err in e.errors()]
        cuerpo = RespuestaErrorGeolocalizacion(
            message="Parámetros de geolocalización inválidos",
            data={"errores": errores},
            success=False,
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=cuerpo.model_dump(),
        )
    except ValueError as e:
        cuerpo = RespuestaErrorGeolocalizacion(
            message="Parámetros de geolocalización inválidos",
            data={"errores": [str(e)]},
            success=False,
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=cuerpo.model_dump(),
        )
    except ServicioGeoespacialNoDisponibleError as e:
        cuerpo = RespuestaErrorGeolocalizacion(
            message=str(e) or "No fue posible consultar los servicios cercanos en este momento",
            data={"errores": [str(e)]},
            success=False,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=cuerpo.model_dump(),
        )