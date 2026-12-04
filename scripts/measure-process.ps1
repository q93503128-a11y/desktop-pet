param(
    [Parameter(Mandatory = $true)][int]$ProcessId,
    [int]$Seconds = 30,
    [string]$OutFile
)
$ErrorActionPreference = "Stop"
$samples = [System.Collections.Generic.List[object]]::new()
$logicalProcessors = [Environment]::ProcessorCount
$start = [DateTime]::UtcNow
for ($i = 0; $i -le $Seconds; $i++) {
    $process = [System.Diagnostics.Process]::GetProcessById($ProcessId)
    $process.Refresh()
    $now = [DateTime]::UtcNow
    $samples.Add([pscustomobject]@{
        Utc = $now.ToString("o")
        CpuSeconds = $process.TotalProcessorTime.TotalSeconds
        WorkingSetMiB = [math]::Round($process.WorkingSet64 / 1MB, 2)
        PrivateMiB = [math]::Round($process.PrivateMemorySize64 / 1MB, 2)
    })
    if ($i -lt $Seconds) { Start-Sleep -Seconds 1 }
}
$elapsed = ([DateTime]::UtcNow - $start).TotalSeconds
$cpuDelta = [math]::Max(0, $samples[$samples.Count - 1].CpuSeconds - $samples[0].CpuSeconds)
$report = [pscustomobject]@{
    ProcessId = $ProcessId
    DurationSeconds = [math]::Round($elapsed, 2)
    LogicalProcessors = $logicalProcessors
    CpuCoreEquivalentPercent = [math]::Round(($cpuDelta / $elapsed) * 100, 2)
    CpuMachinePercent = [math]::Round(($cpuDelta / $elapsed / $logicalProcessors) * 100, 3)
    WorkingSetMiB = [pscustomobject]@{
        Min = ($samples | Measure-Object WorkingSetMiB -Minimum).Minimum
        Average = [math]::Round(($samples | Measure-Object WorkingSetMiB -Average).Average, 2)
        Max = ($samples | Measure-Object WorkingSetMiB -Maximum).Maximum
    }
    PrivateBytesMiB = [pscustomobject]@{
        Min = ($samples | Measure-Object PrivateMiB -Minimum).Minimum
        Average = [math]::Round(($samples | Measure-Object PrivateMiB -Average).Average, 2)
        Max = ($samples | Measure-Object PrivateMiB -Maximum).Maximum
    }
}
$json = $report | ConvertTo-Json -Depth 5
if ($OutFile) {
    $resolvedOut = [System.IO.Path]::GetFullPath($OutFile)
    $resolvedRoot = [System.IO.Path]::GetFullPath((Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) ".."))
    if (-not $resolvedOut.StartsWith($resolvedRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Output must stay within the project folder."
    }
    $json | Set-Content -LiteralPath $resolvedOut -Encoding UTF8
}
$json
