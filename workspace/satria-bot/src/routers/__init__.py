"""Router endpoints untuk Satria Bot."""

from routers.chat import router as chat_router
from routers.sandbox import router as sandbox_router
from routers.tor import router as tor_router

__all__ = ["chat_router", "sandbox_router", "tor_router"]
