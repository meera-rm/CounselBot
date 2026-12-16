# backend/scripts/inspect_chunks.py
import json
from pathlib import Path

from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer

DATASET = Path(__file__).resolve().parents[2] / "veridian_legal_dataset"
EMBEDDER = "BAAI/bge-small-en-v1.5"

manifest = json.loads((DATASET / "manifest.json").read_text())
entry = next(d for d in manifest if d["doc_id"] == "VLH-LIT-003")

doc = DocumentConverter().convert(DATASET / entry["path"]).document

tokenizer = HuggingFaceTokenizer.from_pretrained(model_name=EMBEDDER, max_tokens=512)
chunker = HybridChunker(tokenizer=tokenizer)

for i, chunk in enumerate(chunker.chunk(dl_doc=doc)):
    headings = " > ".join(chunk.meta.headings or [])
    text = chunker.contextualize(chunk=chunk)
    tokens = len(tokenizer.get_tokenizer().encode(text))
    print(f"--- chunk {i} | {tokens} tokens | {headings}")
    print(text)
    print()