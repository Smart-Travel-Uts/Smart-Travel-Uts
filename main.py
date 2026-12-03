from fastapi import FastAPI
from api.catalogo_router import router as catalogo_router
from api.parametro_router import router as parametro_router
from api.regla_comercial_router import router as regla_comercial_router
from api.usuario_router import router as usuario_router
from api.perfil_router import router as perfil_router
from api.notificacion_router import router as notificacion_router
from api.vuelo_router import router as vuelo_router
from api.oferta_vuelo_router import router as oferta_vuelo_router
from api.estado_vuelo_router import router as estado_vuelo_router
from api.hospedaje_router import router as hospedaje_router
from api.navegacion_router import router as navegacion_router
from api.transporte_router import router as transporte_router
from api.itinerario_router import router as itinerario_router
from api.clima_router import router as clima_router
from api.colaboracion_router import router as colaboracion_router
from api.resena_router import router as resena_router
from api.alertas_notificaciones_router import router as alertas_notificaciones_router
from api.exportacion_itinerario_router import router as exportacion_itinerario_router
from api.traduccion_divisas_router import router as traduccion_divisas_router
from api.integracion_reservas_router import router as integracion_reservas_router
from api.gamificacion_router import router as gamificacion_router
from api.sostenibilidad_router import router as sostenibilidad_router
from api.pagos_router import router as pagos_router
from api.recomendaciones_router import router as recomendaciones_router
from api.servicios_cercanos_api import router as servicios_cercanos_router
from api.presupuesto_router import router as presupuesto_router
from api.soporte_router import router as soporte_router


app = FastAPI(title="Web Services API", version="1.0.0")
app.include_router(catalogo_router)
app.include_router(parametro_router)
app.include_router(regla_comercial_router)
app.include_router(usuario_router)
app.include_router(perfil_router)
app.include_router(notificacion_router)
app.include_router(vuelo_router)
app.include_router(oferta_vuelo_router)
app.include_router(estado_vuelo_router)
app.include_router(hospedaje_router)
app.include_router(navegacion_router)
app.include_router(transporte_router)
app.include_router(colaboracion_router)
app.include_router(itinerario_router)
app.include_router(clima_router)
app.include_router(resena_router)
app.include_router(alertas_notificaciones_router)
app.include_router(exportacion_itinerario_router)
app.include_router(traduccion_divisas_router)
app.include_router(integracion_reservas_router)
app.include_router(gamificacion_router)
app.include_router(sostenibilidad_router)
app.include_router(pagos_router)
app.include_router(recomendaciones_router)
app.include_router(servicios_cercanos_router)
app.include_router(presupuesto_router)
app.include_router(soporte_router)


@app.get("/")
def read_root():
    return {"message": "¡Servidor activo y funcionando correctamente!"}

@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "version": "1.0.0",
        "environment": "development"
    }
