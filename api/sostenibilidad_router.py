# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from domain.sostenibilidad import (
    ItinerarioNoEncontradoError,
    MotorAmbientalNoDisponibleError,
    TransporteNoReconocidoError,
)
from repository.sostenibilidad_repo import sostenibilidad_repository
from service.sostenibilidad_service import SostenibilidadService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/sostenibilidad",
    tags=["Sostenibilidad"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = SostenibilidadService(repo=sostenibilidad_repository)


def _requerir_jwt(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> str:
    """Valida la presencia de token Bearer en Authorization."""
    auth_header = request.headers.get("authorization") or ""
    token = ""

    if credentials and credentials.credentials:
        token = credentials.credentials.strip()
    elif auth_header.strip():
        partes = auth_header.strip().split(" ", 1)
        token = (
            partes[1].strip()
            if len(partes) == 2 and partes[0].lower() == "bearer"
            else partes[0].strip()
        )

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "message": "Acceso denegado: token JWT requerido para el servicio de sostenibilidad",
                "data": {"errores": ["Falta la cabecera Authorization: Bearer <JWT>."]},
                "success": False,
            },
        )
    return token


# ── GET /api/v1/sostenibilidad/huella ─────────────────────────
@router.get("/huella")
def calcular_huella(
    request: Request,
    id_itinerario: Optional[str] = Query(
        default=None, description="Identificador del itinerario (ej. ITN-2026-881)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Calcula la huella de carbono acumulada de un itinerario."""
    _requerir_jwt(request, credentials)

    if not id_itinerario or not id_itinerario.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Parámetro obligatorio faltante o vacío",
                "data": {"errores": ["El parámetro 'id_itinerario' es obligatorio."]},
                "success": False,
            },
        )

    try:
        resultado = service.calcular_huella(id_itinerario=id_itinerario)
        return {
            "message": "Cálculo de huella de carbono obtenido exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se encontró el itinerario especificado para el cálculo ambiental",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except TransporteNoReconocidoError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Error de integridad en los datos de transporte del itinerario",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except MotorAmbientalNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Servicio analítico de sostenibilidad temporalmente inactivo",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Parámetro inválido",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── GET /api/v1/sostenibilidad/alternativas ───────────────────
@router.get("/alternativas")
def obtener_alternativas(
    request: Request,
    id_trayecto: Optional[str] = Query(
        default=None, description="Identificador del trayecto (ej. TRJ-01)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Sugiere alternativas ecológicas para un trayecto dado."""
    _requerir_jwt(request, credentials)

    if not id_trayecto or not id_trayecto.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Parámetro obligatorio faltante o vacío",
                "data": {"errores": ["El parámetro 'id_trayecto' es obligatorio."]},
                "success": False,
            },
        )

    try:
        resultado = service.obtener_alternativas(id_trayecto=id_trayecto)
        return {
            "message": "Alternativas ecológicas obtenidas exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except TransporteNoReconocidoError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Error de integridad en los datos del trayecto",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except MotorAmbientalNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Servicio analítico de sostenibilidad temporalmente inactivo",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se encontró el trayecto solicitado",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/sostenibilidad/motor ────────────────────────
@router.patch("/motor")
def configurar_motor(
    request: Request,
    disponible: bool = Query(
        ..., description="True para activar el motor, False para simular caída (Caso 7)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Permite simular disponibilidad o caída del motor de cálculo ambiental para pruebas."""
    _requerir_jwt(request, credentials)
    estado = service.configurar_motor(disponible=disponible)
    return {
        "message": estado["mensaje"],
        "data": estado,
        "success": True,
    }