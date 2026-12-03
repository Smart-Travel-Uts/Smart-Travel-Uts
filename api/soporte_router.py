# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

import base64
import json
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from domain.soporte import (
    ChatResponse,
    ErrorSoporteResponse,
    HistorialTicketsResponse,
    MensajeChatCreate,
    TicketCreadoResponse,
    TicketCreate,
)
from repository.soporte_repository import soporte_repository
from services.soporte_service import (
    AccesoDenegadoError,
    MotorIANoDisponibleError,
    SoporteService,
)

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/soporte",
    tags=["Soporte y Asistencia"],
)

# Esquema HTTPBearer para que Swagger muestre el botón "Authorize" con Bearer token
seguridad_bearer = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = SoporteService(repo=soporte_repository)


def _extraer_usuario_desde_credenciales(
    credentials: Optional[HTTPAuthorizationCredentials],
) -> str:
    """Extrae el usuario desde las credenciales HTTPBearer (JWT o token de prueba)."""
    if not credentials or credentials.scheme.lower() != "bearer":
        return ""

    token = (credentials.credentials or "").strip()
    if not token:
        return ""

    partes = token.split(".")
    if len(partes) == 3:
        try:
            payload_b64 = partes[1] + "=" * (-len(partes[1]) % 4)
            payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
            return str(payload.get("sub") or payload.get("id_usuario") or "")
        except Exception:
            return ""

    return token


# ── POST /api/v1/soporte/chat ─────────────────────────────────
@router.post(
    "/chat",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorSoporteResponse},
        403: {"model": ErrorSoporteResponse},
        503: {"model": ErrorSoporteResponse},
    },
)
def enviar_mensaje_chat(
    datos: MensajeChatCreate,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(seguridad_bearer),
):
    """Envía un mensaje al chatbot de asistencia manteniendo el contexto de sesión."""
    usuario = _extraer_usuario_desde_credenciales(credentials)
    if not usuario:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
            content=ErrorSoporteResponse(
                message="No autenticado. Se requiere un token JWT en la cabecera Authorization.",
                data={"errores": ["Token de autenticación ausente o inválido."]},
            ).model_dump(),
        )

    if datos.id_usuario != usuario:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=ErrorSoporteResponse(
                message="Acceso denegado por políticas de privacidad y control de roles",
                data={"errores": ["El usuario autenticado no coincide con id_usuario."]},
            ).model_dump(),
        )

    try:
        return service.enviar_mensaje_chat(datos)
    except MotorIANoDisponibleError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ErrorSoporteResponse(
                message=str(e),
                data={"fallback_endpoint": "/api/v1/soporte/tickets"},
            ).model_dump(),
        )
    except ValueError as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ErrorSoporteResponse(
                message="Error en la validación de los datos del chat",
                data={"errores": [str(e)]},
            ).model_dump(),
        )


# ── POST /api/v1/soporte/tickets ──────────────────────────────
@router.post(
    "/tickets",
    response_model=TicketCreadoResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorSoporteResponse},
        401: {"model": ErrorSoporteResponse},
        403: {"model": ErrorSoporteResponse},
    },
)
def crear_ticket(
    datos: TicketCreate,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(seguridad_bearer),
):
    """Crea un ticket de soporte con clasificación automática de prioridad y departamento."""
    usuario = _extraer_usuario_desde_credenciales(credentials)
    if not usuario:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
            content=ErrorSoporteResponse(
                message="No autenticado. Se requiere un token JWT en la cabecera Authorization.",
                data={"errores": ["Token de autenticación ausente o inválido."]},
            ).model_dump(),
        )

    if datos.id_usuario != usuario:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=ErrorSoporteResponse(
                message="Acceso denegado por políticas de privacidad y control de roles",
                data={"errores": ["No puede crear tickets a nombre de otro usuario."]},
            ).model_dump(),
        )

    try:
        return service.crear_ticket(datos)
    except ValueError as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ErrorSoporteResponse(
                message="Error en la validación de los datos del ticket",
                data={"errores": [str(e)]},
            ).model_dump(),
        )


# ── GET /api/v1/soporte/tickets?id_usuario=... ────────────────
@router.get(
    "/tickets",
    response_model=HistorialTicketsResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorSoporteResponse},
        403: {"model": ErrorSoporteResponse},
    },
)
def listar_tickets(
    id_usuario: str = Query(..., description="ID del usuario a consultar"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(seguridad_bearer),
):
    """Consulta el historial de tickets del usuario autenticado."""
    usuario = _extraer_usuario_desde_credenciales(credentials)
    if not usuario:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
            content=ErrorSoporteResponse(
                message="No autenticado. Se requiere un token JWT en la cabecera Authorization.",
                data={"errores": ["Token de autenticación ausente o inválido."]},
            ).model_dump(),
        )

    try:
        return service.listar_tickets_usuario(
            id_usuario_solicitado=id_usuario,
            id_usuario_autenticado=usuario,
        )
    except AccesoDenegadoError as e:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=ErrorSoporteResponse(
                message="Acceso denegado por políticas de privacidad y control de roles",
                data={"errores": [str(e)]},
            ).model_dump(),
        )