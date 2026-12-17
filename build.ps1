# Builds dist\MyDownloader\MyDownloader.exe
$ErrorActionPreference = "Stop"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name MyDownloader `
    --collect-all yt_dlp_ejs --collect-submodules gallery_dl app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$bin = "dist\MyDownloader\bin"
New-Item -ItemType Directory -Force $bin | Out-Null
foreach ($tool in "ffmpeg", "ffprobe", "deno") {
    Copy-Item (Get-Command "$tool.exe").Source "$bin\$tool.exe"
}
Copy-Item extension "dist\MyDownloader\extension" -Recurse -Force
Write-Host "Done: dist\MyDownloader\MyDownloader.exe"