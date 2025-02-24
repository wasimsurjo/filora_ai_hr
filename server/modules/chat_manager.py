from typing import Dict, Optional
import uuid
import time

class ChatContext:
    def __init__(self):
        self.messages = []
        self.last_updated = time.time()
        self.cv_context = None  # Store relevant CV data

class ChatManager:
    def __init__(self):
        self.contexts: Dict[str, ChatContext] = {}
        
    def create_context(self) -> str:
        context_id = str(uuid.uuid4())
        self.contexts[context_id] = ChatContext()
        return context_id
        
    def get_context(self, context_id: str) -> Optional[ChatContext]:
        return self.contexts.get(context_id)
        
    def update_context(self, context_id: str, message: str, response: str):
        context = self.get_context(context_id)
        if context:
            context.messages.append({"user": message, "bot": response})
            context.last_updated = time.time() 