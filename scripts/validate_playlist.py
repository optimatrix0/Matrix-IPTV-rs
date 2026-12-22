#!/usr/bin/env python3
"""Strictly validate the generated M3U before publication."""
import re
import sys
from pathlib import Path
from urllib.parse import urlparse


def validate(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"arquivo não encontrado: {path}")

    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    if not lines or not lines[0].startswith("#EXTM3U"):
        raise ValueError("cabeçalho #EXTM3U ausente")

    pending = None
    urls = {}
    count = 0
    radio_count = 0

    for number, line in enumerate(lines[1:], start=2):
        if line.startswith("#EXTINF"):
            if pending is not None:
                raise ValueError(f"entrada sem URL antes da linha {number}")
            if "," not in line:
                raise ValueError(f"#EXTINF sem nome na linha {number}")
            group = re.search(r'\bgroup-title="([^"]+)"', line, re.I)
            if not group:
                raise ValueError(f"entrada sem group-title na linha {number}")
            channel_id = re.search(r'\btvg-id="([^"]*)"', line, re.I)
            is_radio_browser = bool(
                channel_id and channel_id.group(1).casefold().startswith("radio-browser-")
            )
            is_radio_group = group.group(1).casefold().startswith("rádios -")
            if is_radio_browser and not is_radio_group:
                raise ValueError(f"rádio do Radio Browser fora da categoria de rádios na linha {number}")
            name = line.split(",", 1)[1].strip()
            identity = (channel_id.group(1).casefold() if channel_id and channel_id.group(1) else name.casefold())
            pending = {"line": number, "radio": is_radio_group, "identity": identity, "group": group.group(1)}
        elif line.startswith("#"):
            # M3U directives such as #EXTVLCOPT are allowed between EXTINF and URL.
            continue
        elif pending is None:
            raise ValueError(f"URL ou texto sem #EXTINF associado na linha {number}")
        else:
            parsed = urlparse(line)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"URL inválida na linha {number}")
            normalized = line.casefold()
            current = pending["identity"]
            previous = urls.get(normalized)
            if previous:
                if previous["identity"] != current or previous["group"] == pending["group"]:
                    raise ValueError(f"URL duplicada indevidamente na linha {number}")
            else:
                urls[normalized] = {"identity": current, "group": pending["group"]}
            count += 1
            if pending["radio"]:
                radio_count += 1
            pending = None

    if pending is not None:
        raise ValueError("última entrada não possui URL")
    if count < 10:
        raise ValueError(f"somente {count} entradas; mínimo de segurança: 10")

    return count, radio_count


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "playlist.m3u"
    try:
        count, radio_count = validate(path)
    except ValueError as exc:
        raise SystemExit(f"ERRO: {exc}")
    print(
        f"Validação aprovada: {count} entradas, {radio_count} rádios "
        "em categorias próprias, URLs válidas e sem duplicatas."
    )


if __name__ == "__main__":
    main()
