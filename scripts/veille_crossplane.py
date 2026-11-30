import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FEEDS = [
    ("GitHub crossplane/crossplane (releases)", "https://github.com/crossplane/crossplane/releases.atom"),
    ("Crossplane Blog", "https://blog.crossplane.io/rss/"),
    ("CNCF Blog", "https://www.cncf.io/blog/feed/"),
]

KEYWORDS = ("crossplane", "composition", "xrd", "provider", "upbound", "control plane", "gitops")
OUT_PATH = "data/veille-crossplane.json"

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
            date_el = entry.find("{*}pubDate") or entry.find("{*}updated") or entry.find("{*}published")

            title = (title_el.text or "").strip() if title_el is not None else ""
            link = ""
            if link_el is not None:
                link = link_el.attrib.get("href") or (link_el.text or "").strip()

            raw_date = (date_el.text or "").strip() if date_el is not None else ""
            date_str = raw_date[:10] if len(raw_date) >= 10 else datetime.now(timezone.utc).strftime("%Y-%m-%d")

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

    seen = set()
    merged = []
    for art in collected + existing:
        if art["link"] in seen:
            continue
        seen.add(art["link"])
        merged.append(art)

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
