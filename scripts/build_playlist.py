#!/usr/bin/env python3
"""Build a merged Brazil + Rio Grande do Sul free-to-air IPTV playlist."""
import base64
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict

from scripts.check_streams import filter_working_entries

SOURCES = [
    ("IPTV-org RS", "https://iptv-org.github.io/iptv/subdivisions/br-rs.m3u", "regional"),
    ("IPTV-org Passo Fundo", "https://iptv-org.github.io/iptv/cities/brpfo.m3u", "regional"),
    ("IPTV-org Porto Alegre", "https://iptv-org.github.io/iptv/cities/brpoa.m3u", "regional"),
    ("Free-TV RS", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_brazil.m3u8", "regional-filter"),
    ("IPTV-org Brasil (descoberta RS)", "https://iptv-org.github.io/iptv/countries/br.m3u", "regional-discovery"),
    ("Nexonic Brasil", "https://nexonic-technologies.github.io/nexonic-iptv/playlists/countries/br.m3u", "all"),
    ("Nexus Brasil", "https://dearbulut.github.io/iptv/playlists/country/br.m3u", "all"),
    ("IPTV-BR estáveis", "https://raw.githubusercontent.com/josemtocco/iptv-br-updater/main/playlists/canais_br_estaveis.m3u", "verified-br"),
    ("Runtime.tv Brasil (FAST)", "https://raw.githubusercontent.com/josemtocco/m3u-fast-br/main/playlists/runtime-tv.m3u", "fast-br"),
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


def download_rs_municipalities():
    """Load all RS municipality names from the public IBGE API."""
    url = "https://servicodados.ibge.gov.br/api/v1/localidades/estados/RS/municipios"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Matrix-IPTV-RS/1.0"})
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        names = sorted({item.get("nome", "").strip() for item in payload if item.get("nome")}, key=len, reverse=True)
        print(f"IBGE: {len(names)} municípios do RS carregados")
        return names
    except Exception as exc:
        print(f"AVISO: consulta ao IBGE falhou: {exc}", file=sys.stderr)
        return []


def normalize_text(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def is_rs_regional(record, municipalities):
    name = channel_name(record["meta"])
    cid = channel_id(record["meta"])
    combined = f"{name} {cid}"
    normalized = normalize_text(combined)
    if RS_NAME.search(combined):
        return True
    if "tvglobosaopaulo" in normalize_text(cid) or "tv globo sao paulo" in normalized:
        return True
    markers = ("tv", "televisao", "canal", "camara", "radio", "prefeitura", "universitaria", "municipal", "jornal", "noticias")
    if not any(re.search(rf"\b{marker}\b", normalized) for marker in markers):
        return False
    for city in municipalities:
        city_norm = normalize_text(city)
        if city_norm and re.search(rf"\b{re.escape(city_norm)}\b", normalized):
            return True
    return False



def filter_verified_brazil_records(records):
    """Keep verified Brazilian streams; exclude non-24/7 and geo-blocked entries."""
    filtered = []
    for record in records:
        meta = record.get("meta", "")
        name = channel_name(meta)
        cid = channel_id(meta).casefold()
        if "not 24/7" in name.casefold() or "geo-blocked" in name.casefold():
            continue
        is_brazilian = cid.endswith(".br") or ".br@" in cid
        is_ge_fast = not cid and normalize_text(name).startswith("ge fast")
        if not (is_brazilian or is_ge_fast):
            continue
        if not record.get("url", "").startswith("https://"):
            continue
        record["mode"] = "all"
        filtered.append(record)
    return filtered


def download_pluto_tv():
    """Refresh Pluto BR streams from the maintained upstream feed and migrate to v2 stitcher URLs."""
    upstream = "https://raw.githubusercontent.com/BuddyChewChew/pluto/refs/heads/main/pluto_br.m3u"
    records = parse_m3u(download(upstream), "Pluto TV Brasil upstream")
    converted = []
    rejected = 0
    for record in records:
        parsed = urllib.parse.urlparse(record["url"])
        query = urllib.parse.parse_qs(parsed.query)
        token = (query.get("jwt") or [""])[0]
        channel_match = re.search(r"/channel/([^/]+)/master\.m3u8", parsed.path)
        if not token or not channel_match:
            rejected += 1
            continue
        try:
            payload = token.split(".")[1]
            payload += "=" * (-len(payload) % 4)
            claims = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
            if str(claims.get("country") or "").upper() != "BR":
                rejected += 1
                continue
            if int(claims.get("exp", 0)) <= int(time.time()) + 1800:
                rejected += 1
                continue
        except Exception:
            rejected += 1
            continue
        channel_id = channel_match.group(1)
        stream_query = urllib.parse.urlencode({
            "includeExtendedEvents": "true",
            "masterJWTPassthrough": "true",
            "jwt": token,
        })
        record["url"] = (
            "https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv"
            f"/v2/stitch/hls/channel/{channel_id}/master.m3u8?{stream_query}"
        )
        record["source"] = "Pluto TV Brasil (JWT renovado)"
        record["mode"] = "all"
        converted.append(record)
    if not converted:
        raise ValueError(
            f"nenhum stream Pluto com token brasileiro válido e prazo suficiente "
            f"(descartados: {rejected})"
        )
    print(f"Pluto TV Brasil: {len(converted)} canais com JWT BR válido; {rejected} descartados")
    return converted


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

def categories(record):
    """Return every applicable Portuguese category for a channel."""
    mode = record.get("mode")
    if mode == "fast-br":
        return ["BR - FAST"]
    if mode in ("regional", "regional-filter", "regional-discovery"):
        return ["01 - RS - Regionais"]
    if mode == "radio-rs":
        return ["Rádios - RS"]
    if mode == "radio-br":
        return ["Rádios - BR"]
    meta = record["meta"]
    name = channel_name(meta).casefold()
    original = re.search(r'\bgroup-title="([^"]*)"', meta, re.I)
    raw = (original.group(1) if original else "").casefold()
    text = raw + " " + name
    if mode == "experimental" or "experimental" in raw:
        return ["Experimental"]
    rules = [
        ("Esportes", r"ge\s*fast|ge\s*tv|sport|esporte|futebol|football|soccer|nba|nfl|ufc|olimp|surfe|surf|combate"),
        ("Notícias", r"not[ií]cia|news|jornal|breaking|economia|business|finan|cnn|bbc|jp news|bloomberg"),
        ("Infantil", r"infantil|kids|crian|baby shark|nick jr|nickelodeon|bob esponja|dora a aventureira|morang"),
        ("Filmes", r"filme|movies|cinema|cine|adrenalina pura|paramount|lionsgate|movie"),
        ("Séries", r"s[eé]rie|series|drama|sitcom|investiga[cç][aã]o|crime|ncis|csi|macgyver|charmed"),
        ("Novelas", r"novela|novelas|novel|telenovela"),
        ("Documentários", r"document[aá]rio|documentary|natureza|nature|animal|hist[oó]ria|history|discovery|science|ci[eê]ncia"),
        ("Música", r"m[uú]sica|music|clipe|clips|mtv|vevo|show"),
        ("Comédia", r"com[eé]dia|comedy|humor|south park|mr\. bean"),
        ("Animações", r"anime|anima[cç][aã]o|animation|cartoon|desenho|beyblade|naruto|inuyasha|avatar|tartarugas ninja|death note"),
        ("Reality e variedades", r"reality|culin[aá]ria|masterchef|estilo de vida|lifestyle|viagem|travel|fashion"),
        ("Religiosos", r"relig|gospel|cat[oó]lic|evang[eé]lic|fé|faith"),
        ("Educação", r"educa[cç][aã]o|educational|universidade|universit[yá]rio"),
    ]
    labels = [label for label, pattern in rules if re.search(pattern, text, re.I)]
    if not labels:
        raw = re.sub(r"^(pluto|nexonic|nexus)\s*[-:]\s*", "", raw, flags=re.I).strip()
        aliases = {
            "tv brasileira": "Variedades", "brasil": "Variedades",
            "entretenimento": "Entretenimento", "entertainment": "Entretenimento",
            "variedades": "Variedades", "general": "Geral",
            "classic": "Clássicos", "classics": "Clássicos",
            "culture": "Cultura", "education": "Educação",
            "family": "Família", "legislative": "Legislativo",
            "outdoor": "Ao ar livre", "shop": "Compras",
            "undefined": "Sem categoria",
            "animation": "Animações", "kids": "Infantil", "children": "Infantil",
            "religion": "Religiosos", "news": "Notícias", "movies": "Filmes",
            "sports": "Esportes", "music": "Música", "documentary": "Documentários",
        }
        if raw.startswith("br -"):
            source_group = raw[len("br -"):].strip()
            labels = [aliases.get(source_group, source_group.title()) or "Variedades"]
        elif raw.startswith("brasil -"):
            source_group = raw[len("brasil -"):].strip()
            labels = [aliases.get(source_group, source_group.title()) or "Variedades"]
        elif raw:
            labels = [aliases.get(raw, raw[:1].upper() + raw[1:])]
        else:
            labels = ["Variedades"]
    return list(dict.fromkeys("BR - " + label for label in labels))


def category(record):
    """Backward-compatible primary category helper."""
    return categories(record)[0]


def merge_channel_streams(records):
    """Keep alternate URLs adjacent and duplicate channels across applicable categories."""
    families = {}
    for record in records:
        identity = key(record)
        if identity:
            families.setdefault(identity, []).append(record)

    entries = []
    for identity, family in families.items():
        is_radio = identity.startswith("radio:")
        primary = family[0]
        if is_radio:
            primary = next((r for r in family if r.get("mode") == "radio-rs"), family[0])
        else:
            primary = next((r for r in family if r.get("mode") in ("regional", "regional-filter", "regional-discovery")), family[0])

        name = channel_name(primary["meta"])
        normalized_id = normalize_text(channel_id(primary["meta"]))
        normalized_name = normalize_text(name)
        if normalized_id.startswith("tvers") or normalized_name.startswith("tve rs"):
            name = "TVE RS (afiliada da TV Brasil)"
            groups = ["01 - RS - Regionais"]
        elif "tvglobosaopaulo" in normalized_id or "tv globo sao paulo" in normalized_name:
            name = "Globo Nacional (TV Globo São Paulo)"
            groups = ["01 - RS - Regionais"]
        elif normalized_id.startswith("redeglobo") or "rede globo" in normalized_name:
            name = "Globo (sinal RBS TV)"
            groups = ["01 - RS - Regionais"]
        else:
            groups = categories(primary)

        seen = set()
        unique_streams = []
        for record in family:
            url = record["url"].strip()
            if url and url.casefold() not in seen:
                seen.add(url.casefold())
                unique_streams.append(record)
        for group in groups:
            canonical_meta = set_group(set_name(primary["meta"], name), group)
            order = (0 if group.startswith(("RS -", "01 - RS -")) else
                     1 if group.startswith("BR -") else
                     2 if group == "Experimental" else
                     3 if group == "Rádios - RS" else
                     4 if group == "Rádios - BR" else 5)
            for record in unique_streams:
                entries.append({
                    "sort": (order, group.casefold(), name.casefold()),
                    "meta": canonical_meta,
                    "directives": record.get("directives", []),
                    "url": record["url"].strip(),
                })
    entries.sort(key=lambda item: item["sort"])
    return entries


def main():
    collected = []
    nexus_primary = []
    errors = []
    successful_sources = 0
    rs_municipalities = download_rs_municipalities()
    for label, url, mode in SOURCES:
        try:
            records = parse_m3u(download(url), label)
            if mode == "verified-br":
                records = filter_verified_brazil_records(records)
            if mode == "fast-br":
                excluded = ("c4 en alerta", "milenio television", "runtime espanol", "canal 6 cdmx")
                records = [r for r in records if
                    not any(term in normalize_text(channel_name(r["meta"])) for term in excluded)
                    and "tinyurl.com/" not in r["url"].casefold()
                    and r["url"].startswith("https://")]
            if mode in ("regional-filter", "regional-discovery"):
                records = [r for r in records if is_rs_regional(r, rs_municipalities)]
                for record in records:
                    record["mode"] = "regional"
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

    # Refresh Pluto session tokens instead of importing expired static JWT URLs.
    try:
        pluto_records = download_pluto_tv()
        collected.extend(pluto_records)
        successful_sources += 1
    except Exception as exc:
        errors.append(f"Pluto TV API: {exc}")
        print(f"AVISO: Pluto TV API indisponível nesta execução: {exc}", file=sys.stderr)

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
            backups = [r for r in alternatives if key(r) in allowed and "tv_morena_dorados" not in r["url"].casefold()]
            collected.extend(backups)
            print(f"Nexus Backup: {len(backups)} fluxos candidatos")
        except Exception as exc:
            errors.append(f"Nexus Backup: {exc}")
            print(f"AVISO: falha ao obter backups Nexus: {exc}", file=sys.stderr)

    # Emit each channel's streams together, sharing the same tvg-id and group-title.
    entries = merge_channel_streams(collected)
    entries = filter_working_entries(entries, report_path="reports/stream-check-latest.json")
    if len({entry["url"].casefold() for entry in entries}) < 10:
        raise SystemExit(
            f"Apenas {len(entries)} streams passaram na verificação HTTP; "
            "mantendo a playlist anterior por segurança."
        )
    output = [
        '#EXTM3U url-tvg="https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz,https://dearbulut.github.io/iptv/epg/br.xml.gz" x-tvg-url="https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz,https://dearbulut.github.io/iptv/epg/br.xml.gz"',
        "# Gerada automaticamente; streams alternativos ficam agrupados no mesmo canal.",
    ]
    kept = 0
    unique_urls = set()
    for entry in entries:
        if entry["url"].casefold() in unique_urls:
            continue
        unique_urls.add(entry["url"].casefold())
        output.append(entry["meta"])
        output.extend(entry["directives"])
        output.append(entry["url"])
        kept += 1

    if kept == 0:
        raise SystemExit("Nenhum canal foi obtido; mantendo a playlist anterior.")
    with open("playlist.m3u", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(output) + "\n")
    print(f"Playlist pronta: {kept} streams agrupados; {len(unique_urls)} URLs únicas.")
    if errors:
        print("Fontes com falha (verifique nos logs): " + " | ".join(errors))

if __name__ == "__main__":
    main()
