import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
else:
    load_dotenv()

# Backward compatibility with GEMINI_API_KEY_1
if not os.getenv("GEMINI_API_KEY"):
    for idx in range(1, 5):
        key = os.getenv(f"GEMINI_API_KEY_{idx}")
        if key and key.strip():
            os.environ["GEMINI_API_KEY"] = key.strip()
            break

# Ensure interoperability between LANGSMITH_* and LANGCHAIN_* namespaces
tracing_env = (os.getenv("LANGSMITH_TRACING") or os.getenv("LANGCHAIN_TRACING_V2") or "").strip().lower()
if tracing_env in ("true", "1", "yes"):
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGSMITH_TRACING"] = "true"

api_key_env = (os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY") or "").strip()
if api_key_env:
    os.environ["LANGCHAIN_API_KEY"] = api_key_env
    os.environ["LANGSMITH_API_KEY"] = api_key_env

project_env = (os.getenv("LANGSMITH_PROJECT") or os.getenv("LANGCHAIN_PROJECT") or "").strip()
if project_env:
    os.environ["LANGCHAIN_PROJECT"] = project_env
    os.environ["LANGSMITH_PROJECT"] = project_env

endpoint_env = (os.getenv("LANGSMITH_ENDPOINT") or os.getenv("LANGCHAIN_ENDPOINT") or "").strip()
if endpoint_env:
    os.environ["LANGCHAIN_ENDPOINT"] = endpoint_env
    os.environ["LANGSMITH_ENDPOINT"] = endpoint_env


class Settings(BaseSettings):
    app_name: str = "Multimodal RAG API"
    environment: str = "development"
    # path to the application log file
    log_file: str = "logs/app.log"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    # Existing vector-store settings
    pinecone_api_key: str = ""
    pinecone_index_name: str = "multimodal-rag-dense"

    # Neon Postgres settings
    database_url: str = ""
    database_url_pooled: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH) if ENV_PATH.exists() else ".env",
        extra="ignore",
    )


settings = Settings()