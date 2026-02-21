from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class DocumentBase(BaseModel):
    filename: str
    file_type: str
    file_size: int


class DocumentMetadata(DocumentBase):
    id: str
    status: str
    created_at: datetime
    updated_at: datetime


class AnalysisResult(BaseModel):
    summary: str
    sentiment: str
    key_topics: List[str]
    actionable_items: List[str]


class DocumentDetail(DocumentMetadata):
    extracted_text: Optional[str] = None
    analysis_result: Optional[AnalysisResult] = None
    error_message: Optional[str] = None


class UploadResponse(BaseModel):
    message: str
    documents: List[DocumentMetadata]
