param([Parameter(Mandatory=$true)][string]$Workdir)
$ErrorActionPreference = 'Stop'
try {
    $folder = (Resolve-Path -LiteralPath $Workdir).Path
    $target = Get-Content -LiteralPath (Join-Path $folder 'target.json') -Raw | ConvertFrom-Json
    $receipt = Get-Content -LiteralPath (Join-Path $folder 'image-receipt.json') -Raw | ConvertFrom-Json
    if (Test-Path -LiteralPath (Join-Path $folder 'flash-receipt.json')) { throw 'A completed flash receipt already exists; refusing an automatic repeat.' }
    $disk = Get-Partition -DriveLetter E | Get-Disk
    if ($disk.Number -ne $target.Number -or $disk.UniqueId -ne $target.UniqueId -or $disk.Size -ne $target.Size -or $disk.IsBoot -or $disk.IsSystem -or $disk.BusType -ne 'USB') {
        throw 'The card identity or disk layout changed. Nothing will be written.'
    }
    $image = Join-Path $folder 'prepared.img'
    if ((Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash -ne $receipt.imageSha256) { throw 'Prepared image checksum differs.' }
    $imager = 'C:\Program Files (x86)\Raspberry Pi Imager\rpi-imager.exe'
    if (-not (Test-Path -LiteralPath $imager)) { throw 'Official Raspberry Pi Imager is unavailable.' }
    $device = '\\.\PhysicalDrive' + $disk.Number
    Write-Host ('Writing only verified removable disk {0}, {1} bytes, serial {2}.' -f $disk.Number,$disk.Size,$disk.SerialNumber)
    Write-Host 'The existing partitions on that card will be replaced. Read-back verification remains enabled.'
    # Installed Imager 1.7.3 supports the telemetry preference, but its CLI rejects
    # --disable-telemetry. Set the supported QSettings preference before invoking it.
    $settings = 'HKCU:\Software\Raspberry Pi\Imager'
    New-Item -Path $settings -Force | Out-Null
    New-ItemProperty -Path $settings -Name telemetry -PropertyType DWord -Value 0 -Force | Out-Null
    $process = Start-Process -FilePath $imager -ArgumentList @('--cli','--sha256',$receipt.imageSha256,('"'+$image+'"'),$device) -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $folder 'imager.stdout.log') -RedirectStandardError (Join-Path $folder 'imager.stderr.log')
    if ($process.ExitCode -ne 0) { throw ('Imager did not complete successfully; exit '+$process.ExitCode) }
    @{verified=$true;diskNumber=$disk.Number;serial=$disk.SerialNumber;imageSha256=$receipt.imageSha256;completedAt=[DateTimeOffset]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $folder 'flash-receipt.json') -Encoding UTF8
    Write-Host 'Card write and Imager read-back verification completed successfully.'
} catch {
    @{completed=$false;error=$_.Exception.Message} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Workdir 'flash-failure.json') -Encoding UTF8
    Write-Host $_.Exception.Message
}
Read-Host 'Press Enter to close this preparation window'
