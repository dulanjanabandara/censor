from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

# from fastapi.staticfiles import StaticFiles
from scalar_fastapi import get_scalar_api_reference

from censor.api.routers.router import master_router
from censor.database.session import init_db

# from censor.utils import UPLOADS_DIR


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    await init_db()
    yield


app = FastAPI(title="Censor Project", docs_url=None, lifespan=lifespan)
# app.mount(
#     "/uploads",
#     StaticFiles(directory=UPLOADS_DIR),
#     name="uploads",
# )
app.include_router(master_router)


# Render scalar docs
@app.get("/docs", include_in_schema=False)
def scalar_docs():
    return get_scalar_api_reference(openapi_url=app.openapi_url, title="API Docs")
