from typing import Optional, List
import uuid
import time
import logging
from openai import OpenAI
from settings import Settings
from model.api import CVData


class ChatContext:
    def __init__(self):
        self.messages = []
        self.last_updated = time.time()
        self.cv_context: List[CVData] = []


class ChatManager:
    def __init__(self):
        self.contexts = {}
        self.settings = Settings()
        self.client = OpenAI(api_key=self.settings.openai_api_key)
        self.context_ttl = 60 * 30

    def get_or_create_context(
        self, context_id: Optional[str] = None
    ) -> tuple[str, ChatContext]:
        """Get an existing chat context or create a new one if it doesn't exist."""
        self._cleanup_expired_contexts()

        if context_id and context_id in self.contexts:
            context = self.contexts[context_id]
            context.last_updated = time.time()
            return context_id, context

        new_id = str(uuid.uuid4())
        self.contexts[new_id] = ChatContext()
        return new_id, self.contexts[new_id]

    def _cleanup_expired_contexts(self):
        """Remove chat contexts that have exceeded their time-to-live."""
        current_time = time.time()
        expired_ids = [
            context_id
            for context_id, context in self.contexts.items()
            if current_time - context.last_updated > self.context_ttl
        ]

        for context_id in expired_ids:
            del self.contexts[context_id]

    def add_cv_to_context(self, context_id: str, cv_data: CVData):
        """Add CV data to a specific chat context."""
        if context_id in self.contexts:
            if cv_data not in self.contexts[context_id].cv_context:
                self.contexts[context_id].cv_context.append(cv_data)
            self.contexts[context_id].last_updated = time.time()

    def process_message(
        self, message: str, context_id: Optional[str] = None
    ) -> tuple[str, str]:
        """Process a user message and generate an AI response using the chat context."""
        context_id, context = self.get_or_create_context(context_id)

        context.messages.append({"role": "user", "content": message})

        system_message = self._create_system_message(context)

        messages = [{"role": "system", "content": system_message}]
        messages.extend(context.messages[-10:])

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                temperature=0.7,
                max_tokens=1000,
            )

            reply = response.choices[0].message.content

            context.messages.append({"role": "assistant", "content": reply})
            context.last_updated = time.time()

            return context_id, reply

        except Exception as e:
            logging.error(f"Error generating response: {e}")
            return (
                context_id,
                "I'm sorry, I encountered an error processing your request.",
            )

    def _create_system_message(self, context: ChatContext) -> str:
        """Create a system message with CV context for the AI assistant."""
        if not context.cv_context:
            return "You are a helpful HR assistant that can analyze CVs and provide insights."

        system_message = (
            "You are a helpful HR assistant with access to the following CV data:\n\n"
        )

        for i, cv in enumerate(context.cv_context):
            system_message += f"CV #{i + 1}:\n"

            names = (
                ", ".join(cv.personal_info.names)
                if cv.personal_info.names
                else "Unknown"
            )
            system_message += f"Name: {names}\n"
            system_message += f"Email: {cv.personal_info.email}\n"
            system_message += f"Phone: {cv.personal_info.phone}\n\n"

            system_message += "Education:\n"
            for edu in cv.education:
                system_message += (
                    f"- {edu.degree} at {edu.institution} ({edu.period})\n"
                )
            system_message += "\n"

            system_message += "Work Experience:\n"
            for exp in cv.work_experience:
                system_message += f"- {exp.position} at {exp.company} ({exp.period})\n"
                if exp.responsibilities:
                    system_message += "  Key responsibilities:\n"
                    for resp in exp.responsibilities[:3]:
                        system_message += f"  * {resp}\n"
            system_message += "\n"

            system_message += "Skills:\n"
            for category, skills in cv.skills.__dict__.items():
                if skills:
                    system_message += f"- {category.replace('_', ' ').title()}: {', '.join(skills[:5])}\n"
            system_message += "\n"

        system_message += "Use this information to answer questions about the CVs. If asked to compare CVs or provide recommendations, use the data to give informed responses."

        return system_message
