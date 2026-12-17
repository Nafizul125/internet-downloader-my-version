"""Download pictures from Facebook / Instagram posts."""
import html
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

# Optional login file exported from your browser. Keep it private.
COOKIES_FILE = Path.home() / ".idm_my_version" / "cookies.txt"


def run_gallery_dl(url, folder, hook):
    tool = ["--gallery-dl"] if getattr(sys, "frozen", False) else ["-m", "gallery_dl"]
    command = [sys.executable, *tool, "-D", str(folder)]
    if COOKIES_FILE.exists():
        command += ["--cookies", str(COOKIES_FILE)]
    process = subprocess.Popen(command + [url], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    saved, error = 0, "No pictures found."
    try:
        for line in process.stdout:
            if "[error]" in line or "[warning]" in line:
                error = line.strip()
            else:
                saved += 1
            hook({"status": "downloading"})  # lets Pause / Cancel stop it
        process.wait()
    finally:
        if process.poll() is None:
            process.kill()
    return "" if process.returncode == 0 and saved else error


def fetch(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "text/html,image/*", "Sec-Fetch-Mode": "navigate"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def download_preview_photo(url, folder, hook):
    """Public Facebook photo: save the preview image named in the page."""
    page = fetch(url).decode("utf-8", errors="replace")
    match = re.search(r'<meta property="og:image" content="([^"]+)"', page)
    if not match:
        return False
    hook({"status": "downloading"})
    photo_id = re.search(r"fbid=(\d+)", url)
    name = f"facebook_{photo_id.group(1) if photo_id else abs(hash(url))}.jpg"
    (Path(folder) / name).write_bytes(fetch(html.unescape(match.group(1))))
    return True


def download(url, folder, hook):
    error = run_gallery_dl(url, folder, hook)
    if not error:
        return
    if "facebook.com" in url:
        try:
            if download_preview_photo(url, folder, hook):
                return
        except OSError:
            pass
    if "401" in error or "login" in error.lower():
        error = f"This post needs login. Put cookies.txt here: {COOKIES_FILE}"
    raise RuntimeError(error)