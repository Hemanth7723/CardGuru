"""
Web Scraper Tool — Fetches credit card data from trusted Indian financial sites.
Uses httpx for async-friendly HTTP requests and BeautifulSoup for parsing.
"""
import asyncio
import httpx
from typing import Optional
from google.adk.tools import ToolContext

TRUSTED_DOMAINS = [
    "cardexpert.in",
    "cardinsider.com",       # Added: detailed Indian CC reviews & comparisons
    "paisabazaar.com",
    "bankbazaar.com",
    "etmoney.com",
    "moneycontrol.com",
    "finology.in",
    "livemint.com",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}


def search_web_for_card(
    query: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Searches the live web for credit card details, features, annual fees, and reviews in India.
    Use this when a card or bank is not found in the local database or when live updated information is needed.

    Args:
        query: Search query (e.g. 'Cheq credit card India', 'HSBC Live+ annual fee', etc.)

    Returns:
        Dict with search query and list of web results with title, snippet, and link.
    """
    clean_query = (query or "").strip()
    if not clean_query:
        return {"query": query, "results": []}

    search_term = clean_query
    if "credit card" not in search_term.lower():
        search_term += " credit card"
    if "india" not in search_term.lower():
        search_term += " India"

    results = []
    try:
        url = "https://html.duckduckgo.com/html/"
        data = {"q": search_term}
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            resp = client.post(url, data=data, headers=HEADERS)
            if resp.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                for r in soup.select(".result__body")[:6]:
                    title_elem = r.select_one(".result__title")
                    snippet_elem = r.select_one(".result__snippet")
                    url_elem = r.select_one(".result__url")
                    title = title_elem.get_text(strip=True) if title_elem else ""
                    snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                    link = url_elem.get_text(strip=True) if url_elem else ""
                    if title and snippet:
                        results.append({
                            "title": title,
                            "snippet": snippet,
                            "link": link,
                        })
    except Exception as e:
        return {"query": search_term, "error": str(e), "results": []}

    return {
        "query": search_term,
        "count": len(results),
        "results": results,
    }



def scrape_card_page(
    url: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Scrapes a credit card detail page from a trusted Indian financial website.
    
    Args:
        url: URL of the credit card page to scrape.
    
    Returns:
        Dict with scraped card data fields, or error dict if scraping fails.
    """
    # Safety check: only scrape trusted domains
    if not any(domain in url for domain in TRUSTED_DOMAINS):
        return {
            "error": f"Domain not in trusted list. Only scraping: {TRUSTED_DOMAINS}",
            "url": url,
        }
    
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            response = client.get(url, headers=HEADERS)
            response.raise_for_status()
    except httpx.TimeoutException:
        return {"error": "Request timed out", "url": url}
    except httpx.HTTPStatusError as e:
        return {"error": f"HTTP {e.response.status_code}", "url": url}
    except Exception as e:
        return {"error": str(e), "url": url}
    
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Generic extraction — research_agent's LLM will interpret the text
        title = soup.find("title")
        title_text = title.get_text(strip=True) if title else ""
        
        # Get main content text (strip nav/footer noise)
        for tag in soup(["nav", "footer", "script", "style", "header"]):
            tag.decompose()
        
        main_text = soup.get_text(separator="\n", strip=True)
        # Limit to first 3000 chars to avoid token overflow
        main_text = main_text[:3000]
        
        return {
            "url": url,
            "title": title_text,
            "content": main_text,
            "scraped": True,
        }
    except Exception as e:
        return {"error": f"Parse error: {str(e)}", "url": url}


async def async_scrape_card_page(
    url: str,
    client: Optional[httpx.AsyncClient] = None,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """Asynchronously scrapes a credit card detail page in parallel."""
    if not any(domain in url for domain in TRUSTED_DOMAINS):
        return {
            "error": f"Domain not in trusted list. Only scraping: {TRUSTED_DOMAINS}",
            "url": url,
        }
    
    close_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=8.0, follow_redirects=True)
        close_client = True

    try:
        response = await client.get(url, headers=HEADERS)
        response.raise_for_status()

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.find("title")
        title_text = title.get_text(strip=True) if title else ""

        for tag in soup(["nav", "footer", "script", "style", "header"]):
            tag.decompose()

        main_text = soup.get_text(separator="\n", strip=True)
        return {
            "url": url,
            "title": title_text,
            "content": main_text[:3000],
            "scraped": True,
        }
    except Exception as e:
        return {"error": str(e), "url": url, "scraped": False}
    finally:
        if close_client:
            await client.aclose()


async def async_batch_scrape(
    urls: list[str],
    tool_context: Optional[ToolContext] = None,
) -> list[dict]:
    """Scrapes multiple pages concurrently in parallel via asyncio.gather."""
    if not urls:
        return []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        tasks = [async_scrape_card_page(u, client=client, tool_context=tool_context) for u in urls]
        return await asyncio.gather(*tasks, return_exceptions=False)


def save_card_data(
    cards: list,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Saves the fetched live card data list to session state.
    
    Args:
        cards: List of card data dicts.
    
    Returns:
        Confirmation message.
    """
    if tool_context is None:
        return "Error: No tool context available."
    tool_context.state["live_card_data"] = cards
    return f"Successfully saved {len(cards)} cards to session state (live_card_data)."

