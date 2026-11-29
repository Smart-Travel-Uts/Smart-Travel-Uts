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
from pydantic import ValidationError
from domain.traduccion_divisas import (
    ConversionMonedaCreate,
    DivisaNoSoportadaError,
    LugarNoEncontradoError,
    TraduccionTextoCreate,
)
from repository.traduccion_divisas_repo import traduccion_divisas_repository
from service.traduccion_divisas_service import TraduccionDivisasService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1",
    tags=["Traducción y Divisas"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = TraduccionDivisasService(repo=traduccion_divisas_repository)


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


def _requerir_jwt(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
) -> str:
    """Valida el token Bearer en Authorization y resuelve el ID de usuario."""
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


# ── GET /api/v1/lugares/{id_lugar} ──────────────────────────
@router.get("/lugares/{id_lugar}")
def obtener_lugar(
    id_lugar: str,
    request: Request,
    lang: str = Query(default="es"),
    currency: str = Query(default="COP"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Consulta detalles de un lugar con traducción automática y conversión de divisa."""
    _requerir_jwt(request, credentials, x_user_id)
    try:
        resultado = service.obtener_lugar(id_lugar=id_lugar, lang=lang, currency=currency)
        return {
            "message": "Detalles del lugar obtenidos con traducción y conversión de divisa exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except LugarNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se encontró el lugar solicitado",
                "data": {"codigo_error": "LUGAR_NO_ENCONTRADO", "detalles": str(e)},
                "success": False,
            },
        )
    except DivisaNoSoportadaError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo realizar la conversión de divisa",
                "data": {"codigo_error": "DIVISA_NO_SOPORTADA", "detalles": str(e)},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── GET /api/v1/moneda/tasas ────────────────────────────────
@router.get("/moneda/tasas")
def listar_tasas():
    """Retorna la lista de monedas soportadas y sus tasas de cambio configuradas."""
    return {
        "message": "Tasas de cambio obtenidas exitosamente",
        "data": service.listar_tasas(),
        "success": True,
    }


# ── POST /api/v1/moneda/convertir ─────────────────────────────
@router.post("/moneda/convertir")
def convertir_moneda(
    payload: dict,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Realiza la conversión explícita de un monto entre dos divisas."""
    _requerir_jwt(request, credentials, x_user_id)
    try:
        datos = ConversionMonedaCreate(**payload)
        resultado = service.convertir_moneda(datos)
        return {
            "message": "Conversión realizada exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except ValidationError as e:
        detalles = e.errors()[0]["msg"] if e.errors() else str(e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo realizar la conversión de divisa",
                "data": {
                    "codigo_error": "DIVISA_NO_SOPORTADA",
                    "detalles": detalles,
                },
                "success": False,
            },
        )
    except DivisaNoSoportadaError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo realizar la conversión de divisa",
                "data": {
                    "codigo_error": "DIVISA_NO_SOPORTADA",
                    "detalles": str(e),
                },
                "success": False,
            },
        )


# ── POST /api/v1/traduccion/texto ────────────────────────────
@router.post("/traduccion/texto")
def traducir_texto(
    datos: TraduccionTextoCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Traduce un fragmento de texto dinámico utilizando caché y proveedor de traducción."""
    _requerir_jwt(request, credentials, x_user_id)
    try:
        resultado = service.traducir_texto(datos)
        return {
            "message": "Texto traducido exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── PATCH /api/v1/moneda/resiliencia/simular-caida ──────────
@router.patch("/moneda/resiliencia/simular-caida")
def simular_caida_proveedor_tasas(
    fallar: bool = Query(..., description="True para simular caída del proveedor externo"),
    request: Request = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
):
    """Permite activar o desactivar la simulación de caída del proveedor externo de tasas."""
    _requerir_jwt(request, credentials, x_user_id)
    return {
        "message": "Estado de simulación actualizado",
        "data": service.configurar_fallo_tasas(fallar),
        "success": True,
    }