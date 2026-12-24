from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.api import admin, auth, query

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0", # TODO: Update version when releasing new versions
)

# app.add_middleware( 
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

app.include_router(admin.router, prefix="/admin")
app.include_router(auth.router, prefix="/auth")
app.include_router(query.router, prefix="/query")
