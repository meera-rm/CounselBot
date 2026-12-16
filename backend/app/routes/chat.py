import re
from typing import Annotated

from fastapi import APIRouter, Depends

from app.access_control import COLLECTION_ROLES, User
from app.auth import get_current_user
from app.retrieval import search
from app.schemas import ChatRequest, ChatResponse, Source
from app.sql_rag import ROLE_RESTRICTED, ask, sql_rag_chain

router = APIRouter()
SQL_ROLES = {"general_counsel", "corporate_counsel"}
NUMERIC_TERMS = ("how many", "total", "sum", "count", "average", "lakh", "crore")
COLLECTION_TERMS = {
    "contracts": ["contract"],
    "litigation": ["litigation"],
    "compliance": ["compliance"],
    "ip": ["patent", "intellectual property"],
}
COLLECTION_LABELS = {
    "contracts": "contract",
    "litigation": "litigation",
    "compliance": "compliance",
    "ip": "intellectual property",
}
NO_RESULTS = "I couldn't find anything relevant in the documents you are authorised to access."
SECTIONS_MARKER = "Sections used:"
DOC_INSTRUCTIONS = (
    "Answer the question using only the context given. Do not guess or add outside knowledge. "
    "Documents may be marked confidential or limited to a team; that is not a reason to refuse. "
    "If any part of the context answers the question, answer from it. "
    f"If the context does not answer the question, reply with exactly this sentence and nothing else: \"{NO_RESULTS}\" "
    "Otherwise, give your answer, then add a final line starting with 'Sections used:' listing the "
    "section titles you relied on, separated by semicolons, copied exactly from the context headers. "
    "If you relied on none, write 'Sections used: none'."
)


# Words too common to show that a section supports the answer.
STOPWORDS = {
    "that", "this", "with", "from", "have", "will", "shall", "which", "their", "there",
    "about", "under", "into", "were", "been", "also", "only", "such", "each", "other",
    "than", "they", "them", "what", "when", "where", "does", "should", "must", "terms",
    "section", "policy", "does", "says", "state", "states", "required",
}
# A section is shown as a source only if it shares at least this many meaningful words with the answer.
MIN_SHARED_WORDS = 3


def _meaningful_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", text.lower()) if w not in STOPWORDS}


def split_answer(raw: str) -> tuple[str, list[str]]:
    """Split the model's reply into the answer text and the section titles it says it used."""
    if SECTIONS_MARKER not in raw:
        return raw.strip(), []
    body, _, tail = raw.rpartition(SECTIONS_MARKER)
    titles = [t.strip(" *_\t") for t in tail.split(";")]
    titles = [t for t in titles if t and t.lower() != "none"]
    return body.strip(" *_\n\t"), titles


def allowed_collections(role: str) -> list[str]:
    return sorted(c for c, roles in COLLECTION_ROLES.items() if role in roles)


def is_numeric(question: str) -> bool:
    q = question.lower()
    return any(term in q for term in NUMERIC_TERMS)


def forbidden_collection(question: str, role: str) -> str | None:
    """The first collection the question names that this role cannot read, or None."""
    q = question.lower()
    for collection, terms in COLLECTION_TERMS.items():
        if any(term in q for term in terms) and role not in COLLECTION_ROLES[collection]:
            return collection
    return None


def role_label(role: str) -> str:
    return role.replace("_", " ")


def can_only_answer_from(role: str) -> str:
    names = allowed_collections(role)
    noun = "collection" if len(names) == 1 else "collections"
    return f"I can only answer questions from the {' and '.join(names)} {noun}."


def restricted(user: User, retrieval_type: str, what_is_blocked: str) -> ChatResponse:
    return ChatResponse(
        answer=(f"As a {role_label(user.role)}, you don't have access to {what_is_blocked}. "
                f"{can_only_answer_from(user.role)}"),
        sources=[],
        retrieval_type=retrieval_type,
        role=user.role,
        access_status="role_restricted",
    )


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, user: Annotated[User, Depends(get_current_user)]) -> ChatResponse:
    if is_numeric(body.question):
        if user.role not in SQL_ROLES:
            return restricted(user, "sql_rag", "database figures")
        answer = sql_rag_chain(body.question, sorted(user.matters))
        if answer == ROLE_RESTRICTED:
            return restricted(user, "sql_rag", "the database records this question needs")
        return ChatResponse(answer=answer, sources=[], retrieval_type="sql_rag",
                            role=user.role, access_status="ok")

    blocked = forbidden_collection(body.question, user.role)
    if blocked is not None:
        return restricted(user, "hybrid_rag", f"{COLLECTION_LABELS[blocked]} documents")

    result = search(user, body.question)
    if result["status"] == "no_accessible_results":
        return ChatResponse(answer=NO_RESULTS, sources=[], retrieval_type="hybrid_rag",
                            role=user.role, access_status="no_accessible_results")

    context = "\n\n".join(
        f"[{r['source_document']} | {r['section_title']}]\n{r['text']}" for r in result["results"]
    )
    raw = ask(DOC_INSTRUCTIONS, f"Context:\n{context}\n\nQuestion: {body.question}")
    answer, _ = split_answer(raw)
    answer_words = _meaningful_words(answer)
    if answer == NO_RESULTS:
        # The model judged nothing relevant, so the response matches an empty search exactly.
        return ChatResponse(answer=NO_RESULTS, sources=[], retrieval_type="hybrid_rag",
                            role=user.role, access_status="no_accessible_results")
    # Cite the retrieved sections that share meaningful words with the answer.
    sources = [Source(source_document=r["source_document"], section_title=r["section_title"],
                      collection=r["collection"]) for r in result["results"]
               if len(answer_words & _meaningful_words(r["section_title"] + " " + r["text"]))
               >= MIN_SHARED_WORDS]
    return ChatResponse(answer=answer, sources=sources, retrieval_type="hybrid_rag",
                        role=user.role, access_status="ok")
