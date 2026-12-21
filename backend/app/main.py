from contextlib import asynccontextmanager
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from app.core.accounts import authenticate, current_user, router
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP

load_dotenv()
mcp = FastMCP("Twiggy", stateless_http=True, streamable_http_path="/mcp")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy", lifespan=lifespan)
app.include_router(router)


@app.middleware("http")
async def identify(request: Request, call_next):
    if request.url.path in {"/health", "/api/signup", "/api/login", "/api/eval/token",
                            "/docs", "/openapi.json", "/redoc"}:
        return await call_next(request)
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    user = None
    if scheme.lower() == "bearer" and token:
        user = await run_in_threadpool(authenticate, token)
    if not user:
        return JSONResponse({"detail": "Valid bearer token required"}, status_code=401)
    marker = current_user.set(user)
    try:
        return await call_next(request)
    finally:
        current_user.reset(marker)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


# FastMCP owns the /mcp path. Register this fallback after FastAPI routes.
app.mount("/", mcp.streamable_http_app())
