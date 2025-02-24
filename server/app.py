from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from model.api import WelcomeMessage, ChatRequest, ChatResponse
from router.messenger import msg_router
from settings import settings
import logging

logging.basicConfig(level=logging.INFO)

app = FastAPI()

origins = settings.cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins, 
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

app.include_router(msg_router)

@app.get("/")
async def read_root():
    return WelcomeMessage(message=settings.welcome_message)

@app.post("/chat")
async def chat(message: ChatRequest):
    try:
        # TODO: Implement chat logic with context management
        return ChatResponse(reply="This is a placeholder response")
    except Exception as e:
        logging.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "ok"}

