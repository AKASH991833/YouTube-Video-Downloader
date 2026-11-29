# Create Setup.exe (Inno Setup), portable ZIP and SHA256SUMS.txt from dist\YouTube-Video-Downloader-Pro
param([string]$Version = "0.1.0")
$ErrorActionPreference = "Stop"
$Version = $Version -replace "^v",""
$app = "dist\YouTube-Video-Downloader-Pro"
if (-not (Test-Path "$app\YouTube-Video-Downloader-Pro.exe")) { throw "Run scripts\build.ps1 first" }
New-Item -ItemType Directory -Force -Path release | Out-Null
& iscc /DAppVersion=$Version installer\setup.iss
Move-Item -Force "installer\Output\YouTube-Video-Downloader-Pro-Setup.exe" "release\YouTube-Video-Downloader-Pro-Setup.exe"
$port = "dist\portable"
Remove-Item -Recurse -Force $port -ErrorAction SilentlyContinue
Copy-Item -Recurse $app $port
New-Item -ItemType File -Path "$port\portable.flag" | Out-Null
Compress-Archive -Path "$port\*" -DestinationPath "release\YouTube-Video-Downloader-Pro-Portable.zip" -Force
Push-Location release
Get-ChildItem *.exe, *.zip | ForEach-Object { "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name } | Set-Content SHA256SUMS.txt -Encoding ascii
Pop-Location
Get-Content release\SHA256SUMS.txt
