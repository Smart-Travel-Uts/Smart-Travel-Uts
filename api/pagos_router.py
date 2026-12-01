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
from domain.pagos import (
    PagoCreate,
    PagoRechazadoError,
    PasarelaNoDisponibleError,
    ReservaYaPagadaError,
)
from repository.pagos_repo import pagos_repository
from service.pagos_service import PagosService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/pagos",
    tags=["Pagos"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = PagosService(repo=pagos_repository)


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
                "message": "Acceso denegado: token JWT requerido para procesar pagos",
                "data": {"errores": ["Falta la cabecera Authorization: Bearer <JWT>."]},
                "success": False,
            },
        )
    return token


# ── POST /api/v1/pagos/procesar ───────────────────────────────
@router.post("/procesar", status_code=status.HTTP_201_CREATED)
def procesar_pago(
    datos: PagoCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Procesa un pago a través de la pasarela indicada y actualiza la reserva a PAGADA."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.procesar_pago(datos)
        return {
            "message": "Pago procesado y verificado exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except PagoRechazadoError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "El pago ha sido rechazado por la pasarela externa",
                "data": {
                    "codigo_error": e.codigo_error,
                    "motivo": e.motivo,
                },
                "success": False,
            },
        )
    except ReservaYaPagadaError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "La reserva ya cuenta con un pago registrado",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except PasarelaNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Pasarela de pagos temporalmente no disponible",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se pudo procesar la solicitud de pago",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── GET /api/v1/pagos/divisas/tasas ───────────────────────────
@router.get("/divisas/tasas")
def obtener_tasas(
    request: Request,
    base: str = Query(default="USD", description="Divisa base (ej. USD)"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Consulta las tasas de cambio vigentes por divisa."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.obtener_tasas_cambio(base=base)
        return {
            "message": "Tasas de cambio obtenidas exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "La divisa especificada no está habilitada en el sistema",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/pagos/pasarelas/estado ──────────────────────
@router.patch("/pasarelas/estado")
def configurar_pasarela(
    request: Request,
    pasarela: str = Query(..., description="STRIPE o PAYPAL"),
    disponible: bool = Query(
        ..., description="True para habilitar, False para simular caída/timeout (Caso 7)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Simula disponibilidad o caída de una pasarela externa para pruebas."""
    _requerir_jwt(request, credentials)
    try:
        estado = service.configurar_pasarela(pasarela=pasarela, disponible=disponible)
        return {
            "message": estado["mensaje"],
            "data": estado,
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Parámetro de pasarela inválido",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── GET /api/v1/pagos/transacciones ───────────────────────────
@router.get("/transacciones")
def listar_transacciones(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Retorna el historial de transacciones procesadas en memoria."""
    _requerir_jwt(request, credentials)
    items = [tx.model_dump() for tx in service.listar_transacciones()]
    return {
        "message": "Transacciones obtenidas exitosamente",
        "data": items,
        "success": True,
    }