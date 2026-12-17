"""Step 2: download engine (terminal version)."""
import os
from pathlib import Path

import yt_dlp

def get_download_dir() -> Path:
    """Return the real Windows Downloads folder, even if moved to another drive."""
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        downloads_id = "{374DE290-123F-4565-9164-39C4925E467B}"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, downloads_id)
        return Path(os.path.expandvars(value))
    except (ImportError, OSError):
        return Path.home() / "Downloads"


DOWNLOAD_DIR = get_download_dir()


def run_ytdlp(url: str, options: dict, save: bool) -> dict:
    """Try without login first; use Firefox cookies only if YouTube asks."""
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            return ydl.extract_info(url, download=save)
    except yt_dlp.utils.DownloadError as error:
        if "not a bot" not in str(error):
            raise
        print("\nYouTube asked for sign-in. Retrying with Firefox cookies...")
        options = {**options, "cookiesfrombrowser": ("firefox",)}
        with yt_dlp.YoutubeDL(options) as ydl:
            return ydl.extract_info(url, download=save)


def get_info(url: str) -> dict:
    """Read video details without downloading."""
    return run_ytdlp(url, {"quiet": True, "noplaylist": True, "color": "no_color"}, save=False)


def get_qualities(info: dict) -> list[int]:
    """Return available video heights, highest first."""
    heights = {
        f["height"]
        for f in info.get("formats", [])
        if f.get("height") and f.get("vcodec") != "none"
    }
    return sorted(heights, reverse=True)


def get_playlist(url: str) -> dict:
    """List playlist videos quickly, without reading each one."""
    options = {"quiet": True, "extract_flat": "in_playlist", "color": "no_color"}
    return run_ytdlp(url, options, save=False)


def quality_label(info: dict, height: int) -> str:
    """Name a quality by the shorter side, so a vertical 1080x1920 video shows 1080p."""
    widths = [f["width"] for f in info.get("formats", [])
              if f.get("height") == height and f.get("width")]
    return f"{min(height, max(widths)) if widths else height}p"


def quality_size(info: dict, height: int) -> str:
    """Estimated size: video + audio for a height, or MP3 size when height is -1."""
    seconds = info.get("duration") or 0

    def size(f):
        return (f.get("filesize") or f.get("filesize_approx")
                or (f.get("tbr") or 0) * 125 * seconds)

    def pick(items, codec):
        preferred = [f for f in items if str(f.get(codec[0])).startswith(codec[1])]
        return max((size(f) for f in preferred or items), default=0)

    formats = info.get("formats", [])
    if height == -1:
        total = 192 * 125 * seconds
    else:
        videos = [f for f in formats
                  if f.get("height") == height and f.get("vcodec") != "none"]
        total = pick(videos, ("vcodec", "avc"))
        if total and all(f.get("acodec") == "none" for f in videos):
            audio = [f for f in formats
                     if f.get("vcodec") == "none" and f.get("acodec") != "none"]
            total += pick(audio, ("acodec", "mp4a"))
    return f"  (~{total / 1_048_576:.1f} MB)" if total else "  (size unknown)"


def download(url: str, height: int | None = None, audio_only: bool = False,
             folder: Path | None = None, hook=None, tag: str = "",
             limit: int | None = None) -> None:
    options = {
        "outtmpl": str((folder or DOWNLOAD_DIR) / f"%(title).150B [%(id)s]{tag}.%(ext)s"),
        "noplaylist": True,
        "color": "no_color",
        "progress_hooks": [hook] if hook else [],
        "ratelimit": limit,
        # several pieces at once; only one when a speed limit is set
        "concurrent_fragment_downloads": 1 if limit else 8,
    }

    if audio_only:
        options["format"] = "ba/b"
        options["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
        ]
    else:
        limit = f"[height<={height}]" if height else ""
        options["format"] = f"bv*{limit}+ba/b{limit}"
        # Prefer H.264 + AAC so the file plays in most players
        options["format_sort"] = ["res", "vcodec:h264", "acodec:aac"]
        options["merge_output_format"] = "mp4"

    run_ytdlp(url, options, save=True)


def main() -> None:
    url = input("Paste video link: ").strip()

    try:
        info = get_info(url)
        qualities = get_qualities(info)

        print(f"\nTitle: {info.get('title')}")
        print(f"Save folder: {DOWNLOAD_DIR}\n")
        print("0. Audio only (MP3)")
        if not qualities:
            print("1. Best available")
        for number, height in enumerate(qualities, start=1):
            print(f"{number}. {height}p")

        choice = int(input("\nChoose a number: "))

        if choice == 0:
            download(url, audio_only=True)
        elif not qualities and choice == 1:
            download(url)
        elif 1 <= choice <= len(qualities):
            download(url, height=qualities[choice - 1])
        else:
            print("Invalid choice.")
            return

        print(f"\nDone! Saved to: {DOWNLOAD_DIR}")

    except ValueError:
        print("Please type a number.")
    except yt_dlp.utils.DownloadError as error:
        print(f"\nDownload failed: {error}")


if __name__ == "__main__":
    main()