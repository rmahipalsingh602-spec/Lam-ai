import logging
import os
import asyncio
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Optional imports (safe mode)
try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address
    RATE_LIMITING_AVAILABLE = True
except:
    RATE_LIMITING_AVAILABLE = False
    Limiter = None
    RateLimitExceeded = Exception  # Dummy class

# Internal imports
from .database import Base, engine
from .routes import auth, dashboard, assistant, chat

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger("LAM_AI")

load_dotenv()

# ===============================
# 🔥 GLOBAL STATE
# ===============================
runtime_status = {
    "initialized": False,
    "error": None,
    "cpu_safe_mode": False
}

# ===============================
# ⚡ SAFE STARTUP SYSTEM
# ===============================
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 LAM AI Starting...")
    
    try:
        await initialize_runtime()
        runtime_status["initialized"] = True
        logger.info("✅ Runtime Ready")
    except Exception as e:
        runtime_status["error"] = str(e)
        logger.error(f"❌ Startup failed: {e}")

    yield

    logger.info("🛑 Shutdown complete")

app = FastAPI(
    title="LAM AI v3.0",
    version="3.0.0",
    lifespan=lifespan
)

# ===============================
# 🔥 RUNTIME INIT (OPTIMIZED)
# ===============================
async def initialize_runtime():
    if os.getenv("SAFE_MODE") == "1":
        runtime_status["cpu_safe_mode"] = True
        logger.warning("⚠️ Running in SAFE MODE")
        return

    loop = asyncio.get_event_loop()

    tasks = [
        loop.run_in_executor(None, safe_import, "advanced_ai"),
        loop.run_in_executor(None, safe_import, "memory"),
        loop.run_in_executor(None, safe_import, "assistant"),
    ]

    await asyncio.gather(*tasks)

def safe_import(name):
    try:
        __import__(f"app.services.{name}")
        logger.info(f"Loaded: {name}")
    except Exception as e:
        logger.warning(f"Skipped {name}: {e}")

# ===============================
# ⚡ DATABASE INIT
# ===============================
@app.post("/system/init-db")
async def init_db():
    Base.metadata.create_all(bind=engine)
    return {"status": "Database Ready"}

# ===============================
# 🌐 MIDDLEWARE
# ===============================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===============================
# ⚡ RATE LIMIT
# ===============================
if RATE_LIMITING_AVAILABLE and Limiter is not None:
    try:
        limiter = Limiter(key_func=get_remote_address)
        app.state.limiter = limiter

        @app.exception_handler(RateLimitExceeded)
        async def rate_limit_handler(request: Request, exc):
            return JSONResponse(
                status_code=429,
                content={"error": "Too many requests"}
            )
    except Exception as e:
        logger.warning(f"Rate limiting disabled due to error: {e}")
        RATE_LIMITING_AVAILABLE = False

# ===============================
# 📁 STATIC FILES
# ===============================
if os.path.exists("frontend"):
    app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")

# ===============================
# 🔗 ROUTES
# ===============================
app.include_router(auth.router, prefix="/auth")
app.include_router(dashboard.router, prefix="/dashboard")
app.include_router(assistant.router, prefix="/assistant")
app.include_router(chat.router)

# ===============================
# 🔥 HEALTH + DEBUG
# ===============================
@app.get("/")
async def root():
    return {"message": "LAM AI v3.0 Running 🚀"}

@app.get("/health")
async def health():
    return runtime_status

@app.get("/debug/cpu-fix")
async def cpu_fix():
    runtime_status["cpu_safe_mode"] = True
    return {"status": "CPU Safe Mode Enabled"}

# ===============================
# 🚀 MAIN RUN
# ===============================
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        workers=1  # 🔥 prevents CPU overload
    )