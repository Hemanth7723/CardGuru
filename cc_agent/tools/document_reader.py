"""
Document Reader Tool — Parses PDFs, Word documents, and Excel sheets
downloaded from official bank websites.

Supports:
  - PDF  (.pdf)  — via pdfplumber (primary) with PyPDF2 fallback
  - Word (.docx) — via python-docx
  - Excel (.xlsx / .xls) — via openpyxl / xlrd via pandas
  - Plain text / HTML — direct decode

All downloads are restricted to official bank domains (same allow-list
as official_fetcher.py) to prevent arbitrary file downloads.
"""
import io
import time
import mimetypes
from typing import Optional
from pathlib import Path

import httpx
from google.adk.tools import ToolContext

from cc_agent.tools.official_fetcher import (
    OFFICIAL_BANK_DOMAINS,
    USER_AGENTS,
    BASE_HEADERS,
    RETRY_DELAYS,
    MAX_RETRIES,
)

# Max document size to download (10 MB)
MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024

# Max characters to return from a parsed document (avoids LLM token overflow)
MAX_CONTENT_CHARS = 12_000


def _is_official_url(url: str) -> bool:
    return any(domain in url for domain in OFFICIAL_BANK_DOMAINS)


def _download_document(url: str, max_retries: int = MAX_RETRIES) -> dict:
    """Downloads a document from an official URL with retry. Returns raw bytes + metadata."""
    for attempt in range(1, max_retries + 1):
        headers = {
            **BASE_HEADERS,
            "User-Agent": USER_AGENTS[(attempt - 1) % len(USER_AGENTS)],
        }
        try:
            with httpx.Client(
                timeout=httpx.Timeout(connect=8.0, read=60.0, write=5.0, pool=5.0),
                follow_redirects=True,
                verify=True,
            ) as client:
                response = client.get(url, headers=headers)

                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < max_retries:
                        time.sleep(RETRY_DELAYS[attempt - 1])
                    continue

                response.raise_for_status()

                content_type = response.headers.get("content-type", "")
                content_length = int(response.headers.get("content-length", 0))

                if content_length > MAX_DOWNLOAD_BYTES:
                    return {
                        "success": False,
                        "error": f"Document too large: {content_length / 1e6:.1f} MB (max 10 MB)",
                    }

                raw_bytes = response.content
                return {
                    "success": True,
                    "raw_bytes": raw_bytes,
                    "content_type": content_type,
                    "url": url,
                    "attempt": attempt,
                }

        except httpx.TimeoutException:
            if attempt < max_retries:
                time.sleep(RETRY_DELAYS[attempt - 1])
        except Exception as e:
            if attempt < max_retries:
                time.sleep(RETRY_DELAYS[attempt - 1])
            else:
                return {"success": False, "error": str(e)}

    return {"success": False, "error": f"Failed to download after {max_retries} attempts"}


def _detect_format(url: str, content_type: str) -> str:
    """Detects file format from URL extension or Content-Type header."""
    url_lower = url.lower().split("?")[0]  # strip query params
    if url_lower.endswith(".pdf") or "pdf" in content_type:
        return "pdf"
    if url_lower.endswith(".docx") or "wordprocessingml" in content_type:
        return "docx"
    if url_lower.endswith(".doc") or "msword" in content_type:
        return "doc"
    if url_lower.endswith(".xlsx") or "spreadsheetml" in content_type:
        return "xlsx"
    if url_lower.endswith(".xls") or "ms-excel" in content_type:
        return "xls"
    if url_lower.endswith(".csv"):
        return "csv"
    if "html" in content_type or url_lower.endswith(".html"):
        return "html"
    return "unknown"


def _parse_pdf(raw_bytes: bytes) -> str:
    """Extracts text from a PDF. Tries pdfplumber first, falls back to PyPDF2."""
    text_parts = []

    # Primary: pdfplumber (better table/layout handling)
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        if text_parts:
            return "\n".join(text_parts)
    except ImportError:
        pass
    except Exception:
        pass  # Fall through to PyPDF2

    # Fallback: PyPDF2
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(raw_bytes))
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
        return "\n".join(text_parts)
    except ImportError:
        return "[PDF parsing requires pdfplumber or PyPDF2. Install: pip install pdfplumber]"
    except Exception as e:
        return f"[PDF parse error: {e}]"


def _parse_docx(raw_bytes: bytes) -> str:
    """Extracts text from a .docx Word document."""
    try:
        import docx
        doc = docx.Document(io.BytesIO(raw_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Also extract tables
        table_texts = []
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    table_texts.append(row_text)
        all_text = "\n".join(paragraphs)
        if table_texts:
            all_text += "\n\n[Tables]\n" + "\n".join(table_texts)
        return all_text
    except ImportError:
        return "[DOCX parsing requires python-docx. Install: pip install python-docx]"
    except Exception as e:
        return f"[DOCX parse error: {e}]"


def _parse_excel(raw_bytes: bytes, fmt: str) -> str:
    """Extracts content from .xlsx or .xls Excel files."""
    try:
        import pandas as pd
        engine = "openpyxl" if fmt == "xlsx" else "xlrd"
        xl = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=None, engine=engine)
        parts = []
        for sheet_name, df in xl.items():
            parts.append(f"[Sheet: {sheet_name}]")
            parts.append(df.to_string(index=False, na_rep=""))
        return "\n\n".join(parts)
    except ImportError:
        return "[Excel parsing requires pandas + openpyxl. Install: pip install pandas openpyxl xlrd]"
    except Exception as e:
        return f"[Excel parse error: {e}]"


def _parse_csv(raw_bytes: bytes) -> str:
    """Parses a CSV file."""
    try:
        import pandas as pd
        df = pd.read_csv(io.BytesIO(raw_bytes))
        return df.to_string(index=False, na_rep="")
    except Exception as e:
        return f"[CSV parse error: {e}]"


def _parse_html(raw_bytes: bytes) -> str:
    """Strips HTML tags and returns plain text."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(raw_bytes, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)
    except Exception as e:
        return f"[HTML parse error: {e}]"


# ── Public Tool Functions ──────────────────────────────────────────────────────

def read_document_from_url(
    url: str,
    max_retries: int = MAX_RETRIES,
    section_hint: str = "",
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Downloads and parses a document (PDF / DOCX / XLSX / XLS / CSV / HTML)
    from an official bank URL with automatic retry.

    Args:
        url:          Direct link to the document on an official bank domain.
        max_retries:  Override retry count (max 3).
        section_hint: Optional keyword to focus extraction (e.g. "annual fee",
                      "interest rate", "reward points"). If provided, the tool
                      will return only sections of the document containing that
                      keyword (±300 chars context window).
        tool_context: ADK ToolContext.

    Returns:
        dict with keys:
          url, format, bank_name, success (bool), error (str|None),
          title (str), content (str), section_matches (list[str])
    """
    if not _is_official_url(url):
        return {
            "url": url,
            "success": False,
            "error": "URL is not from an approved official bank domain.",
            "content": None,
        }

    # Detect bank name
    bank_name = next(
        (name for domain, name in OFFICIAL_BANK_DOMAINS.items() if domain in url), "Unknown Bank"
    )

    # Download with retry
    dl = _download_document(url, max_retries=min(max_retries, MAX_RETRIES))
    if not dl["success"]:
        return {
            "url": url,
            "bank_name": bank_name,
            "success": False,
            "error": dl["error"],
            "content": None,
            "format": "unknown",
        }

    raw_bytes = dl["raw_bytes"]
    content_type = dl.get("content_type", "")
    fmt = _detect_format(url, content_type)

    # Parse by format
    if fmt == "pdf":
        text = _parse_pdf(raw_bytes)
    elif fmt == "docx":
        text = _parse_docx(raw_bytes)
    elif fmt in ("xlsx", "xls"):
        text = _parse_excel(raw_bytes, fmt)
    elif fmt == "csv":
        text = _parse_csv(raw_bytes)
    elif fmt == "html":
        text = _parse_html(raw_bytes)
    else:
        # Attempt UTF-8 text decode
        try:
            text = raw_bytes.decode("utf-8", errors="replace")
        except Exception:
            text = "[Unable to parse document format]"

    # Optional: extract sections matching a keyword hint
    section_matches = []
    if section_hint and text:
        hint_lower = section_hint.lower()
        lines = text.split("\n")
        window: list[str] = []
        for i, line in enumerate(lines):
            if hint_lower in line.lower():
                start = max(0, i - 3)
                end = min(len(lines), i + 8)
                snippet = "\n".join(lines[start:end])
                section_matches.append(snippet)
        # De-duplicate overlapping windows
        section_matches = list(dict.fromkeys(section_matches))

    # Truncate full content to avoid token overflow
    truncated_content = text[:MAX_CONTENT_CHARS]
    was_truncated = len(text) > MAX_CONTENT_CHARS

    # Log to session state
    if tool_context:
        doc_log = tool_context.state.get("document_log", [])
        doc_log.append({
            "url": url,
            "bank": bank_name,
            "format": fmt,
            "success": True,
            "chars_parsed": len(text),
        })
        tool_context.state["document_log"] = doc_log

    return {
        "url": url,
        "bank_name": bank_name,
        "format": fmt,
        "success": True,
        "error": None,
        "content": truncated_content,
        "section_matches": section_matches,
        "total_chars": len(text),
        "was_truncated": was_truncated,
        "attempt_count": dl.get("attempt", 1),
    }


def find_tnc_document_url(
    card_page_content: str,
    bank_name: str,
    card_name: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Scans a fetched card page's text content for links to Terms & Conditions
    or Most Important Terms & Conditions (MITC) documents.

    Args:
        card_page_content: Raw text/HTML of a card's official page.
        bank_name:         Name of the issuing bank.
        card_name:         Card name (for context in results).

    Returns:
        dict with keys:
          found (bool), tnc_urls (list[str]), mitc_urls (list[str]),
          fee_schedule_urls (list[str]), all_doc_urls (list[str])
    """
    import re

    # Patterns for T&C / MITC / schedule of charges documents
    tnc_patterns = [
        r'https?://[^\s"\'<>]+(?:terms[_-]?(?:and[_-]?)?conditions?|tnc)[^\s"\'<>]*\.(?:pdf|docx?)',
        r'https?://[^\s"\'<>]+mitc[^\s"\'<>]*\.(?:pdf|docx?)',
        r'https?://[^\s"\'<>]+(?:most[_-]?important[_-]?terms)[^\s"\'<>]*\.(?:pdf|docx?)',
        r'https?://[^\s"\'<>]+schedule[_-]?of[_-]?charges?[^\s"\'<>]*\.(?:pdf|docx?)',
        r'https?://[^\s"\'<>]+fee[_-]?schedule[^\s"\'<>]*\.(?:pdf|docx?)',
        r'https?://[^\s"\'<>]+cardholder[_-]?agreement[^\s"\'<>]*\.(?:pdf|docx?)',
    ]

    tnc_urls, mitc_urls, fee_urls = [], [], []

    for pattern in tnc_patterns:
        matches = re.findall(pattern, card_page_content, re.IGNORECASE)
        for match in matches:
            if "mitc" in match.lower():
                mitc_urls.append(match)
            elif "fee" in match.lower() or "charge" in match.lower():
                fee_urls.append(match)
            else:
                tnc_urls.append(match)

    all_urls = list(set(tnc_urls + mitc_urls + fee_urls))

    return {
        "card_name": card_name,
        "bank_name": bank_name,
        "found": bool(all_urls),
        "tnc_urls": list(set(tnc_urls)),
        "mitc_urls": list(set(mitc_urls)),
        "fee_schedule_urls": list(set(fee_urls)),
        "all_doc_urls": all_urls,
    }

