import json
from datetime import datetime, timedelta
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select

from app.models.web_intelligence import WebIntelligenceCache


CACHE_TTL_SECONDS = 21600

TRIGGER_CONDITIONS = {
    "keywords": ["review", "trustpilot", "g2", "twitter", "post publicly", "capterra"],
    "sentiment_threshold": -0.6,
    "categories": ["Complaint"],
    "urgencies": ["High", "Critical"],
}


def should_trigger_scrape(classification, body: str) -> bool:
    body_lower = body.lower()
    for kw in TRIGGER_CONDITIONS["keywords"]:
        if kw.lower() in body_lower:
            return True
    if classification.sentiment_score < TRIGGER_CONDITIONS["sentiment_threshold"]:
        return True
    if classification.category in TRIGGER_CONDITIONS["categories"]:
        return True
    if classification.urgency in TRIGGER_CONDITIONS["urgencies"]:
        return True
    return False


async def check_robots_txt(domain: str) -> bool:
    url = f"https://{domain}/robots.txt"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                rp = RobotFileParser()
                rp.parse(resp.text.splitlines())
                return rp.can_fetch("*", f"https://{domain}/")
            return True
    except Exception:
        return True


async def scrape_with_cache(source: str, url: str, redis, db) -> dict:
    try:
        cache_key = f"scrape:{source}:{url}"
        cached = await redis.get(cache_key)
        if cached:
            return json.loads(cached)

        parsed = urlparse(url)
        domain = parsed.netloc or parsed.hostname
        if domain and not await check_robots_txt(domain):
            return {"error": "Blocked by robots.txt", "fallback": True}

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()
            html_text = resp.text

        soup = BeautifulSoup(html_text, "html.parser")
        page_text = soup.get_text(separator=" ", strip=True)

        data = {
            "source": source,
            "url": url,
            "text_snippet": page_text[:2000],
            "scraped_at": datetime.utcnow().isoformat(),
        }

        cache_data = json.dumps(data, default=str)
        await redis.setex(cache_key, CACHE_TTL_SECONDS, cache_data)

        record = WebIntelligenceCache(
            source_url=url,
            target_entity=source,
            scraped_data=data,
            scraped_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(seconds=CACHE_TTL_SECONDS),
        )
        db.add(record)
        await db.commit()

        return data
    except Exception as e:
        return {"error": str(e), "fallback": True}


def parse_review_page(html_text: str, source: str) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")
    reviews = []
    for item in soup.select("[class*=review], [class*=Review]"):
        title_el = item.select_one("[class*=title], [class*=Title]")
        body_el = item.select_one("[class*=body], [class*=Body], [class*=text], [class*=Text]")
        rating_el = item.select_one("[class*=rating], [class*=Rating]")
        reviews.append({
            "title": title_el.get_text(strip=True) if title_el else "",
            "body": body_el.get_text(strip=True) if body_el else "",
            "rating": rating_el.get_text(strip=True) if rating_el else "",
        })
    return {"source": source, "reviews": reviews, "total": len(reviews)}
