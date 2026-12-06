from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Application
    APP_NAME: str = "SmartRecruit API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    MAX_CV_FILE_SIZE_MB: int = 10

    # API
    API_PREFIX: str = ""

    # Security
    SECRET_KEY: str = Field(..., min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # MongoDB
    MONGODB_URI: str = "mongodb://mongodb:27017"
    MONGODB_DATABASE: str = "smart_recruit"

    # Qdrant
    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_COLLECTION: str = "candidates"
    QDRANT_API_KEY: str | None = None

    # AI / Embedding
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    MAX_CV_FILE_SIZE_MB: int = 10

    # Matching & Cache Settings
    MATCHING_CACHE_TTL_SECONDS: int = 3600
    MATCHING_WEIGHT_SEMANTIC: float = 0.50
    MATCHING_WEIGHT_SKILLS: float = 0.30
    MATCHING_WEIGHT_EXPERIENCE: float = 0.20

    # Redis
    REDIS_URL: str = "redis://redis:6379"

    # SMTP / Email
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_USE_TLS: bool = False
    SMTP_STARTTLS: bool = False
    EMAILS_FROM_EMAIL: str = "no-reply@smartrecruit.local"
    EMAILS_FROM_NAME: str = "SmartRecruit"

    # Email Verification
    VERIFICATION_CODE_EXPIRE_MINUTES: int = 15
    VERIFICATION_MAX_ATTEMPTS: int = 5
    VERIFICATION_RESEND_COOLDOWN_SECONDS: int = 60

    # Neo4j
    NEO4J_URI: str = "bolt://neo4j:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = Field(default="")
    NEO4J_ENABLED: bool = False

    # Hybrid Graph Matching Weights (must sum to 1.0)
    GRAPH_WEIGHT_SEMANTIC: float = 0.40
    GRAPH_WEIGHT_SKILLS: float = 0.25
    GRAPH_WEIGHT_EXPERIENCE: float = 0.15
    GRAPH_WEIGHT_GRAPH: float = 0.20

    @model_validator(mode="after")
    def validate_graph_weights(self) -> "Settings":
        weights = (
            self.GRAPH_WEIGHT_SEMANTIC,
            self.GRAPH_WEIGHT_SKILLS,
            self.GRAPH_WEIGHT_EXPERIENCE,
            self.GRAPH_WEIGHT_GRAPH,
        )
        if any(w < 0.0 or w > 1.0 for w in weights):
            raise ValueError("All GRAPH_WEIGHT_* values must be between 0.0 and 1.0.")
        total = sum(weights)
        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                f"GRAPH_WEIGHT_* values must sum to 1.0 (got {total:.6f})."
            )
        return self

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()