from fastapi import APIRouter

from app.api.v1.endpoints import auth, clients, equipment, maintenance, orders, users

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(clients.router, prefix="/clients", tags=["Clients"])
api_router.include_router(equipment.router, prefix="/equipment", tags=["Equipment"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders"])
api_router.include_router(maintenance.router, prefix="/maintenance", tags=["Maintenance"])
