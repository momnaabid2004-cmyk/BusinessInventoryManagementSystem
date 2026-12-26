from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, catalog, chat, purchasing, sales

api_router = APIRouter(prefix="/api/v1")
for module in (auth, chat, catalog, sales, purchasing, admin):
    api_router.include_router(module.router)
