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
from domain.recomendaciones import (
    FeedbackCreate,
    MotorIANoDisponibleError,
    UsuarioNoEncontradoError,
)
from repository.recomendaciones_repo import recomendaciones_repository
from service.recomendaciones_service import RecomendacionesService

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/recomendaciones",
    tags=["Recomendaciones"],
)

# Esquema Bearer para que Swagger UI envíe Authorization: Bearer <token>
security = HTTPBearer(auto_error=False)

# Instanciar el servicio con inyección del repositorio
service = RecomendacionesService(repo=recomendaciones_repository)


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
                "message": "Acceso denegado: token JWT requerido para acceder al motor de recomendaciones",
                "data": {"errores": ["Falta la cabecera Authorization: Bearer <JWT>."]},
                "success": False,
            },
        )
    return token


# ── GET /api/v1/recomendaciones/personalizadas ──────────────
@router.get("/personalizadas")
def obtener_recomendaciones_personalizadas(
    request: Request,
    id_usuario: str = Query(..., description="Identificador del usuario (ej. USR-88219)"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Retorna recomendaciones personalizadas con puntaje de afinidad para el usuario."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.obtener_personalizadas(id_usuario=id_usuario)
        return {
            "message": "Recomendaciones personalizadas obtenidas exitosamente",
            "data": resultado.model_dump(),
            "success": True,
        }
    except UsuarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se encontró el perfil de usuario especificado",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except MotorIANoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Motor de recomendaciones IA temporalmente fuera de servicio",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Parámetro de consulta inválido",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── POST /api/v1/recomendaciones/feedback ─────────────────────
@router.post("/feedback", status_code=status.HTTP_200_OK)
def registrar_feedback(
    datos: FeedbackCreate,
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Registra una interacción de retroalimentación para calibrar el modelo."""
    _requerir_jwt(request, credentials)
    try:
        resultado = service.registrar_feedback(datos)
        return {
            "message": "Feedback registrado correctamente para ajuste del modelo",
            "data": resultado.model_dump(),
            "success": True,
        }
    except UsuarioNoEncontradoError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "message": "No se encontró el perfil de usuario especificado",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except MotorIANoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Motor de recomendaciones IA temporalmente fuera de servicio",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "No se pudo registrar el feedback",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )


# ── PATCH /api/v1/recomendaciones/motor/estado ────────────────
@router.patch("/motor/estado")
def configurar_motor_ia(
    request: Request,
    disponible: bool = Query(
        ..., description="True para habilitar el motor IA, False para simular fallo (Caso 7)"
    ),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Simula disponibilidad o caída del motor de recomendaciones IA para pruebas."""
    _requerir_jwt(request, credentials)
    estado = service.configurar_motor_ia(disponible=disponible)
    return {
        "message": estado["mensaje"],
        "data": estado,
        "success": True,
    }


# ── GET /api/v1/recomendaciones/feedbacks ─────────────────────
@router.get("/feedbacks")
def listar_feedbacks(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Retorna los registros de feedback almacenados en memoria."""
    _requerir_jwt(request, credentials)
    return {
        "message": "Feedbacks obtenidos exitosamente",
        "data": service.listar_feedbacks(),
        "success": True,
    }