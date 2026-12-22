#!/usr/bin/env python3
"""Validate the generated M3U before it is published."""
import sys
from pathlib import Path
from urllib.parse import urlparse

def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "playlist.m3u")
    if not path.is_file():
        raise SystemExit(f"ERRO: arquivo não encontrado: {path}")
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if not lines or not lines[0].startswith("#EXTM3U"):
        raise SystemExit("ERRO: cabeçalho #EXTM3U ausente.")
    pending = False
    urls = []
    for number, line in enumerate(lines[1:], start=2):
        if line.startswith("#EXTINF"):
            if pending:
                raise SystemExit(f"ERRO: entrada sem URL antes da linha {number}.")
            pending = True
        elif pending and not line.startswith("#"):
            parsed = urlparse(line)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise SystemExit(f"ERRO: URL inválida na linha {number}.")
            urls.append(line.casefold())
            pending = False
    if pending:
        raise SystemExit("ERRO: última entrada não possui URL.")
    if len(urls) < 10:
        raise SystemExit(f"ERRO: somente {len(urls)} canais; mínimo de segurança: 10.")
    if len(urls) != len(set(urls)):
        raise SystemExit("ERRO: há URLs duplicadas na playlist.")
    print(f"Validação aprovada: {len(urls)} entradas, URLs válidas e sem duplicatas.")

if __name__ == "__main__":
    main()
