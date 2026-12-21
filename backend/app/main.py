from contextlib import asynccontextmanager
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP

load_dotenv()
mcp = FastMCP("Twiggy", stateless_http=True, streamable_http_path="/mcp")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


# FastMCP owns the /mcp path. Register this fallback after FastAPI routes.
app.mount("/", mcp.streamable_http_app())
