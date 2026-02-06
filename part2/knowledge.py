import os
import re
import html
from typing import List, Dict


def _strip_tags(html_text: str) -> str:
    """
    Very simple HTML to text:
    - remove tags
    - unescape HTML entities
    - collapse extra whitespace
    """
    text = re.sub(r"<[^>]+>", " ", html_text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_knowledge(base_path: str) -> List[Dict[str, str]]:
    """
    Load all .html files under base_path and split them into small text chunks.
    Each chunk is returned as {"source": filename, "text": chunk_text}.
    """
    chunks: List[Dict[str, str]] = []

    if not os.path.isdir(base_path):
        return chunks

    for root, _, files in os.walk(base_path):
        for name in files:
            if not name.lower().endswith(".html"):
                continue

            full_path = os.path.join(root, name)
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    html_text = f.read()
            except Exception:
                # If we cannot read a file, just skip it.
                continue

            plain = _strip_tags(html_text)
            if not plain:
                continue

            # Simple chunking by characters.
            chunk_size = 1000
            i = 0
            while i < len(plain):
                chunk_text = plain[i : i + chunk_size]
                chunks.append({"source": name, "text": chunk_text})
                i += chunk_size

    return chunks


def search_knowledge(
    chunks: List[Dict[str, str]], query: str, k: int = 3
) -> List[Dict[str, str]]:
    """
    Find the top-k chunks that match the query.
    Simple scoring: count how many query words appear in the chunk (case-insensitive).
    """
    query = (query or "").strip()
    if not query or not chunks:
        return []

    query_words = [w.lower() for w in query.split() if w.strip()]
    if not query_words:
        return []

    scored = []
    for chunk in chunks:
        text = chunk.get("text", "")
        lower = text.lower()
        score = sum(1 for w in query_words if w in lower)
        if score > 0:
            scored.append((score, chunk))

    # Sort by score descending and take top k.
    scored.sort(key=lambda x: x[0], reverse=True)
    top_chunks = [c for _, c in scored[:k]]
    return top_chunks


