from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    openai_api_key: str
    welcome_message: str = "Hi, I'm Filora, your Personal HR Assistant. How can I help you today?"
    cors_origins: list[str] = [
        "http://localhost:8000",
        "http://localhost:8080",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:8080"]


    class Config:
        env_file = ".env"
        


settings = Settings()
