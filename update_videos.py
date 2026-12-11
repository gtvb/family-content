import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 ou anterior
    import tomli as tomllib

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
NS = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; daily-video-list/1.0)"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def normalize(text):
    text = unicodedata.normalize("NFD", text.casefold())
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    return " ".join(text.split())


def channel_id(url):
    page = fetch(url)
    # Os canais aparecem com nomes de campo diferentes no HTML do YouTube.
    patterns = (
        r'"externalId"\s*:\s*"(UC[\w-]{22})"',
        r'"channelId"\s*:\s*"(UC[\w-]{22})"',
        r'"browseId"\s*:\s*"(UC[\w-]{22})"',
        r'<meta[^>]+itemprop="channelId"[^>]+content="(UC[\w-]{22})"',
        r'<link[^>]+itemprop="url"[^>]+href="https://www\.youtube\.com/channel/(UC[\w-]{22})',
    )
    for pattern in patterns:
        match = re.search(pattern, page)
        if match:
            return match.group(1)
    if "consent.youtube.com" in page or "Before you continue" in page:
        reason = "o YouTube retornou a página de consentimento"
    elif "unusual traffic" in page.lower() or "captcha" in page.lower():
        reason = "o YouTube bloqueou temporariamente a consulta"
    else:
        reason = "o formato da página não continha um ID reconhecível"
    raise RuntimeError(f"Não consegui identificar o canal ({reason}): {url}")


def main():
    config = tomllib.loads((ROOT / "channels.toml").read_text(encoding="utf-8"))
    now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    cutoff = now - timedelta(hours=24)
    results = []
    failures = []
    for channel in config["channels"]:
        try:
            cid = channel_id(channel["url"])
            xml = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            feed = ET.fromstring(xml)
            includes = [normalize(term) for term in channel.get("include", []) if normalize(term)]
            recent_entries = []
            for entry in feed.findall("atom:entry", NS):
                published = entry.findtext("atom:published", namespaces=NS)
                published_at = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Sao_Paulo")) if published else None
                if not published_at or not cutoff <= published_at <= now:
                    continue
                title = entry.findtext("atom:title", default="", namespaces=NS)
                recent_entries.append((entry, title, published))
                if any(term in normalize(title) for term in includes):
                    results.append({
                        "date": published_at.date().isoformat(),
                        "title": title,
                        "channel": channel["name"],
                        "url": entry.find("atom:link", NS).attrib["href"],
                        "published": published,
                    })
            matched = sum(any(term in normalize(title) for term in includes) for _, title, _ in recent_entries)
            print(f"{channel['name']}: {len(recent_entries)} vídeo(s) nas últimas 24h; {matched} match(es).")
            for _, title, _ in recent_entries:
                marker = "MATCH" if any(term in normalize(title) for term in includes) else "sem match"
                print(f"  [{marker}] {title}")
        except Exception as error:
            message = f"{channel['name']}: {error}"
            failures.append(message)
            print(f"ERRO — {message}")

    if failures:
        raise RuntimeError("Falha ao buscar um ou mais canais; site anterior preservado. Veja os erros acima.")
    results.sort(key=lambda video: video["published"], reverse=True)
    DIST.mkdir(exist_ok=True)
    (DIST / "index.html").write_text((ROOT / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
    (DIST / "videos.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
