"""
SmartRecruit Services Package.

Exports all core business services for authentication, verification,
document extraction, CV parsing, vector embeddings, caching,
CV orchestration, and candidate-job matching.
"""

from app.services.auth_service import (
    AccountDisabledError,
    AuthService,
    AuthServiceError,
    EmailAlreadyExistsError,
    EmailVerificationRequiredError,
    InvalidCredentialsError,
    auth_service,
)
from app.services.cache_service import CacheService, cache_service
from app.services.cv_extraction_service import (
    CorruptedDocumentError,
    CVExtractionService,
    DocumentConversionError,
    DocumentExtractionError,
    EmptyDocumentError,
    FileSizeExceededError,
    LibreOfficeNotFoundError,
    NoExtractableTextError,
    PasswordProtectedError,
    UnsupportedFormatError,
    cv_extraction_service,
    document_extraction_service,
)
from app.services.cv_parsing_service import CVParsingService, cv_parsing_service
from app.services.cv_service import (
    CandidateNotFoundError,
    CVService,
    CVServiceError,
    cv_service,
)
from app.services.email_service import (
    EmailService,
    EmailServiceError,
    email_service,
)
from app.services.embedding_service import (
    EmbeddingService,
    EmbeddingServiceError,
    embedding_service,
)
from app.services.graph_service import GraphService, graph_service
from app.services.matching_service import (
    MatchingService,
    MatchingServiceError,
    find_top_candidates_for_job,
    matching_service,
)
from app.services.verification_service import (
    CodeExpiredOrNotFoundError,
    CooldownActiveError,
    InvalidCodeError,
    MaxAttemptsExceededError,
    VerificationError,
    VerificationService,
    verification_service,
)

__all__ = [
    # Extraction
    "CVExtractionService",
    "cv_extraction_service",
    "document_extraction_service",
    "DocumentExtractionError",
    "UnsupportedFormatError",
    "EmptyDocumentError",
    "CorruptedDocumentError",
    "PasswordProtectedError",
    "NoExtractableTextError",
    "LibreOfficeNotFoundError",
    "DocumentConversionError",
    "FileSizeExceededError",
    # Parsing
    "CVParsingService",
    "cv_parsing_service",
    # Embeddings
    "EmbeddingService",
    "EmbeddingServiceError",
    "embedding_service",
    # Skill Graph (Neo4j)
    "GraphService",
    "graph_service",
    # Cache
    "CacheService",
    "cache_service",
    # CV Orchestration
    "CVService",
    "CVServiceError",
    "CandidateNotFoundError",
    "cv_service",
    # Matching
    "MatchingService",
    "MatchingServiceError",
    "matching_service",
    "find_top_candidates_for_job",
    # Email & Verification
    "EmailService",
    "EmailServiceError",
    "email_service",
    "VerificationService",
    "VerificationError",
    "CooldownActiveError",
    "InvalidCodeError",
    "MaxAttemptsExceededError",
    "CodeExpiredOrNotFoundError",
    "verification_service",
    # Auth
    "AuthService",
    "AuthServiceError",
    "EmailAlreadyExistsError",
    "InvalidCredentialsError",
    "AccountDisabledError",
    "EmailVerificationRequiredError",
    "auth_service",
]
