"""Open a company site in a headless browser and keep only the useful text."""
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import Browser, Error as PlaywrightError

KEYWORDS = ["about", "team", "company", "leadership", "contact", "pricing"]
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
BLOCK_SIGNS = ["just a moment...", "verify you are human", "access denied", "are you a robot"]
MAX_SUBPAGES = 5
CHARS_PER_PAGE = 2500  # keeps the prompt small enough for free tier limits


def fetch(browser: Browser, url: str) -> str:
    """Return the rendered HTML of a page. Raises if the page can't be used."""
    page = browser.new_page()
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        if response and response.status >= 400:
            raise RuntimeError(f"HTTP {response.status}")
        try:
            # give JavaScript a chance to render; some sites never go idle
            page.wait_for_load_state("networkidle", timeout=8_000)
        except PlaywrightError:
            pass
        html = page.content()
        start = (page.title() + " " + page.inner_text("body")[:500]).lower()
        if any(sign in start for sign in BLOCK_SIGNS):
            raise RuntimeError("blocked by bot protection")
        return html
    finally:
        page.close()


def find_links(html: str, base_url: str, domain: str) -> tuple[list[str], list[str]]:
    """Return (relevant subpages, LinkedIn profile links)."""
    subpages: dict[str, int] = {}
    linkedin: list[str] = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        url = urljoin(base_url, a["href"]).split("#")[0].split("?")[0].rstrip("/")
        parsed = urlparse(url)
        host = parsed.netloc.lower().removeprefix("www.")
        if host.endswith("linkedin.com") and "/in/" in parsed.path:
            linkedin.append(url)
        elif host == domain:
            path = parsed.path.lower()
            if path.startswith(("/solutions", "/customers", "/blog")):
                continue  # customer quotes live here
            for rank, word in enumerate(KEYWORDS):
                if word in path:
                    # prefer better keywords, then shorter paths
                    subpages[url] = rank * 1000 + len(path)
                    break
    ordered = sorted(subpages, key=subpages.get)
    return ordered[:MAX_SUBPAGES], sorted(set(linkedin))


def find_emails(html: str) -> set[str]:
    """Regex on visible text and mailto links, so emails are never made up."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "svg"]):
        tag.decompose()
    mailtos = " ".join(a["href"] for a in soup.select('a[href^="mailto:"]'))
    found = EMAIL_RE.findall(soup.get_text(" ") + " " + mailtos)
    junk = (".png", ".jpg", ".svg", ".webp", "example.com")
    return {e.lower() for e in found if not e.lower().endswith(junk)}


def clean_text(html: str) -> str:
    """Drop scripts, styles and navigation, then return plain text lines."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "svg", "noscript", "iframe", "nav", "header", "footer", "form"]):
        tag.decompose()
    lines = (line.strip() for line in soup.get_text("\n").splitlines())
    unique = dict.fromkeys(line for line in lines if line)  # removes repeats
    return "\n".join(unique)


def crawl(browser: Browser, domain: str) -> dict:
    """Crawl homepage + subpages. A failed subpage is noted and skipped."""
    result = {"text": "", "emails": set(), "linkedin": set(), "pages": [], "errors": []}
    home = f"https://{domain}"
    queue = [home]
    for url in queue:  # queue grows after the homepage is read
        try:
            html = fetch(browser, url)
            subpages, linkedin = find_links(html, url, domain)
            if url == home:
                # if the homepage hides its links, still try the common paths
                queue.extend(subpages or [f"{home}/{p}" for p in ("about", "company", "contact", "pricing")])
            result["linkedin"].update(linkedin)
            result["emails"].update(find_emails(html))
            result["text"] += f"\n\n## PAGE: {url}\n{clean_text(html)[:CHARS_PER_PAGE]}"
            result["pages"].append(url)
        except Exception as e:  # one bad page must not stop the run
            result["errors"].append(f"{url}: {str(e).splitlines()[0]}")
            if url == home:
                queue.extend(f"{home}/{p}" for p in ("about", "company", "contact"))
    return result
