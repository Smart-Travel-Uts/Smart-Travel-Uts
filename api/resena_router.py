# ─────────────────────────────────────────────────────────────
# CAPA API — rutas HTTP con FastAPI
# Solo recibe peticiones y llama al servicio.
# Aquí NO hay lógica de negocio.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Header, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from domain.resena import ResenaCreate, ResenaResponse, ResenaUpdate, TipoEntidadResena
from repository.resena_repository import resena_repository
from service.resena_service import (
    ContenidoNoPermitidoError,
    PermisoResenaError,
    ResenaDuplicadaError,
    ResenaNoEncontradaError,
    ResenaService,
    ServicioResenasNoDisponibleError,
)

# Crear el router con prefijo y etiqueta para la documentación
router = APIRouter(
    prefix="/api/v1/resenas",
    tags=["Reseñas y Calificaciones"],
)

# Instanciar el servicio con inyección del repositorio
service = ResenaService(repo=resena_repository)


def _resolver_usuario(
    request: Request,
    authorization: Optional[str] = None,
    x_user_id: Optional[str] = None,
    x_user_name: Optional[str] = None,
    x_user_role: Optional[str] = None,
) -> tuple[str, str, bool]:
    auth = authorization or request.headers.get("authorization")
    if not auth or not auth.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Acceso denegado: falta cabecera Authorization",
        )

    uid = x_user_id or request.headers.get("x-user-id")
    uname = x_user_name or request.headers.get("x-user-name")
    urole = x_user_role or request.headers.get("x-user-role")

    id_usuario = (uid or "").strip() or "USR-8831"
    nombre = (uname or "").strip() or "Samuel Gonzalez"
    es_admin = (urole or "").strip().upper() == "ADMIN"
    return id_usuario, nombre, es_admin


# ── POST /api/v1/resenas ──────────────────────────────────────
@router.post("", status_code=status.HTTP_201_CREATED)
def crear_resena(
    datos: ResenaCreate,
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
    x_user_name: Optional[str] = Header(default=None, alias="x-user-name"),
    x_user_role: Optional[str] = Header(default=None, alias="x-user-role"),
):
    """Crea una reseña para una entidad (POI, VUELO, RUTA_TRANSPORTE, DESTINO)."""
    id_usuario, nombre, _ = _resolver_usuario(
        request=request,
        authorization=authorization,
        x_user_id=x_user_id,
        x_user_name=x_user_name,
        x_user_role=x_user_role,
    )
    try:
        creada: ResenaResponse = service.crear(
            datos=datos,
            id_usuario=id_usuario,
            nombre_usuario=nombre,
        )
        return {
            "message": "Reseña registrada y publicada exitosamente",
            "data": creada.model_dump(),
            "success": True,
        }
    except ResenaDuplicadaError as e:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "message": "Conflicto de publicación",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except (ValueError, ContenidoNoPermitidoError) as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "message": "Error de validación",
                "data": {"errores": [str(e)]},
                "success": False,
            },
        )
    except ServicioResenasNoDisponibleError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "message": str(e),
                "success": False,
            },
        )


# ── GET /api/v1/resenas ───────────────────────────────────────
@router.get("", status_code=status.HTTP_200_OK)
def listar_resenas(
    id_entidad: str = Query(..., min_length=1),
    tipo_entidad: TipoEntidadResena = Query(...),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    orden: str = Query("recientes"),
):
    """Consulta reseñas paginadas y el resumen de calificaciones de una entidad."""
    try:
        resultado = service.listar_por_entidad(
            id_entidad=id_entidad,
            tipo_entidad=tipo_entidad,
            page=page,
            limit=limit,
            orden=orden,
        )
        return {
            "message": "Reseñas obtenidas exitosamente",
            "data": resultado,
            "success": True,
        }
    except ServicioResenasNoDisponibleError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "message": str(e),
                "success": False,
            },
        )


# ── GET /api/v1/resenas/{id_resena} ───────────────────────────
@router.get("/{id_resena}", response_model=ResenaResponse)
def obtener_resena(id_resena: str):
    """Retorna una reseña por su ID."""
    try:
        return service.obtener(id_resena)
    except ResenaNoEncontradaError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except ServicioResenasNoDisponibleError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )


# ── PUT /api/v1/resenas/{id_resena} ───────────────────────────
@router.put("/{id_resena}", status_code=status.HTTP_200_OK)
def actualizar_resena(
    id_resena: str,
    datos: ResenaUpdate,
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
    x_user_name: Optional[str] = Header(default=None, alias="x-user-name"),
    x_user_role: Optional[str] = Header(default=None, alias="x-user-role"),
):
    """Actualiza una reseña existente (solo el autor)."""
    id_usuario, _, _ = _resolver_usuario(
        request=request,
        authorization=authorization,
        x_user_id=x_user_id,
        x_user_name=x_user_name,
        x_user_role=x_user_role,
    )
    try:
        actualizada = service.actualizar(
            id_resena=id_resena,
            datos=datos,
            id_usuario=id_usuario,
        )
        return {
            "message": "Reseña actualizada exitosamente",
            "data": actualizada.model_dump(),
            "success": True,
        }
    except ResenaNoEncontradaError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except PermisoResenaError as e:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"message": str(e), "success": False},
        )
    except (ValueError, ContenidoNoPermitidoError) as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"message": str(e), "success": False},
        )
    except ServicioResenasNoDisponibleError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"message": str(e), "success": False},
        )


# ── DELETE /api/v1/resenas/{id_resena} ────────────────────────
@router.delete("/{id_resena}", status_code=status.HTTP_200_OK)
def eliminar_resena(
    id_resena: str,
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_user_id: Optional[str] = Header(default=None, alias="x-user-id"),
    x_user_name: Optional[str] = Header(default=None, alias="x-user-name"),
    x_user_role: Optional[str] = Header(default=None, alias="x-user-role"),
):
    """Elimina una reseña por ID (autor o administrador)."""
    id_usuario, _, es_admin = _resolver_usuario(
        request=request,
        authorization=authorization,
        x_user_id=x_user_id,
        x_user_name=x_user_name,
        x_user_role=x_user_role,
    )
    try:
        data = service.eliminar(
            id_resena=id_resena,
            id_usuario=id_usuario,
            es_admin=es_admin,
        )
        return {
            "message": "Reseña eliminada exitosamente",
            "data": data,
            "success": True,
        }
    except ResenaNoEncontradaError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except PermisoResenaError as e:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"message": str(e), "success": False},
        )
    except ServicioResenasNoDisponibleError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"message": str(e), "success": False},
        )