# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

import base64
import json
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from domain.alertas_notificaciones import (
    DispositivoCreate,
    EventoNotificacionCreate,
    NotificacionNoEncontradaError,
    PreferenciasUpdate,
    TokenInvalidoError,
)
from service.alertas_notificaciones_service import AlertasNotificacionesService
from repository.alertas_notificaciones_repo import alertas_notificaciones_repository

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/notificaciones",
    tags=["Notificaciones"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = AlertasNotificacionesService(repo=alertas_notificaciones_repository)


def _extraer_usuario_de_jwt(token: str) -> Optional[str]:
    """Intenta leer 'sub' o 'usuario_id' del payload del JWT (sin requerir firma externa)."""
    partes = token.split(".")
    if len(partes) != 3:
        return None
    payload_b64 = partes[1]
    payload_b64 += "=" * ((4 - len(payload_b64) % 4) % 4)
    try:
        payload_bytes = base64.urlsafe_b64decode(payload_b64.encode("utf-8"))
        payload = json.loads(payload_bytes.decode("utf-8"))
        usuario_claim = payload.get("sub") or payload.get("usuario_id")
        if isinstance(usuario_claim, str) and usuario_claim.strip():
            return usuario_claim.strip()
    except Exception:
        return None
    return None


def _resolver_usuario(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
) -> str:
    """Lee el token desde el header Authorization (Bearer) y resuelve el ID de usuario."""
    auth_header = request.headers.get("authorization") or ""
    token = ""

    if credentials and credentials.credentials:
        token = credentials.credentials.strip()
    elif auth_header.strip():
        partes = auth_header.strip().split(" ", 1)
        token = partes[1].strip() if len(partes) == 2 and partes[0].lower() == "bearer" else partes[0].strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acceso denegado: falta cabecera Authorization",
        )

    if x_user_id and x_user_id.strip():
        return x_user_id.strip()

    usuario_jwt = _extraer_usuario_de_jwt(token)
    return usuario_jwt or "USR-8831"


# ── GET /api/v1/notificaciones ────────────────────────────────
@router.get("")
def listar_notificaciones(
    request: Request,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Lista las notificaciones recibidas por el usuario autenticado."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    data = service.listar_historial(id_usuario=id_usuario, page=page, limit=limit)
    return {
        "message": "Notificaciones del usuario obtenidas exitosamente",
        "data": data.model_dump(),
        "success": True,
    }


# ── PATCH /api/v1/notificaciones/{id_notificacion}/leer ───────
@router.patch("/{id_notificacion}/leer")
def marcar_notificacion_leida(
    id_notificacion: str,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Marca una notificación específica como leída."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    try:
        resultado = service.marcar_como_leida(
            id_usuario=id_usuario,
            id_notificacion=id_notificacion,
        )
        return {
            "message": "Notificación marcada como leída",
            "data": resultado,
            "success": True,
        }
    except NotificacionNoEncontradaError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


# ── POST /api/v1/notificaciones/dispositivos ──────────────────
@router.post("/dispositivos", status_code=status.HTTP_201_CREATED)
def registrar_dispositivo(
    datos: DispositivoCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Vincula un token FCM/APNs de un dispositivo al usuario actual."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    try:
        resultado = service.registrar_dispositivo(id_usuario=id_usuario, datos=datos)
        return {
            "message": "Dispositivo registrado exitosamente",
            "data": resultado,
            "success": True,
        }
    except (TokenInvalidoError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo registrar el dispositivo para notificaciones PUSH",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/notificaciones/preferencias ─────────────────
@router.patch("/preferencias")
def actualizar_preferencias(
    datos: PreferenciasUpdate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Configura la activación o desactivación de canales y categorías."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    actualizadas = service.actualizar_preferencias(id_usuario=id_usuario, datos=datos)
    return {
        "message": "Preferencias de notificación actualizadas exitosamente",
        "data": actualizadas.model_dump(),
        "success": True,
    }


# ── POST /api/v1/notificaciones/eventos ───────────────────────
@router.post("/eventos", status_code=status.HTTP_200_OK)
def despachar_evento(
    datos: EventoNotificacionCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Procesa un evento de dominio y despacha la notificación correspondiente."""
    _resolver_usuario(request, credentials, x_user_id)
    try:
        notificacion = service.despachar_evento(evento=datos)
        return {
            "message": "Evento procesado y notificación despachada",
            "data": notificacion.model_dump(),
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )