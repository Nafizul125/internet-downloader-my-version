[Setup]
AppName=Internet Downloader My Version
AppVersion=1.0
DefaultDirName={autopf}\MyDownloader
DefaultGroupName=My Downloader
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=MyDownloaderSetup
Compression=lzma2

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"

[Files]
Source: "dist\MyDownloader\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\My Downloader"; Filename: "{app}\MyDownloader.exe"
Name: "{autodesktop}\My Downloader"; Filename: "{app}\MyDownloader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MyDownloader.exe"; Description: "Open My Downloader"; Flags: nowait postinstall skipifsilent
