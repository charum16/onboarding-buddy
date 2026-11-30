from fastapi import FastAPI
import uvicorn

from app.observability import RequestObservabilityMiddleware, configure_logging
from app.routes.conversation_routes import router as conversation_router
from app.routes.message_routes import router as message_router
from app.routes.document_routes import router as document_router

configure_logging()
app = FastAPI(title="Onboarding Buddy API")
app.add_middleware(RequestObservabilityMiddleware)
app.include_router(conversation_router)
app.include_router(message_router)
app.include_router(document_router)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
