from .user import router as user_router
from .health import router as health_router
from .article import router as article_router
from .role import router as role_router
from .menu import router as menu_router
from .gameCategory import router as game_category_router
from .serviceItem import router as service_item_router
from .companion import router as companion_router
from .banner import router as banner_router
from .upload import router as upload_router
from .frontGame import router as front_game_router
from .booking import router as booking_router
from .booking import slot_router as booking_slot_router
from .order import router as order_router
from .ai import router as ai_router
from .chat import router as chat_router
from .document import router as document_router
from .kbAsk import router as kb_router
from .kbConflict import router as kb_conflict_router

__all__ = ["user_router", "health_router", "article_router", "role_router", "menu_router", "game_category_router", "service_item_router", "companion_router", "banner_router", "upload_router", "front_game_router", "booking_router", "booking_slot_router", "order_router", "ai_router", "chat_router", "document_router", "kb_router", "kb_conflict_router"]
