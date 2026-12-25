"""Find missing LinkedIn URLs with the Tavily search API."""
import os

import requests

from models import Leader


def add_linkedin_urls(leaders: list[Leader], company: str) -> None:
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return
    for person in [p for p in leaders if not p.linkedin_url][:5]:
        try:
            r = requests.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {key}"},
                json={"query": f"{person.name} {company} LinkedIn", "include_domains": ["linkedin.com"]},
                timeout=20,
            )
            r.raise_for_status()
            for hit in r.json().get("results", []):
                title = hit.get("title", "").lower()
                # name and company must both match, to avoid a namesake
                if "/in/" in hit["url"] and person.name.lower() in title and company.lower() in title:
                    person.linkedin_url = hit["url"]
                    break
        except requests.RequestException as e:
            print(f"  search failed for {person.name}: {e}")
