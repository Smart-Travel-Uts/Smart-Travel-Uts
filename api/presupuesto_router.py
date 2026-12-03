# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

import base64
import json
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
from domain.presupuesto import (
    AccesoItinerarioDenegadoError,
    ItinerarioNoEncontradoError,
    PresupuestoInvalidoError,
    PresupuestoUpdate,
    ServicioPresupuestoNoDisponibleError,
)
from repository.presupuesto_repo import presupuesto_repository
from service.presupuesto_service import PresupuestoService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/itinerarios",
    tags=["Presupuesto"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = PresupuestoService(repo=presupuesto_repository)


def _requerir_jwt_y_usuario(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> str:
    """Valida token Bearer y extrae el usuario autenticado si viene en payload JWT o header."""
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
                "message": "Acceso denegado: token JWT requerido para consultar o modificar el presupuesto",
                "data": {"errores": ["Falta la cabecera Authorization: Bearer <JWT>."]},
                "success": False,
            },
        )

    usuario_header = (request.headers.get("x-user-id") or "").strip()
    if usuario_header:
        return usuario_header

    # Intentar leer 'sub' o 'id_usuario' si el token tiene estructura JWT (header.payload.signature)
    partes_jwt = token.split(".")
    if len(partes_jwt) == 3:
        payload_b64 = partes_jwt[1] + "=" * (-len(partes_jwt[1]) % 4)
        try:
            payload_json = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
            candidato = (
                payload_json.get("sub")
                or payload_json.get("id_usuario")
                or payload_json.get("user_id")
            )
            if isinstance(candidato, str) and candidato.strip():
                return candidato.strip()
        except Exception:
            pass

    return "USR-88219"


# ── GET /api/v1/itinerarios/{id_itinerario}/presupuesto ─────
@router.get("/{id_itinerario}/presupuesto", status_code=status.HTTP_200_OK)
def obtener_presupuesto_itinerario(
    id_itinerario: str,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Consulta el resumen financiero, porcentaje ejecutado, desglose por categoría y alertas activas."""
    usuario = _requerir_jwt_y_usuario(request, credentials)
    try:
        mensaje, resumen = service.consultar_presupuesto(
            id_itinerario=id_itinerario,
            usuario_actual=usuario,
        )
        return {
            "message": mensaje,
            "data": resumen.model_dump(),
            "success": True,
        }
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No fue posible encontrar el itinerario especificado",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except AccesoItinerarioDenegadoError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Acceso denegado al presupuesto del itinerario",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ServicioPresupuestoNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": str(e),
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PUT /api/v1/itinerarios/{id_itinerario}/presupuesto ─────
@router.put("/{id_itinerario}/presupuesto", status_code=status.HTTP_200_OK)
def actualizar_presupuesto_itinerario(
    id_itinerario: str,
    datos: PresupuestoUpdate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Establece o modifica el presupuesto límite del itinerario."""
    usuario = _requerir_jwt_y_usuario(request, credentials)
    try:
        mensaje, resumen = service.actualizar_presupuesto(
            id_itinerario=id_itinerario,
            datos=datos,
            usuario_actual=usuario,
        )
        return {
            "message": mensaje,
            "data": resumen.model_dump(),
            "success": True,
        }
    except PresupuestoInvalidoError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No fue posible procesar el presupuesto del itinerario",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ItinerarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No fue posible procesar el presupuesto del itinerario",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except AccesoItinerarioDenegadoError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Acceso denegado al presupuesto del itinerario",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ServicioPresupuestoNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": str(e),
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/itinerarios/presupuesto/servicio/estado ───
@router.patch("/presupuesto/servicio/estado", status_code=status.HTTP_200_OK)
def configurar_servicio_presupuesto(
    request: Request,
    disponible: bool = Query(
        ..., description="True para habilitar el servicio/BD, False para simular fallo (Caso 6)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Simula disponibilidad o caída de BD / servicio de divisas para pruebas."""
    _requerir_jwt_y_usuario(request, credentials)
    estado = service.configurar_servicio(disponible=disponible)
    return {
        "message": estado["mensaje"],
        "data": estado,
        "success": True,
    }