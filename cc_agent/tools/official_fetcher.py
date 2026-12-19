"""
Official Source Fetcher — Fetches pages from bank official websites with
retry logic (up to 3 attempts), rotating strategies, and detailed diagnostics.

Used exclusively by the Validator Agent.
"""
import time
import asyncio
import httpx
from typing import Optional
from google.adk.tools import ToolContext

# ── Official bank domains (only these are considered authoritative) ─────────
OFFICIAL_BANK_DOMAINS = {
    "hdfcbank.com":     "HDFC Bank",
    "sbicard.com":      "SBI Card",
    "icicibank.com":    "ICICI Bank",
    "axisbank.com":     "Axis Bank",
    "kotak.com":        "Kotak Mahindra Bank",
    "indusind.com":     "IndusInd Bank",
    "rblbank.com":      "RBL Bank",
    "idfcfirstbank.com":"IDFC FIRST Bank",
    "aubank.in":        "AU Small Finance Bank",
    "federalbank.co.in":"Federal Bank",
    "yesbank.in":       "Yes Bank",
    "sc.com":           "Standard Chartered India",
    "hsbc.co.in":       "HSBC India",
    "americanexpress.com": "American Express",
    "bobcard.co.in":    "Bank of Baroda (BOBCARD)",
    "bankofbaroda.in":  "Bank of Baroda",
    "citibank.co.in":   "Citi India",
    "scapia.com":       "Scapia (Federal Bank)",
    "ixigo.com":        "ixigo (AU Bank)",
    "getonecard.app":   "OneCard (Partner Banks)",
    "tataneu.com":      "Tata Neu (HDFC Bank)",
    "bajajfinserv.in":  "Bajaj Finserv (RBL Bank)",
    "gokiwi.in":        "Kiwi (Axis Bank)",
    "jupiter.money":    "Jupiter (CSB Bank)",
    "fi.money":         "Fi Money (Federal Bank)",
    "uni.cards":        "Uni Cards (Yes Bank / SBM)",
    "goniyo.com":       "Niyo Global (SBM Bank / Equitas)",
    "lazypay.in":       "LazyPay (RBL Bank)",
    "freo.money":       "Freo (Yes Bank)",
    "sliceit.com":      "Slice (NESFB)",
    "sbmbank.co.in":    "SBM Bank India",
    "csb.co.in":        "CSB Bank",
    "nesfb.com":        "North East Small Finance Bank",
    "cityunionbank.com": "City Union Bank",
    "cityunionbank.bank.in": "City Union Bank",
    "salaryse.com":     "SalarySe (City Union Bank)",
    "utkarsh.bank":     "Utkarsh Small Finance Bank",
    "utkarsh.bank.in":  "Utkarsh Small Finance Bank",
    "suryodaybank.com": "Suryoday Small Finance Bank",
    "suryoday.bank.in": "Suryoday Small Finance Bank",
    "rbi.org.in":       "Reserve Bank of India",
}

# Broader document-host patterns also considered official
OFFICIAL_DOC_PATTERNS = [
    "sbicard.com",
    "hdfcbank.com",
    "icicibank.com",
    "axisbank.com",
]

MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]   # seconds between retries (exponential-ish back-off)

# Rotate user agents to reduce bot-detection rejections
USER_AGENTS = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/17.4 Safari/605.1.15"
    ),
    (
        "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) "
        "Gecko/20100101 Firefox/125.0"
    ),
]

BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en-GB;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "no-cache",
}


def _is_official_domain(url: str) -> tuple[bool, str]:
    """Returns (is_official, bank_name). bank_name is '' if not official."""
    for domain, bank in OFFICIAL_BANK_DOMAINS.items():
        if domain in url:
            return True, bank
    return False, ""


def fetch_official_page(
    url: str,
    max_retries: int = MAX_RETRIES,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Fetches an official bank webpage with automatic retry (up to 3 attempts).

    Retry triggers:
      - Connection timeout
      - HTTP 429 Too Many Requests (rate-limited)
      - HTTP 5xx Server Error
      - Network-level errors (DNS, SSL handshake)

    Args:
        url:         The official bank URL to fetch.
        max_retries: Override default retry count (max 3).
        tool_context: ADK ToolContext for state logging.

    Returns:
        dict with keys:
          url, bank_name, is_official (bool), title, content (str),
          status_code, attempt_count, success (bool), error (str | None)
    """
    is_official, bank_name = _is_official_domain(url)
    if not is_official:
        return {
            "url": url,
            "is_official": False,
            "bank_name": None,
            "success": False,
            "error": (
                f"URL is not an official bank domain. "
                f"Approved domains: {list(OFFICIAL_BANK_DOMAINS.keys())}"
            ),
            "content": None,
        }

    max_retries = min(max_retries, MAX_RETRIES)
    last_error: str = ""
    status_code: int = 0

    for attempt in range(1, max_retries + 1):
        headers = {
            **BASE_HEADERS,
            "User-Agent": USER_AGENTS[(attempt - 1) % len(USER_AGENTS)],
        }
        try:
            with httpx.Client(
                timeout=httpx.Timeout(connect=8.0, read=20.0, write=5.0, pool=5.0),
                follow_redirects=True,
                verify=True,
            ) as client:
                response = client.get(url, headers=headers)
                status_code = response.status_code

                # Retry on rate-limit or server errors
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code} on attempt {attempt}"
                    if attempt < max_retries:
                        time.sleep(RETRY_DELAYS[attempt - 1])
                    continue

                response.raise_for_status()

                # Parse HTML
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(response.text, "html.parser")
                title_tag = soup.find("title")
                title = title_tag.get_text(strip=True) if title_tag else ""

                for tag in soup(["nav", "footer", "script", "style", "header", "aside"]):
                    tag.decompose()

                content = soup.get_text(separator="\n", strip=True)

                result = {
                    "url": url,
                    "bank_name": bank_name,
                    "is_official": True,
                    "title": title,
                    "content": content[:6000],   # generous limit for validation
                    "content_length": len(content),
                    "status_code": status_code,
                    "attempt_count": attempt,
                    "success": True,
                    "error": None,
                }

                # Log to session state for audit trail
                if tool_context:
                    log = tool_context.state.get("fetch_log", [])
                    log.append({
                        "url": url, "bank": bank_name,
                        "attempt": attempt, "status": status_code,
                    })
                    tool_context.state["fetch_log"] = log

                return result

        except httpx.TimeoutException as e:
            last_error = f"Timeout on attempt {attempt}: {e}"
        except httpx.ConnectError as e:
            last_error = f"Connection error on attempt {attempt}: {e}"
        except httpx.HTTPStatusError as e:
            last_error = f"HTTP {e.response.status_code} on attempt {attempt}"
            status_code = e.response.status_code
            if e.response.status_code < 500 and e.response.status_code != 429:
                # Client error (404, 403) — no point retrying
                break
        except Exception as e:
            last_error = f"Unexpected error on attempt {attempt}: {type(e).__name__}: {e}"

        if attempt < max_retries:
            delay = RETRY_DELAYS[attempt - 1]
            time.sleep(delay)

    return {
        "url": url,
        "bank_name": bank_name,
        "is_official": True,
        "title": None,
        "content": None,
        "status_code": status_code,
        "attempt_count": max_retries,
        "success": False,
        "error": f"Failed after {max_retries} attempts. Last error: {last_error}",
    }


def batch_fetch_official(
    urls: list[str],
    tool_context: Optional[ToolContext] = None,
) -> list[dict]:
    """
    Fetches multiple official URLs with retry.
    Uses async parallel fetching internally if event loop is available, or sequential fallback.

    Args:
        urls: List of official bank page URLs.

    Returns:
        List of fetch result dicts (one per URL).
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If already in an async event loop, use sequential or task
            results = []
            for url in urls:
                results.append(fetch_official_page(url, tool_context=tool_context))
            return results
        else:
            return loop.run_until_complete(async_batch_fetch_official(urls, tool_context))
    except RuntimeError:
        return asyncio.run(async_batch_fetch_official(urls, tool_context))


async def async_fetch_official_page(
    url: str,
    max_retries: int = MAX_RETRIES,
    client: Optional[httpx.AsyncClient] = None,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Asynchronously fetches an official bank webpage with automatic retry.
    Non-blocking, designed for concurrent parallel execution.
    """
    is_official, bank_name = _is_official_domain(url)
    if not is_official:
        return {
            "url": url,
            "is_official": False,
            "bank_name": None,
            "success": False,
            "error": (
                f"URL is not an official bank domain. "
                f"Approved domains: {list(OFFICIAL_BANK_DOMAINS.keys())}"
            ),
            "content": None,
        }

    max_retries = min(max_retries, MAX_RETRIES)
    last_error: str = ""
    status_code: int = 0
    close_client = False

    if client is None:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0),
            follow_redirects=True,
            verify=True,
        )
        close_client = True

    try:
        for attempt in range(1, max_retries + 1):
            headers = {
                **BASE_HEADERS,
                "User-Agent": USER_AGENTS[(attempt - 1) % len(USER_AGENTS)],
            }
            try:
                response = await client.get(url, headers=headers)
                status_code = response.status_code

                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code} on attempt {attempt}"
                    if attempt < max_retries:
                        await asyncio.sleep(RETRY_DELAYS[attempt - 1])
                    continue

                response.raise_for_status()

                from bs4 import BeautifulSoup
                soup = BeautifulSoup(response.text, "html.parser")
                title_tag = soup.find("title")
                title = title_tag.get_text(strip=True) if title_tag else ""

                for tag in soup(["nav", "footer", "script", "style", "header", "aside"]):
                    tag.decompose()

                content = soup.get_text(separator="\n", strip=True)

                result = {
                    "url": url,
                    "bank_name": bank_name,
                    "is_official": True,
                    "title": title,
                    "content": content[:6000],
                    "content_length": len(content),
                    "status_code": status_code,
                    "attempt_count": attempt,
                    "success": True,
                    "error": None,
                }

                if tool_context:
                    log = tool_context.state.get("fetch_log", [])
                    log.append({
                        "url": url, "bank": bank_name,
                        "attempt": attempt, "status": status_code,
                    })
                    tool_context.state["fetch_log"] = log

                return result

            except httpx.TimeoutException as e:
                last_error = f"Timeout on attempt {attempt}: {e}"
            except httpx.ConnectError as e:
                last_error = f"Connection error on attempt {attempt}: {e}"
            except httpx.HTTPStatusError as e:
                last_error = f"HTTP {e.response.status_code} on attempt {attempt}"
                status_code = e.response.status_code
                if e.response.status_code < 500 and e.response.status_code != 429:
                    break
            except Exception as e:
                last_error = f"Unexpected error on attempt {attempt}: {type(e).__name__}: {e}"

            if attempt < max_retries:
                await asyncio.sleep(RETRY_DELAYS[attempt - 1])

        return {
            "url": url,
            "bank_name": bank_name,
            "is_official": True,
            "title": None,
            "content": None,
            "status_code": status_code,
            "attempt_count": max_retries,
            "success": False,
            "error": f"Failed after {max_retries} attempts. Last error: {last_error}",
        }
    finally:
        if close_client:
            await client.aclose()


async def async_batch_fetch_official(
    urls: list[str],
    tool_context: Optional[ToolContext] = None,
) -> list[dict]:
    """
    Fetches multiple official URLs CONCURRENTLY in parallel using asyncio.gather.
    Reduces total latency by ~70-80% compared to sequential fetching.

    Args:
        urls: List of official bank page URLs.

    Returns:
        List of fetch result dicts (one per URL, preserving input order).
    """
    if not urls:
        return []

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=10.0),
        follow_redirects=True,
        verify=True,
    ) as client:
        tasks = [
            async_fetch_official_page(
                url, client=client, tool_context=tool_context
            )
            for url in urls
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    cleaned_results = []
    for i, res in enumerate(results):
        if isinstance(res, Exception):
            cleaned_results.append({
                "url": urls[i],
                "bank_name": None,
                "is_official": False,
                "title": None,
                "content": None,
                "status_code": 0,
                "attempt_count": 1,
                "success": False,
                "error": f"Exception: {str(res)}",
            })
        else:
            cleaned_results.append(res)
    return cleaned_results

