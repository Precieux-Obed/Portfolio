import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

FEEDS = [
    ("GitHub crossplane/crossplane (releases)", "https://github.com/crossplane/crossplane/releases.atom"),
    ("Crossplane Blog", "https://blog.crossplane.io/rss/"),
    ("CNCF Blog", "https://www.cncf.io/blog/feed/"),
]

KEYWORDS = ("crossplane", "composition", "xrd", "provider", "upbound", "control plane", "gitops")
OUT_PATH = "data/veille-crossplane.json"

def parse_date(raw):
    """Convertit la date du flux (RSS ou Atom) en AAAA-MM-JJ."""
    if not raw:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        # Format Atom : 2026-10-08T14:00:00Z
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError:
        pass
    try:
        # Format RSS : Thu, 08 Oct 2026 14:00:00 GMT
        return parsedate_to_datetime(raw).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def fetch_feed(source_name, url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for entry in root.findall(".//{*}item") + root.findall(".//{*}entry"):
            title_el = entry.find("{*}title")
            link_el = entry.find("{*}link")
            # Attention : un élément XML sans enfant vaut False, donc on teste "is None"
            date_el = None
            for tag in ("{*}pubDate", "{*}published", "{*}updated"):
                date_el = entry.find(tag)
                if date_el is not None:
                    break

            title = (title_el.text or "").strip() if title_el is not None else ""
            link = ""
            if link_el is not None:
                link = link_el.attrib.get("href") or (link_el.text or "").strip()

            raw_date = (date_el.text or "").strip() if date_el is not None else ""
            date_str = parse_date(raw_date)

            if not title or not link:
                continue
            if "crossplane" not in source_name.lower():
                if not any(k in title.lower() for k in KEYWORDS):
                    continue

            items.append({
                "date": date_str,
                "source": source_name,
                "title": title,
                "link": link,
            })
    except Exception as e:
        print(f"[!] Erreur sur {source_name}: {e}")
    return items

def main():
    os.makedirs("data", exist_ok=True)
    existing = []
    if os.path.exists(OUT_PATH):
        try:
            with open(OUT_PATH, "r", encoding="utf-8") as f:
                existing = json.load(f).get("articles", [])
        except Exception:
            existing = []

    collected = []
    for name, url in FEEDS:
        collected.extend(fetch_feed(name, url))

    # Date d'ajout dans le tableau : on garde celle déjà connue, sinon c'est aujourd'hui
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    deja_vus = {}
    for art in existing:
        # Anciens articles sans "added" : leur ancienne "date" était justement le jour d'ajout
        deja_vus[art["link"]] = art.get("added") or art.get("date") or today

    seen = set()
    merged = []
    for art in collected + existing:
        if art["link"] in seen:
            continue
        seen.add(art["link"])
        art["added"] = deja_vus.get(art["link"], today)
        merged.append(art)

    # Tri : les articles publiés le plus récemment en premier
    merged.sort(key=lambda x: x["date"], reverse=True)
    merged = merged[:30]

    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "articles": merged,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"OK : {len(merged)} articles enregistrés dans {OUT_PATH}")

if __name__ == "__main__":
    main()
