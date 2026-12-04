$ErrorActionPreference = 'Stop'

$iconDirectory = Join-Path $PSScriptRoot 'assets\icons'
$destination = Join-Path $PSScriptRoot 'icons-inline.js'
$icons = Get-ChildItem -LiteralPath $iconDirectory -Filter '*.svg' | Sort-Object BaseName
$entries = foreach ($icon in $icons) {
  $svg = [System.IO.File]::ReadAllText($icon.FullName)
  $json = ConvertTo-Json -InputObject $svg -Compress
  "  `"$($icon.BaseName)`": $json"
}

$content = @(
  '/* Local inline Lucide SVG source; ISC license is included in LUCIDE_LICENSE. */'
  'window.DesktopPetIcons = {'
  ($entries -join ",`n")
  '};'
) -join "`n"

[System.IO.File]::WriteAllText($destination, $content, [System.Text.UTF8Encoding]::new($false))
Write-Output "Generated $destination from $($icons.Count) local SVG files."
