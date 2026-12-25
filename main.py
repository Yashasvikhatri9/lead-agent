"""Usage: python main.py [domain ...]"""
import json
import sys

from dotenv import load_dotenv
from playwright.sync_api import Browser, sync_playwright

from crawler import crawl
from extractor import extract
from search import add_linkedin_urls

DEFAULT_DOMAINS = ["postman.com", "supabase.com", "vapi.ai"]


def enrich(browser: Browser, domain: str) -> dict:
    site = crawl(browser, domain)
    record = {"domain": domain, "status": "failed", "pages_crawled": site["pages"], "errors": site["errors"]}
    if not site["pages"]:
        return record

    info, usage = extract(domain, site["text"], site["linkedin"])

    # check the facts we can check ourselves
    info.contact_emails = sorted(site["emails"])
    page_text = site["text"].lower()
    info.leadership = [p for p in info.leadership if " " in p.name.strip() and p.name.lower() in page_text]
    for person in info.leadership:
        if person.linkedin_url and person.linkedin_url.rstrip("/") not in site["linkedin"]:
            person.linkedin_url = None
    add_linkedin_urls(info.leadership, domain.split(".")[0])

    record.update(status="success", data=info.model_dump(), usage=usage)
    return record


def main() -> None:
    load_dotenv()
    domains = sys.argv[1:] or DEFAULT_DOMAINS
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for domain in domains:
            print(f"Processing {domain} ...")
            try:
                record = enrich(browser, domain)
            except Exception as e:  # LLM error etc. -> record it and move on
                record = {"domain": domain, "status": "failed", "errors": [f"{type(e).__name__}: {e}"]}
            print(f"  {record['status']}")
            results.append(record)
            # save after every domain so nothing is lost if the run is stopped
            with open("output.json", "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
        browser.close()
    print("Saved output.json")


if __name__ == "__main__":
    main()
