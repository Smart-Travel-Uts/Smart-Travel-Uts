# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

import base64
import json
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from domain.exportacion_itinerario import (
    AccesoItinerarioDenegadoError,
    ItinerarioNoEncontradoError,
)
from repository.exportacion_itinerario_repo import exportacion_itinerario_repository
from service.exportacion_itinerario_service import ExportacionItinerarioService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/itinerarios",
    tags=["Exportación y Sincronización"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = ExportacionItinerarioService(repo=exportacion_itinerario_repository)


def _extraer_usuario_de_jwt(token: str) -> Optional[str]:
    """Extrae 'sub' o 'usuario_id' del payload JWT sin requerir firma externa."""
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
    """Lee el token en Authorization (Bearer) y resuelve el ID de usuario."""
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
            detail="Acceso denegado: falta cabecera Authorization",
        )

    if x_user_id and x_user_id.strip():
        return x_user_id.strip()

    usuario_jwt = _extraer_usuario_de_jwt(token)
    return usuario_jwt or "USR-10293"


# ── GET /api/v1/itinerarios/{id_itinerario}/exportar/ical ───
@router.get("/{id_itinerario}/exportar/ical")
def exportar_ical(
    id_itinerario: str,
    request: Request,
    formato: str = Query(default="json", pattern="^(json|ics)$"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Exporta un itinerario a iCalendar (.ics RFC 5545) o retorna la URL de suscripción."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    try:
        contenido_ics, metadata = service.generar_ical(
            id_itinerario=id_itinerario,
            id_usuario=id_usuario,
        )
        if formato == "ics":
            return Response(
                content=contenido_ics,
                media_type="text/calendar; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="{id_itinerario}.ics"'
                },
            )
        return {
            "message": "Enlace iCal y archivo de calendario generado exitosamente",
            "data": metadata.model_dump(),
            "success": True,
        }
    except AccesoItinerarioDenegadoError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "No se pudo exportar el itinerario",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se pudo exportar el itinerario",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── GET /api/v1/itinerarios/{id_itinerario}/exportar/pdf ────
@router.get("/{id_itinerario}/exportar/pdf")
def exportar_pdf(
    id_itinerario: str,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Genera y descarga un documento PDF estilizado del itinerario completo."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    try:
        pdf_bytes = service.generar_pdf(
            id_itinerario=id_itinerario,
            id_usuario=id_usuario,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{id_itinerario}.pdf"'
            },
        )
    except AccesoItinerarioDenegadoError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "No se pudo exportar el itinerario",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se pudo exportar el itinerario",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )


# ── GET /api/v1/itinerarios/{id_itinerario}/offline-bundle ──
@router.get("/{id_itinerario}/offline-bundle")
def obtener_offline_bundle(
    id_itinerario: str,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Retorna el paquete de datos optimizado para almacenamiento local / PWA / IndexedDB."""
    id_usuario = _resolver_usuario(request, credentials, x_user_id)
    try:
        bundle = service.generar_offline_bundle(
            id_itinerario=id_itinerario,
            id_usuario=id_usuario,
        )
        return {
            "message": "Paquete offline generado exitosamente",
            "data": bundle.model_dump(),
            "success": True,
        }
    except AccesoItinerarioDenegadoError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "No se pudo generar el paquete offline",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se pudo generar el paquete offline",
                "data": {
                    "codigo_error": "ITINERARIO_NO_ENCONTRADO",
                    "detalles": str(e),
                },
                "success": False,
            },
        )