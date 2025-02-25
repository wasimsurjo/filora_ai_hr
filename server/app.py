from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from model.api import WelcomeMessage, ChatRequest, ChatResponse
from router.messenger import msg_router
from settings import Settings
import logging
import uuid
from modules.chat_manager import ChatManager

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="CV Analysis API")
settings = Settings()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize chat manager
chat_manager = ChatManager()

app.include_router(msg_router)


@app.get("/")
async def welcome():
    return WelcomeMessage(message=settings.welcome_message)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/chat")
async def chat(message: ChatRequest):
    try:
        # Create a new context if none exists
        context_id = message.context_id or str(uuid.uuid4())

        # Get or create chat context
        context = chat_manager.get_or_create_context(context_id)

        # Process the message
        response = chat_manager.process_message(message.message, context)

        return ChatResponse(reply=response, context_id=context_id)
    except Exception as e:
        logging.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
