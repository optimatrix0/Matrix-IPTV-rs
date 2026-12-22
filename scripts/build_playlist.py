#!/usr/bin/env python3
"""Build a merged Brazil + Rio Grande do Sul free-to-air IPTV playlist."""
import re
import sys
import time
import urllib.request
from collections import defaultdict

SOURCES = [
    ("IPTV-org RS", "https://iptv-org.github.io/iptv/subdivisions/br-rs.m3u", "regional"),
    ("IPTV-org Passo Fundo", "https://iptv-org.github.io/iptv/cities/brpfo.m3u", "regional"),
    ("IPTV-org Porto Alegre", "https://iptv-org.github.io/iptv/cities/brpoa.m3u", "regional"),
    ("Free-TV RS", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_brazil.m3u8", "regional-filter"),
    ("Pluto TV Brasil", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plutotv_br.m3u", "all"),
    ("Nexonic Brasil", "https://nexonic-technologies.github.io/nexonic-iptv/playlists/countries/br.m3u", "all"),
    ("Nexus Brasil", "https://dearbulut.github.io/iptv/playlists/country/br.m3u", "all"),
]
NEXUS_INDEX = "https://dearbulut.github.io/iptv/playlists/index.m3u"

RS_NAME = re.compile(
    r"\b(tve\s*[- ]?rs|tv\s*passo\s*fundo|unitv\s*porto\s*alegre|"
    r"band\s*rs|tv\s*pampa|rdc\s*tv|tv\s*assembleia\s*rs|"
    r"tv\s*c[aâ]mara\s*(?:rs|porto\s*alegre)|tvcom\s*rs)\b",
    re.I,
)

def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 IPTV-RS-Playlist/1.0"})
    last_error = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                return response.read().decode("utf-8-sig", errors="replace")
        except Exception as exc:
            last_error = exc
            if attempt < 3:
                wait = attempt * 3
                print(f"Falha temporária; nova tentativa em {wait}s ({attempt}/3): {url}", file=sys.stderr)
                time.sleep(wait)
    raise last_error

def parse_m3u(text, source):
    records, meta, directives = [], None, []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            meta, directives = line, []
        elif meta and line.startswith("#"):
            directives.append(line)
        elif meta and not line.startswith("#"):
            records.append({"meta": meta, "directives": directives[:], "url": line, "source": source})
            meta, directives = None, []
    return records

def channel_name(meta):
    return meta.split(",", 1)[1].strip() if "," in meta else "Canal sem nome"

def channel_id(meta):
    m = re.search(r'\btvg-id="([^"]*)"', meta, re.I)
    return m.group(1).strip() if m else ""

def clean_name(name):
    name = re.sub(r"\s*\([^)]*(?:p|i|SD|HD|4K)[^)]*\)", "", name, flags=re.I)
    name = re.sub(r"\s+\[(?:Not 24/7|Backup)[^\]]*\]", "", name, flags=re.I)
    return re.sub(r"[^a-z0-9]+", "", name.casefold())

def key(record):
    # Prefer normalized display names so slightly different tvg-id suffixes
    # (for example TVERS.br and TVERS.br@SD) still become one channel family.
    name_key = clean_name(channel_name(record["meta"]))
    if name_key:
        return name_key
    cid = channel_id(record["meta"])
    cid = re.sub(r"@(?:SD|HD|FHD|UHD)$", "", cid, flags=re.I)
    return cid.casefold()

def set_group(meta, group):
    safe = group.replace('"', "'")
    if re.search(r'\bgroup-title="[^"]*"', meta, re.I):
        return re.sub(r'\bgroup-title="[^"]*"', f'group-title="{safe}"', meta, count=1, flags=re.I)
    return meta.replace(",", f' group-title="{safe}",', 1)

def set_name(meta, name):
    return meta.split(",", 1)[0] + "," + name

def main():
    collected = []
    nexus_primary = []
    errors = []
    successful_sources = 0
    for label, url, mode in SOURCES:
        try:
            records = parse_m3u(download(url), label)
            if mode == "regional-filter":
                records = [r for r in records if RS_NAME.search(channel_name(r["meta"]))]
            if records:
                successful_sources += 1
            if label == "Nexus Brasil":
                nexus_primary = records[:]
            for r in records:
                r["mode"] = mode
                collected.append(r)
            print(f"{label}: {len(records)} entradas")
        except Exception as exc:
            errors.append(f"{label}: {exc}")
            print(f"AVISO: falha ao obter {label}: {exc}", file=sys.stderr)

    if successful_sources < 2:
        raise SystemExit(f"Somente {successful_sources} fontes principais responderam com canais; mantendo a playlist anterior.")

    # Nexus index contains all candidate streams, including alternate streams.
    # Keep only alternatives for channels present in the Brazil country playlist.
    if nexus_primary:
        allowed = {key(r) for r in nexus_primary if key(r)}
        try:
            alternatives = parse_m3u(download(NEXUS_INDEX), "Nexus Backup")
            backups = [r for r in alternatives if key(r) in allowed]
            collected.extend(backups)
            print(f"Nexus Backup: {len(backups)} fluxos candidatos")
        except Exception as exc:
            errors.append(f"Nexus Backup: {exc}")
            print(f"AVISO: falha ao obter backups Nexus: {exc}", file=sys.stderr)

    # Exact stream URL de-duplication; alternate URLs remain available as backups.
    seen_urls = set()
    seen_channels = defaultdict(int)
    output = [
        '#EXTM3U url-tvg="https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz,https://dearbulut.github.io/iptv/epg/br.xml.gz"',
        "# Gerada automaticamente; fontes publicas; atualizacao duas vezes ao dia.",
    ]
    kept = 0
    for r in collected:
        url = r["url"]
        if url.casefold() in seen_urls:
            continue
        seen_urls.add(url.casefold())
        name = channel_name(r["meta"])
        channel_key = key(r)
        occurrence = seen_channels[channel_key]
        seen_channels[channel_key] += 1
        source = r["source"]

        if r.get("mode") == "regional":
            group = "RS - " + source
        elif r.get("mode") == "regional-filter":
            group = "RS - Free-TV"
        elif source == "Pluto TV Brasil":
            original = re.search(r'\bgroup-title="([^"]*)"', r["meta"], re.I)
            group = "Pluto - " + (original.group(1) if original else "Brasil")
        elif source == "Nexonic Brasil":
            original = re.search(r'\bgroup-title="([^"]*)"', r["meta"], re.I)
            group = "Nexonic - " + (original.group(1) if original else "Brasil")
        else:
            original = re.search(r'\bgroup-title="([^"]*)"', r["meta"], re.I)
            group = "Nexus - " + (original.group(1) if original else "Brasil")

        # Keep the first stream as the main entry; expose later streams as backups.
        if occurrence > 0 or source == "Nexus Backup":
            group = "Backups"
            suffix = f" [Backup - {source}]"
            if suffix.casefold() not in name.casefold():
                name += suffix

        meta = set_group(set_name(r["meta"], name), group)
        output.append(meta)
        output.extend(r["directives"])
        output.append(url)
        kept += 1

    if kept == 0:
        raise SystemExit("Nenhum canal foi obtido; mantendo a playlist anterior.")
    with open("playlist.m3u", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(output) + "\n")
    print(f"Playlist pronta: {kept} entradas, {len(seen_urls)} URLs unicas.")
    if errors:
        print("Fontes com falha (verifique nos logs): " + " | ".join(errors))

if __name__ == "__main__":
    main()
