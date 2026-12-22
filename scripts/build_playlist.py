#!/usr/bin/env python3
"""Build a merged Brazil + Rio Grande do Sul free-to-air IPTV playlist."""
import json
import re
import sys
import time
import urllib.parse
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
RADIO_BR = "https://nexonic-technologies.github.io/nexonic-iptv/playlists/radio/countries/br.m3u"
RADIO_BROWSER_HOSTS = (
    "https://de1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://all.api.radio-browser.info",
)

RS_NAME = re.compile(
    r"\b(tve\s*[- ]?rs|tv\s*passo\s*fundo|unitv\s*porto\s*alegre|"
    r"band\s*rs|tv\s*pampa|rdc\s*tv|tv\s*assembleia\s*rs|"
    r"tv\s*c[aâ]mara\s*(?:rs|porto\s*alegre)|tvcom\s*rs)\b",
    re.I,
)


RS_RADIO = re.compile(
    r"porto\s*alegre|santa\s*maria|passo\s*fundo|caxias\s*do\s*sul|"
    r"santa\s*rosa|pelotas|erechim|lju[ií]|bento\s*gonçalves|"
    r"cruz\s*alta|santo\s*[aâ]ngelo|uruguaiana|bag[eé]|carazinho|"
    r"frederico\s*westphalen|rio\s*grande\s*do\s*sul|"
    r"rádio\s*gaúcha|atlântida|rádio\s*campeira|terra\s*gaúcha|"
    r"cisma\s*gaud[eé]ria|gaud[eé]ria\s*das\s*miss[oõ]es|"
    r"mix\s*cidade|rádio\s*gaud[eé]ria",
    re.I,
)


def download_radio_browser():
    """Fetch national and dedicated RS results through independent API mirrors."""
    common = {
        "countrycode": "BR",
        "hidebroken": "true",
        "order": "votes",
        "reverse": "true",
    }

    def request_stations(host, params):
        url = f"{host}/json/stations/search?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Matrix-IPTV-RS/1.0 (public radio playlist aggregator)"},
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, list):
            raise ValueError("resposta JSON inesperada")
        return payload

    errors = []
    for host in RADIO_BROWSER_HOSTS:
        try:
            national = request_stations(host, {**common, "limit": "2000"})
            if not national:
                raise ValueError("catálogo nacional vazio")
            regional = []
            try:
                regional = request_stations(
                    host, {**common, "state": "Rio Grande do Sul", "limit": "1000"}
                )
            except Exception as exc:
                print(f"AVISO: consulta específica do RS falhou em {host}: {exc}", file=sys.stderr)

            merged = {}
            for station in national + regional:
                identity = station.get("stationuuid") or station.get("url_resolved") or station.get("url")
                if identity:
                    merged.setdefault(identity, station)
            print(
                f"Radio Browser ({host}): {len(national)} nacionais + "
                f"{len(regional)} resultados específicos do RS; {len(merged)} únicos"
            )
            return list(merged.values())
        except Exception as exc:
            errors.append(f"{host}: {exc}")
            print(f"AVISO: Radio Browser indisponível em {host}: {exc}", file=sys.stderr)
    raise RuntimeError("todos os espelhos Radio Browser falharam: " + " | ".join(errors))

def m3u_attr(value):
    return str(value or "").replace("&", "&amp;").replace('"', "'").replace("\r", " ").replace("\n", " ").strip()


def radio_browser_records(stations):
    """Convert only checked Brazilian Radio Browser stations into M3U records."""
    records = []
    for station in stations:
        if str(station.get("countrycode", "")).upper() != "BR":
            continue
        if str(station.get("lastcheckok", "0")) not in ("1", "True", "true"):
            continue
        url = (station.get("url_resolved") or station.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        name = m3u_attr(station.get("name"))
        if not name:
            continue
        state = (station.get("state") or "").strip().casefold()
        subdivision = (station.get("iso_3166_2") or station.get("countrysubdivisioncode") or "").upper()
        is_rs = subdivision == "BR-RS" or state in ("rio grande do sul", "rs", "br-rs") or bool(RS_RADIO.search(name + " " + state))
        group = "Rádios - RS" if is_rs else "Rádios - Brasil"
        uuid = m3u_attr(station.get("stationuuid"))
        if not uuid:
            continue
        logo = m3u_attr(station.get("favicon"))
        attrs = [f'tvg-id="radio-browser-{uuid}"', f'group-title="{group}"']
        if logo.startswith(("http://", "https://")):
            attrs.append(f'tvg-logo="{logo}"')
        meta = f'#EXTINF:-1 {" ".join(attrs)},{name}'
        records.append({
            "meta": meta,
            "directives": [],
            "url": url,
            "source": "Radio Browser",
            "mode": "radio-rs" if is_rs else "radio-br",
        })
    return records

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
    namespace = "radio:" if record.get("mode") in ("radio-rs", "radio-br") else ""
    if name_key:
        return namespace + name_key
    cid = channel_id(record["meta"])
    cid = re.sub(r"@(?:SD|HD|FHD|UHD)$", "", cid, flags=re.I)
    return namespace + cid.casefold()

def set_group(meta, group):
    safe = group.replace('"', "'")
    if re.search(r'\bgroup-title="[^"]*"', meta, re.I):
        return re.sub(r'\bgroup-title="[^"]*"', f'group-title="{safe}"', meta, count=1, flags=re.I)
    return meta.replace(",", f' group-title="{safe}",', 1)

def set_name(meta, name):
    return meta.split(",", 1)[0] + "," + name

def category(record):
    """Return a stable, player-friendly category independent of provider."""
    if record.get("mode") in ("regional", "regional-filter"):
        return "RS - Regionais"
    if record.get("mode") == "radio-rs":
        return "Rádios - RS"
    if record.get("mode") == "radio-br":
        return "Rádios - Brasil"
    meta = record["meta"]
    name = channel_name(meta).casefold()
    original = re.search(r'\bgroup-title="([^"]*)"', meta, re.I)
    raw = (original.group(1) if original else "").casefold()
    text = raw + " " + name
    rules = [
        ("Notícias", r"not[ií]cia|news|jornal|breaking|economia|business|finan|cnn|bbc|jp news|bloomberg"),
        ("Esportes", r"esporte|sport|futebol|football|soccer|nba|nfl|ufc|olimp|surfe|surf|combate"),
        ("Infantil", r"infantil|kids|crian|baby shark|nick jr|nickelodeon|bob esponja|dora a aventureira|morang"),
        ("Filmes", r"filme|movies|cinema|cine|adrenalina pura|paramount|lionsgate|movie"),
        ("Séries", r"s[eé]rie|series|drama|sitcom|investiga[cç][aã]o|crime|ncis|csi|macgyver|charmed"),
        ("Novelas", r"novela|novelas|novel|telenovela"),
        ("Documentários", r"document[aá]rio|documentary|natureza|nature|animal|hist[oó]ria|history|discovery|science|ci[eê]ncia"),
        ("Música", r"m[uú]sica|music|clipe|clips|mtv|vevo|show"),
        ("Comédia", r"com[eé]dia|comedy|humor|south park|mr\. bean"),
        ("Anime e desenhos", r"anime|cartoon|beyblade|naruto|inuyasha|avatar|tartarugas ninja|death note"),
        ("Reality e variedades", r"reality|culin[aá]ria|masterchef|estilo de vida|lifestyle|viagem|travel|fashion"),
        ("Religiosos", r"relig|gospel|cat[oó]lic|evang[eé]lic|fé|faith"),
        ("Educação", r"educa[cç][aã]o|educational|universidade|universit[yá]rio"),
    ]
    for label, pattern in rules:
        if re.search(pattern, text, re.I):
            return "Brasil - " + label
    raw = re.sub(r"^(pluto|nexonic|nexus)\s*[-:]\s*", "", raw, flags=re.I).strip()
    if raw:
        aliases = {"tv brasileira": "Variedades", "brasil": "Variedades",
                   "entretenimento": "Entretenimento", "variedades": "Variedades"}
        label = aliases.get(raw, raw[:1].upper() + raw[1:])
        return "Brasil - " + label
    return "Brasil - Variedades"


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

    # Add free radio streams from Nexonic. Separate RS stations from the national catalogue.
    try:
        radio_records = parse_m3u(download(RADIO_BR), "Nexonic Rádios Brasil")
        rs_radios = []
        br_radios = []
        for r in radio_records:
            label = channel_name(r["meta"]) + " " + r["meta"]
            if RS_RADIO.search(label):
                r["mode"] = "radio-rs"
                rs_radios.append(r)
            else:
                r["mode"] = "radio-br"
                br_radios.append(r)
        collected.extend(rs_radios)
        collected.extend(br_radios)
        print(f"Nexonic Rádios: {len(rs_radios)} RS + {len(br_radios)} Brasil")
    except Exception as exc:
        errors.append(f"Nexonic Rádios: {exc}")
        print(f"AVISO: falha ao obter rádios Nexonic: {exc}", file=sys.stderr)

    # Radio Browser is a second, independent radio catalogue. Keep it optional:
    # Nexonic remains usable if every Radio Browser mirror is unavailable.
    try:
        rb_stations = download_radio_browser()
        rb_records = radio_browser_records(rb_stations)
        collected.extend(rb_records)
        rb_rs = sum(1 for r in rb_records if r["mode"] == "radio-rs")
        print(f"Radio Browser: {rb_rs} RS + {len(rb_records) - rb_rs} Brasil após filtros")
    except Exception as exc:
        errors.append(f"Radio Browser: {exc}")
        print(f"AVISO: falha ao obter Radio Browser; mantendo rádios Nexonic: {exc}", file=sys.stderr)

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
        '#EXTM3U url-tvg="https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz,https://dearbulut.github.io/iptv/epg/br.xml.gz" x-tvg-url="https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz,https://dearbulut.github.io/iptv/epg/br.xml.gz"',
        "# Gerada automaticamente; categorias normalizadas; atualizacao a cada seis horas.",
    ]
    kept = 0
    entries = []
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
        group = category(r)
        is_backup = occurrence > 0 or source == "Nexus Backup"
        if is_backup and r.get("mode") not in ("radio-rs", "radio-br"):
            group = "Backups"
        if is_backup:
            suffix = f" [Backup - {source}]"
            if suffix.casefold() not in name.casefold():
                name += suffix
        meta = set_group(set_name(r["meta"], name), group)
        order = (0 if group.startswith("RS -") else 1 if group.startswith("Brasil -") else 2 if group == "Rádios - RS" else 3 if group == "Rádios - Brasil" else 4)
        entries.append({
            "sort": (order, group.casefold(), name.casefold(), occurrence),
            "meta": meta, "directives": r["directives"], "url": url,
        })
    entries.sort(key=lambda item: item["sort"])
    for entry in entries:
        output.append(entry["meta"])
        output.extend(entry["directives"])
        output.append(entry["url"])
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
