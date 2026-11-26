import importlib
import pkgutil
from fastapi import APIRouter

api_router = APIRouter()

for _, module_name, _ in pkgutil.iter_modules(__path__):
    if not module_name.startswith("_"):
        module = importlib.import_module(f"{__name__}.{module_name}")
        if hasattr(module, "router"):
            api_router.include_router(module.router)
