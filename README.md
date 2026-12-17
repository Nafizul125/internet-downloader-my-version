# Internet Downloader My Version

A desktop download manager for Windows, built with Python.

## Features
- Video and MP3 download with quality choice and estimated size
- Playlists, normal files (multi-connection) and public Facebook photos
- Pause, resume, cancel, queue, history, speed limit, scheduler
- Category folders, system tray, notifications, dark and light themes
- Browser extension for Chrome and Edge

## Install (no Python needed)
1. Download `MyDownloaderSetup.exe` from the **Releases** page.
2. Run it. If Windows warns about an unknown publisher, choose **More info > Run anyway**.
3. Extension: open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked**
   and select `%LOCALAPPDATA%\Programs\MyDownloader\extension`.

## Run from source
Needs Python 3.11+, FFmpeg and Deno.

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python app.py

Build the `.exe` with `.\build.ps1`, then compile `installer.iss` with Inno Setup.

## Notes
- DRM-protected content is not supported.
- Download only content you own or have permission to save.
- The installer bundles [FFmpeg](https://ffmpeg.org) (GPL build from
  [gyan.dev](https://www.gyan.dev/ffmpeg/builds/)) and [Deno](https://deno.com) (MIT).
