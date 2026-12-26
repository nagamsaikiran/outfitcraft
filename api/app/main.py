from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app import APP_NAME
from app.accounts import router as accounts_router
from app.auth import refuse_other_websites
from app.day_plans import router as day_plans_router
from app.favorites import router as favorites_router
from app.insights import router as insights_router
from app.items import router as items_router
from app.laundry import router as laundry_router
from app.photo_queue import queue
from app.photos import PhotosUnavailable
from app.preferences import router as preferences_router
from app.reminders import router as reminders_router
from app.trips import router as trips_router
from app.try_on import router as try_on_router
from app.uploads import router as uploads_router
from app.website import Website, website_folder


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    queue.start()
    yield


app = FastAPI(
    title=f"{APP_NAME} API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
    dependencies=[Depends(refuse_other_websites)],
)
app.include_router(accounts_router)
app.include_router(items_router)
app.include_router(uploads_router)
app.include_router(laundry_router)
app.include_router(day_plans_router)
app.include_router(favorites_router)
app.include_router(insights_router)
app.include_router(preferences_router)
app.include_router(trips_router)
app.include_router(try_on_router)
app.include_router(reminders_router)


@app.exception_handler(OperationalError)
@app.exception_handler(PhotosUnavailable)
def explain_storage_failure(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        {"detail": "Your wardrobe cannot be reached right now. Please try again."},
        status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# While developing, "npm run dev" serves the website instead.
if website_folder().is_dir():
    app.mount("/", Website(website_folder()))
