from typing import Literal

from pydantic import BaseModel, ConfigDict


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # role and matters can never be sent
    question: str


class Source(BaseModel):
    source_document: str
    section_title: str
    collection: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    retrieval_type: Literal["hybrid_rag", "sql_rag"]
    role: str
    access_status: Literal["ok", "role_restricted", "no_accessible_results"]
