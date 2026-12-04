$ErrorActionPreference = 'Stop'

$designRoot = $PSScriptRoot
$exportDir = Join-Path $designRoot 'exports'
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$profile = Join-Path $designRoot '.tmp-render-profile'
$html = (Resolve-Path (Join-Path $designRoot 'index.html')).Path
$fileUrl = [System.Uri]::new($html).AbsoluteUri

if (-not (Test-Path -LiteralPath $chrome)) {
  throw "Chrome was not found at $chrome"
}

New-Item -ItemType Directory -Force -Path $exportDir | Out-Null
$screens = @(
  @{ Id = 'controller'; File = '01-controller.png' },
  @{ Id = 'quick-menu'; File = '02-quick-menu.png' },
  @{ Id = 'settings'; File = '03-settings.png' },
  @{ Id = 'library'; File = '04-library.png' },
  @{ Id = 'animation'; File = '05-animation-editor.png' },
  @{ Id = 'behavior'; File = '06-behavior-editor.png' }
)

foreach ($screen in $screens) {
  $destination = Join-Path $exportDir $screen.File
  $url = "$fileUrl`?screen=$($screen.Id)&export=1"
  $arguments = @(
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--disable-extensions', '--hide-scrollbars', '--force-device-scale-factor=1',
    '--window-size=1600,1120', '--virtual-time-budget=1200',
    '--run-all-compositor-stages-before-draw', "--user-data-dir=$profile",
    "--screenshot=$destination", $url
  )
  & $chrome @arguments 2>$null | Out-Null
  if (-not (Test-Path -LiteralPath $destination)) {
    throw "Screenshot generation failed for $($screen.Id)"
  }
  $image = Get-Item -LiteralPath $destination
  Write-Output "$($screen.Id): $($image.Length) bytes"
}

Write-Output "Exports: $exportDir"
