"""Multi-connection downloader for normal files (ZIP, PDF, EXE...)."""
import hashlib
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

CONNECTIONS = 8


def open_url(url, byte_range=None):
    headers = {"User-Agent": "Mozilla/5.0"}
    if byte_range:
        headers["Range"] = f"bytes={byte_range}"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20)


def probe(url):
    """Return file details, or None if the link is a web page or stream (yt-dlp handles those)."""
    try:
        with open_url(url, "0-0") as response:
            kind = response.headers.get_content_type()
            if kind == "text/html" or "mpegurl" in kind or "dash" in kind:
                return None
            name = response.headers.get_filename() or urllib.parse.unquote(
                urllib.parse.urlparse(response.url).path.rsplit("/", 1)[-1])
            ranged = response.status == 206
            total = (response.headers.get("Content-Range", "").rsplit("/", 1)[-1] if ranged
                     else response.headers.get("Content-Length", ""))
    except (OSError, ValueError):
        return None
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "download"
    return {"title": name, "size": int(total) if total.isdigit() else 0, "ranged": ranged}


def download(url, folder, hook, limit=None):
    info = probe(url)
    if not info:
        raise RuntimeError("Could not read this file link.")
    folder = Path(folder)
    total = info["size"]
    count = CONNECTIONS if info["ranged"] and total > 1_048_576 and not limit else 1
    key = hashlib.md5(url.encode()).hexdigest()[:8]
    parts = [folder / f"{info['title']}.{key}.part{i}" for i in range(count)]
    step = total // count
    stop, errors = threading.Event(), []
    received = [0] * count

    def fetch(i):
        try:
            start = i * step
            end = total - 1 if i == count - 1 else start + step - 1
            have = parts[i].stat().st_size if info["ranged"] and parts[i].exists() else 0
            received[i] = have
            if total and have >= end - start + 1:
                return
            byte_range = f"{start + have}-{end}" if info["ranged"] and total else None
            began, fresh = time.time(), 0
            with open_url(url, byte_range) as response, open(parts[i], "ab" if have else "wb") as out:
                if byte_range and response.status != 206:
                    raise RuntimeError("Server refused to resume.")
                while not stop.is_set():
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    received[i] += len(chunk)
                    fresh += len(chunk)
                    if limit:
                        time.sleep(max(0, fresh / limit - (time.time() - began)))
            if total and not stop.is_set() and received[i] < end - start + 1:
                raise RuntimeError("Connection lost. Press Resume.")
        except Exception as error:
            errors.append(error)
            stop.set()

    threads = [threading.Thread(target=fetch, args=(i,), daemon=True) for i in range(count)]
    for thread in threads:
        thread.start()
    last = None
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(0.5)
            done = sum(received)
            speed = (done - last) * 2 if last is not None else 0
            last = done
            for part in parts:  # lets the app remember part files for Cancel
                hook({"status": "downloading", "filename": str(part), "downloaded_bytes": done,
                      "total_bytes": total, "speed": speed})
    finally:
        stop.set()
        for thread in threads:
            thread.join()
    if errors:
        raise errors[0]

    target = folder / info["title"]
    number = 1
    while target.exists():
        target = folder / f"{Path(info['title']).stem} ({number}){Path(info['title']).suffix}"
        number += 1
    with open(target, "wb") as out:
        for part in parts:
            with open(part, "rb") as source:
                while chunk := source.read(1_048_576):
                    out.write(chunk)
    for part in parts:
        part.unlink()