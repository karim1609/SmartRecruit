"""
CV Extraction Service for SmartRecruit.

Provides the standardized CVExtractionService interface, wrapping and re-exporting
the core DocumentExtractionService.
"""

from app.services.document_extraction_service import (
    DocumentExtractionService,
    DocumentExtractionError,
    UnsupportedFormatError,
    EmptyDocumentError,
    CorruptedDocumentError,
    PasswordProtectedError,
    NoExtractableTextError,
    LibreOfficeNotFoundError,
    DocumentConversionError,
    FileSizeExceededError,
    document_extraction_service,
)

# Standardized aliases
CVExtractionService = DocumentExtractionService
cv_extraction_service = document_extraction_service

__all__ = [
    "CVExtractionService",
    "cv_extraction_service",
    "DocumentExtractionService",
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
]
