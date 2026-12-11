import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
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
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    results = []
    for channel in config["channels"]:
        cid = channel_id(channel["url"])
        xml = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
        feed = ET.fromstring(xml)
        includes = [term.casefold() for term in channel["include"]]
        excludes = [term.casefold() for term in channel.get("exclude", [])]
        for entry in feed.findall("atom:entry", NS):
            published = entry.findtext("atom:published", namespaces=NS)
            if not published or datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Sao_Paulo")).date() != today:
                continue
            title = entry.findtext("atom:title", default="", namespaces=NS)
            normalized = title.casefold()
            if any(term in normalized for term in includes) and not any(term in normalized for term in excludes):
                results.append({
                    "date": today.isoformat(),
                    "title": title,
                    "channel": channel["name"],
                    "url": entry.find("atom:link", NS).attrib["href"],
                    "published": published,
                })
    results.sort(key=lambda video: video["published"], reverse=True)
    DIST.mkdir(exist_ok=True)
    (DIST / "index.html").write_text((ROOT / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
    (DIST / "videos.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
