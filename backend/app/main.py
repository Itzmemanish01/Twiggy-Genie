from contextlib import asynccontextmanager
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from app.core.accounts import authenticate, current_user, router
from app.services import commerce
from app.agent.chat import router as chat_router
from app.api.routes.orders import router as orders_router
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

load_dotenv()
frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")
public_host = os.getenv("MCP_PUBLIC_HOST") or os.getenv("RAILWAY_PUBLIC_DOMAIN")
security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*", frontend_origin],
)
if public_host:
    security.allowed_hosts.extend([public_host, f"{public_host}:443"])
    security.allowed_origins.append(f"https://{public_host}")
mcp = FastMCP("Twiggy", stateless_http=True, streamable_http_path="/mcp",
              transport_security=security)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy", lifespan=lifespan)
app.include_router(router)
app.include_router(chat_router)
app.include_router(orders_router)

for handler in (
    commerce.search_restaurants, commerce.list_dish_names, commerce.get_menu,
    commerce.add_allergens, commerce.update_preferences, commerce.add_to_cart,
    commerce.edit_cart, commerce.view_cart, commerce.preview_order,
    commerce.place_order, commerce.list_orders, commerce.track_order, commerce.cancel_order,
):
    mcp.tool()(handler)
    app.add_api_route(f"/api/{handler.__name__}", handler, methods=["POST"])


@app.exception_handler(ValueError)
async def invalid_operation(request: Request, error: ValueError):
    return JSONResponse({"detail": str(error)}, status_code=422)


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
    allow_origins=[frontend_origin],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Mcp-Protocol-Version", "Mcp-Session-Id", "Last-Event-ID"],
    expose_headers=["Mcp-Session-Id"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


# FastMCP owns the /mcp path. Register this fallback after FastAPI routes.
app.mount("/", mcp.streamable_http_app())
