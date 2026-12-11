import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

from update_videos import NS, channel_id, fetch, normalize
import xml.etree.ElementTree as ET

ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "channels.toml"
TZ = ZoneInfo("America/Sao_Paulo")


def clear_screen():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def pause():
    input("\nEnter para continuar…")


def header(title):
    print(f"\n  VÍDEOS DO DIA  /  {title}\n  {'─' * 42}\n")


def load_config():
    return tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(channels):
    # JSON strings are valid TOML basic strings for these simple fields.
    lines = ["# Adicione termos em include para filtrar os vídeos.", ""]
    for channel in channels:
        lines.extend([
            "[[channels]]",
            f"name = {json.dumps(channel['name'], ensure_ascii=False)}",
            f"url = {json.dumps(channel['url'], ensure_ascii=False)}",
        ])
        includes = channel.get("include", [])
        if includes:
            encoded = ", ".join(json.dumps(term, ensure_ascii=False) for term in includes)
            lines.append(f"include = [{encoded}]")
        lines.append("")
    fd, temporary = tempfile.mkstemp(prefix="channels-", suffix=".toml", dir=ROOT)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write("\n".join(lines))
        os.replace(temporary, CONFIG_PATH)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def recent_videos(channel):
    cid = channel_id(channel["url"])
    xml = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    root = ET.fromstring(xml)
    now = datetime.now(TZ)
    cutoff = now - timedelta(hours=24)
    videos = []
    for entry in root.findall("atom:entry", NS):
        published = entry.findtext("atom:published", namespaces=NS)
        if not published:
            continue
        published_at = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(TZ)
        if not cutoff <= published_at <= now:
            continue
        videos.append({
            "title": entry.findtext("atom:title", default="", namespaces=NS),
            "url": entry.find("atom:link", NS).attrib["href"],
            "published": published,
        })
    return videos


def choose_channel(channels):
    clear_screen()
    header("ESCOLHER CANAL")
    for index, channel in enumerate(channels, 1):
        print(f"  {index:>2}  {channel['name']}")
    answer = input("\nNúmero do canal (Enter volta): ").strip()
    if not answer:
        return None
    try:
        index = int(answer) - 1
        if index < 0 or index >= len(channels):
            raise ValueError
        return channels[index]
    except ValueError:
        print("Número inválido.")
        pause()
        return None


def search_channel(channels, cache, refresh=False):
    channel = choose_channel(channels)
    if channel is None:
        return
    clear_screen()
    header(f"FEED  /  {channel['name']}")
    if channel["url"] in cache and not refresh:
        videos = cache[channel["url"]]
        print("Usando o feed em memória desta sessão.\n")
    else:
        print("Buscando vídeos publicados nas últimas 24 horas…\n")
        try:
            videos = recent_videos(channel)
            cache[channel["url"]] = videos
        except Exception as error:
            print(f"Não consegui buscar este feed:\n{error}")
            pause()
            return
    if not videos:
        print("Nenhum vídeo encontrado nas últimas 24 horas.")
        pause()
        return

    while True:
        clear_screen()
        header(f"ÚLTIMAS 24H  /  {channel['name']}")
        includes = [normalize(term) for term in channel.get("include", []) if normalize(term)]
        for index, video in enumerate(videos, 1):
            matched = any(term in normalize(video["title"]) for term in includes)
            status = "✓ MATCH" if matched else "sem match"
            time = datetime.fromisoformat(video["published"].replace("Z", "+00:00")).astimezone(TZ).strftime("%d/%m %H:%M")
            print(f"  {index:>2}  [{status}]  {time}\n      {video['title']}\n      {video['url']}\n")

        answer = input("Número para criar uma regra (Enter volta): ").strip()
        if not answer:
            return
        try:
            index = int(answer) - 1
            if index < 0 or index >= len(videos):
                raise ValueError
            video = videos[index]
        except ValueError:
            print("Número inválido.")
            pause()
            continue
        clear_screen()
        header("NOVA REGRA DE INCLUSÃO")
        print(f"Canal: {channel['name']}\nVídeo: {video['title']}\n")
        print("Digite uma frase estável que apareça nos títulos desta série.")
        term = input("Frase de match (Enter cancela): ").strip()
        if not term:
            continue
        channel_config = next(item for item in channels if item["url"] == channel["url"])
        configured = channel_config.setdefault("include", [])
        if any(normalize(existing) == normalize(term) for existing in configured):
            print("Essa regra já existe para o canal.")
            pause()
            continue
        configured.append(term)
        save_config(channels)
        print(f'\nSalvo em channels.toml: include = {json.dumps(term, ensure_ascii=False)}')
        pause()


def add_channel(channels):
    clear_screen()
    header("ADICIONAR CANAL")
    name = input("Nome do canal: ").strip()
    url = input("URL do canal no YouTube: ").strip()
    parsed = urlparse(url)
    if not name or parsed.scheme != "https" or parsed.hostname not in ("youtube.com", "www.youtube.com", "m.youtube.com"):
        print("Informe um nome e uma URL https://www.youtube.com válida.")
        pause()
        return
    if any(channel["url"].rstrip("/").casefold() == url.rstrip("/").casefold() for channel in channels):
        print("Esse canal já está configurado.")
        pause()
        return
    print("\nValidando o canal no YouTube…")
    try:
        cid = channel_id(url)
        fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    except Exception as error:
        print(f"Não consegui validar o canal: {error}")
        pause()
        return
    channels.append({"name": name, "url": url})
    save_config(channels)
    print("Canal adicionado ao channels.toml.")
    pause()


def main():
    cache = {}
    while True:
        try:
            channels = load_config()["channels"]
        except Exception as error:
            print(f"Erro ao ler channels.toml: {error}")
            return
        clear_screen()
        header("MENU")
        print("  1  Buscar vídeos (últimas 24 horas)")
        print("  2  Atualizar feed")
        print("  3  Adicionar canal")
        print("  0  Sair")
        choice = input("\nOpção: ").strip()
        if choice == "1":
            search_channel(channels, cache)
        elif choice == "2":
            search_channel(channels, cache, refresh=True)
        elif choice == "3":
            add_channel(channels)
        elif choice == "0":
            return
        else:
            print("\nOpção inválida.")
            pause()


if __name__ == "__main__":
    main()
