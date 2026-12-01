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
from domain.gamificacion import (
    CanjeRecompensaCreate,
    EventoDuplicadoError,
    EventoGamificacionCreate,
    RecompensaNoDisponibleError,
    SaldoInsuficienteError,
)
from repository.gamificacion_repo import gamificacion_repository
from service.gamificacion_service import GamificacionService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/gamificacion",
    tags=["Gamificación"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = GamificacionService(repo=gamificacion_repository)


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


# ── GET /api/v1/gamificacion/resumen ──────────────────────────
@router.get("/resumen")
def obtener_resumen(
    request: Request,
    id_usuario: str = Query(default="USR-8831", description="ID del viajero"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Obtiene los puntos, nivel y progreso general de gamificación del usuario."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.obtener_resumen(id_usuario=id_usuario)
        return {
            "message": "Resumen de gamificación obtenido exitosamente",
            "data": resultado,
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── GET /api/v1/gamificacion/medallas ─────────────────────────
@router.get("/medallas")
def listar_medallas(
    request: Request,
    id_usuario: str = Query(default="USR-8831", description="ID del viajero"),
    estado: Optional[str] = Query(
        default=None, description="Filtrar por estado: desbloqueadas | bloqueadas"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Consulta el listado completo de medallas, filtrando por estado y progreso."""
    _requerir_jwt(request, credentials)
    try:
        medallas = service.listar_medallas(id_usuario=id_usuario, estado=estado)
        return {
            "message": "Listado de medallas obtenido exitosamente",
            "data": {
                "medallas": [m.model_dump() for m in medallas],
            },
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── POST /api/v1/gamificacion/recompensas/canjear ─────────────
@router.post("/recompensas/canjear")
def canjear_recompensa(
    datos: CanjeRecompensaCreate,
    request: Request,
    id_usuario: str = Query(default="USR-8831", description="ID del viajero"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Procesa el canje de puntos acumulados por un cupón o recompensa del catálogo."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.canjear_recompensa(id_usuario=id_usuario, datos=datos)
        return {
            "message": "Recompensa canjeada exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except SaldoInsuficienteError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo completar el canje de la recompensa",
                "data": {
                    "codigo_error": "SALDO_PUNTOS_INSUFICIENTE",
                    "detalles": str(e),
                },
                "success": False,
            },
        )
    except RecompensaNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "No se pudo completar el canje de la recompensa",
                "data": {
                    "codigo_error": e.codigo_error,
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


# ── GET /api/v1/gamificacion/puntos/historial ─────────────────
@router.get("/puntos/historial")
def obtener_historial_puntos(
    request: Request,
    id_usuario: str = Query(default="USR-8831", description="ID del viajero"),
    pagina: int = Query(default=1, ge=1, description="Número de página"),
    tamano: int = Query(default=10, ge=1, le=100, description="Registros por página"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Retorna el historial paginado de ingresos y egresos de puntos."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.obtener_historial_puntos(
            id_usuario=id_usuario, pagina=pagina, tamano=tamano
        )
        return {
            "message": "Historial de puntos obtenido exitosamente",
            "data": resultado,
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── POST /api/v1/gamificacion/eventos ─────────────────────────
@router.post("/eventos")
def procesar_evento_gamificacion(
    evento: EventoGamificacionCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Procesa eventos del sistema de forma idempotente para asignar XP, puntos y medallas."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.procesar_evento(evento=evento)
        return {
            "message": "Evento de gamificación procesado exitosamente",
            "data": resultado,
            "success": True,
        }
    except EventoDuplicadoError as e:
        return {
            "message": "Evento ya procesado previamente (respuesta idempotente)",
            "data": e.evento_existente,
            "success": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )