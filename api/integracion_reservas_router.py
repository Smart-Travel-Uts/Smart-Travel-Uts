# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import (
    APIRouter,
    Body,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from domain.integracion_reservas import (
    FirmaWebhookInvalidaError,
    ReservaDuplicadaError,
    SincronizarReservaRequest,
    WebhookReservaPayload,
)
from repository.integracion_reservas_repo import integracion_reservas_repository
from service.integracion_reservas_service import IntegracionReservasService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/integraciones",
    tags=["Integraciones de Reservas"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = IntegracionReservasService(repo=integracion_reservas_repository)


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
                "message": "Acceso denegado: token JWT requerido",
                "data": {"codigo_error": "NO_AUTORIZADO"},
                "success": False,
            },
        )
    return token


# ── GET /api/v1/integraciones/buscar ──────────────────────────
@router.get("/buscar")
def buscar_ofertas(
    request: Request,
    tipo: str = Query(..., description="Tipo de servicio: VUELO | HOTEL | TOUR"),
    origen: Optional[str] = Query(default=None, description="Código IATA de origen (ej. BOG)"),
    destino: Optional[str] = Query(default=None, description="Código IATA o destino (ej. CTG)"),
    fecha_inicio: Optional[str] = Query(default=None, description="Fecha inicio YYYY-MM-DD"),
    pasajeros: int = Query(default=1, ge=1, description="Cantidad de pasajeros"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Búsqueda agregada y normalizada de disponibilidad en proveedores externos."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.buscar_unificado(
            tipo=tipo,
            origen=origen,
            destino=destino,
            fecha_inicio=fecha_inicio,
            pasajeros=pasajeros,
        )
        total_proveedores = len(resultado["metadata"]["proveedores_activos"])
        return {
            "message": f"Resultados de disponibilidad obtenidos exitosamente de {total_proveedores} proveedores",
            "data": resultado,
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Error en los parámetros de búsqueda",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── POST /api/v1/integraciones/sincronizar ────────────────────
@router.post("/sincronizar")
def sincronizar_reserva(
    datos: SincronizarReservaRequest,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Vincula manualmente o por parsing un código de confirmación / PNR al itinerario."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.sincronizar_reserva(datos)
        return {
            "message": "Reserva sincronizada y vinculada al itinerario correctamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except ReservaDuplicadaError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Reserva ya vinculada previamente (idempotencia)",
                "data": {
                    "codigo_error": "RESERVA_DUPLICADA",
                    "detalle": str(e),
                    "reserva_existente": e.reserva_existente,
                },
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Error al sincronizar la reserva",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── POST /api/v1/integraciones/webhooks/{proveedor}/firmar ────
@router.post("/webhooks/{proveedor}/firmar")
async def generar_firma_webhook_prueba(
    proveedor: str,
    request: Request,
    cuerpo: dict = Body(...),
):
    """Genera el valor exacto de X-Signature (HMAC-SHA256) para probar el webhook."""
    cuerpo_raw = await request.body()
    prov_limpio = proveedor.strip().upper().replace(".", "_")
    firma = service._calcular_firma_hmac(prov_limpio, cuerpo_raw)
    return {
        "proveedor": prov_limpio,
        "x_signature": firma,
        "success": True,
    }


# ── POST /api/v1/integraciones/webhooks/{proveedor} ───────────
@router.post("/webhooks/{proveedor}")
async def recibir_webhook_proveedor(
    proveedor: str,
    request: Request,
    x_signature: Optional[str] = Header(default=None, alias="X-Signature"),
    cuerpo: Optional[WebhookReservaPayload] = Body(default=None),
):
    """Recibe confirmaciones asíncronas de proveedores externos validando HMAC-SHA256."""
    cuerpo_raw = await request.body()
    try:
        service.verificar_firma_webhook(proveedor, x_signature, cuerpo_raw)
        cuerpo_json = await request.json()
        payload = WebhookReservaPayload(**cuerpo_json)
        resultado = service.procesar_webhook(proveedor, payload)
        return {
            "message": "Reserva procesada y vinculada al itinerario correctamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except FirmaWebhookInvalidaError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "message": "Fallo en la autenticación de la solicitud entrante",
                "data": {
                    "codigo_error": "FIRMA_WEBHOOK_INVALIDA",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except ReservaDuplicadaError as e:
        return {
            "message": "Reserva ya procesada previamente (respuesta idempotente)",
            "data": e.reserva_existente,
            "success": True,
        }
    except ValidationError as e:
        errores = [
            err.get("msg", "").replace("Value error, ", "")
            for err in e.errors()
        ]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Payload de webhook inválido",
                "data": {"errores": errores},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Error al procesar el webhook",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/integraciones/resiliencia/circuit-breaker ───
@router.patch("/resiliencia/circuit-breaker")
def configurar_circuit_breaker(
    proveedor: str = Query(..., description="Proveedor externo (ej. SKYSCANNER, AMADEUS)"),
    degradado: bool = Query(..., description="True para abrir circuito y simular fallo/timeout"),
):
    """Simula o restaura el estado degradado de un proveedor para probar el Circuit Breaker."""
    return {
        "message": "Estado de Circuit Breaker actualizado",
        "data": service.configurar_circuit_breaker(proveedor, degradado),
        "success": True,
    }