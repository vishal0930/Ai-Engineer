"""
Citation model — attached to every retrieval result so callers can trace
the answer back to its source document.
"""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Structured source reference for a retrieved chunk."""

    record_id: str = Field(
        ..., description="Stable ID of the parent knowledge-base record."
    )
    title: str = Field(..., description="Human-readable document title.")
    source: str = Field(
        ..., description="Extraction method: 'web', 'pdf', or 'docx'."
    )
    url: Optional[str] = Field(
        default=None,
        description="Source URL; null for PDF and DOCX records.",
    )
    page: Optional[int] = Field(
        default=None,
        description="1-based page number within a PDF; null for other sources.",
    )
    category: Optional[str] = Field(
        default=None,
        description="Taxonomy leaf-node category of the record.",
    )
    retrieved_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO-8601 UTC timestamp of this retrieval.",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "record_id": "kb_product_001",
                "title": "Branch Partnership Benefits",
                "source": "web",
                "url": "https://example.com/partnership",
                "page": None,
                "category": "product.partnership_benefits",
                "retrieved_at": "2025-01-15T10:35:00Z",
            }
        }
