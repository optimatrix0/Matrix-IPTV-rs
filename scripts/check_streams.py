#!/usr/bin/env python3
"""Check IPTV stream URLs before publishing the generated playlist."""
import concurrent.futures
import json
import os
import time
import urllib.error
import urllib.request

USER_AGENT = "Mozilla/5.0 (compatible; Matrix-IPTV-RS/1.0; stream-health-check)"
TIMEOUT_SECONDS = 12
MAX_ATTEMPTS = 2
MAX_WORKERS = 20


def check_url(url, timeout=TIMEOUT_SECONDS, attempts=MAX_ATTEMPTS):
    """Return (healthy, status, detail), using GET so HEAD-rejecting hosts work."""
    last_detail = "falha desconhecida"
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Range": "bytes=0-1023",
                "Accept": "*/*",
                "Connection": "close",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.getcode()
                # Read only a small prefix; never download the full stream.
                response.read(1024)
                if status in (200, 206):
                    return True, status, "acessível"
                return False, status, f"HTTP {status}"
        except urllib.error.HTTPError as exc:
            status = exc.code
            try:
                exc.close()
            except Exception:
                pass
            if status in (408, 425, 429) or status >= 500:
                last_detail = f"HTTP {status}"
            else:
                return False, status, f"HTTP {status}"
        except Exception as exc:
            last_detail = f"{type(exc).__name__}: {exc}"
        if attempt < attempts:
            time.sleep(attempt)
    return False, None, last_detail


def filter_working_entries(entries, checker=check_url, max_workers=MAX_WORKERS, report_path=None):
    """Keep only entries whose unique stream URL responds with HTTP 200 or 206."""
    urls = list(dict.fromkeys(entry["url"].strip() for entry in entries if entry.get("url")))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(checker, url): url for url in urls}
        for future in concurrent.futures.as_completed(futures):
            url = futures[future]
            try:
                results[url] = future.result()
            except Exception as exc:
                results[url] = (False, None, f"{type(exc).__name__}: {exc}")

    kept = []
    removed = []
    for entry in entries:
        url = entry.get("url", "").strip()
        healthy, status, detail = results.get(url, (False, None, "URL vazia"))
        if healthy:
            kept.append(entry)
        else:
            removed.append((url, status, detail))

    healthy_count = sum(1 for result in results.values() if result[0])
    print(
        f"Verificação de streams: {len(urls)} URLs únicas; "
        f"{healthy_count} acessíveis; {len(removed)} entradas removidas."
    )
    for url, status, detail in removed:
        print(f"STREAM INDISPONÍVEL [{status or 'sem resposta'}] {url} — {detail}")
    if report_path:
        os.makedirs(os.path.dirname(report_path) or ".", exist_ok=True)
        payload = {
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "summary": {
                "unique_urls": len(urls),
                "accessible": healthy_count,
                "removed_entries": len(removed),
            },
            "results": [
                {
                    "url": url,
                    "ok": bool(result[0]),
                    "http_status": result[1],
                    "detail": result[2],
                }
                for url, result in sorted(results.items())
            ],
        }
        with open(report_path, "w", encoding="utf-8") as report:
            json.dump(payload, report, ensure_ascii=False, indent=2)
            report.write("\\n")
    return kept


def write_report(entries, path="reports/stream-check-latest.json"):
    """Optional helper for producing a machine-readable run report."""
    import os

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    payload = {
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "streams": [
            {"url": entry["url"], "name": entry.get("name", "")}
            for entry in entries
        ],
    }
    with open(path, "w", encoding="utf-8") as report:
        json.dump(payload, report, ensure_ascii=False, indent=2)
        report.write("\n")
