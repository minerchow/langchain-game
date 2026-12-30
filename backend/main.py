from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from routers import user_router, health_router, article_router, role_router, menu_router, game_category_router, service_item_router, companion_router, banner_router, upload_router, front_game_router, booking_router, booking_slot_router, order_router, ai_router, chat_router, document_router, kb_router, kb_conflict_router
from routers.document import recover_interrupted_documents
from utils.exception_handlers import register_exception_handlers
from utils.logger import setup_logging

setup_logging()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 上次进程结束时若有资料停在“入库中”，恢复其状态；失败不影响服务启动
    try:
        await recover_interrupted_documents()
    except Exception:
        logger.exception("恢复入库中断的资料失败")
    yield
    from config.db_conf import async_engine
    from config.cache_config import redis_client
    await async_engine.dispose()
    await redis_client.aclose()


app = FastAPI(
    title="FastAPI Scaffold",
    description="A FastAPI scaffold project with SQLAlchemy, Redis, and more",
    version="0.1.0",
    lifespan=lifespan
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(user_router)
app.include_router(article_router)
app.include_router(role_router)
app.include_router(menu_router)
app.include_router(game_category_router)
app.include_router(service_item_router)
app.include_router(companion_router)
app.include_router(banner_router)
app.include_router(upload_router)
app.include_router(front_game_router)
app.include_router(booking_router)
app.include_router(booking_slot_router)
app.include_router(order_router)
app.include_router(ai_router)
app.include_router(chat_router)
app.include_router(document_router)
app.include_router(kb_router)
app.include_router(kb_conflict_router)

# 上传文件静态访问：/uploads/{年月}/{uuid}.ext，目录需在挂载前存在
from routers.upload import get_upload_root
_upload_root = get_upload_root()
_upload_root.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(_upload_root)), name="uploads")


@app.get("/")
async def root():
    return {"msg": "Hello FastAPI Scaffold"}
