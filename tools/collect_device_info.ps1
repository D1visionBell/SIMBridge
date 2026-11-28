$ErrorActionPreference = 'Stop'

function Invoke-AdbGetProp {
    param([string]$Serial, [string]$Property)
    $value = & adb -s $Serial shell getprop $Property 2>$null
    if ($LASTEXITCODE -ne 0) { return '<unavailable>' }
    return (($value | Out-String).Trim())
}

if (-not (Get-Command adb -ErrorAction SilentlyContinue)) {
    throw 'ADB پیدا نشد. Android SDK Platform-Tools را نصب و مسیر adb را به PATH اضافه کنید.'
}

$devices = @(& adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "`tdevice$" } | ForEach-Object { ($_ -split '\s+')[0] })
if ($devices.Count -eq 0) {
    throw 'هیچ گوشی مجاز و متصل از طریق ADB پیدا نشد. USB debugging را فعال و پیام RSA را روی گوشی تأیید کنید.'
}

if ($devices.Count -eq 1) {
    $serial = $devices[0]
} else {
    Write-Host 'دستگاه‌های متصل:'
    for ($i = 0; $i -lt $devices.Count; $i++) { Write-Host "[$i] $($devices[$i])" }
    $choice = Read-Host 'شماره دستگاه موردنظر'
    if ($choice -notmatch '^\d+$' -or [int]$choice -ge $devices.Count) { throw 'انتخاب نامعتبر است.' }
    $serial = $devices[[int]$choice]
}

$fields = [ordered]@{
    'ADB Serial' = $serial
    'ro.product.model' = (Invoke-AdbGetProp $serial 'ro.product.model')
    'ro.product.device' = (Invoke-AdbGetProp $serial 'ro.product.device')
    'ro.build.version.release' = (Invoke-AdbGetProp $serial 'ro.build.version.release')
    'ro.build.version.sdk' = (Invoke-AdbGetProp $serial 'ro.build.version.sdk')
    'ro.build.display.id' = (Invoke-AdbGetProp $serial 'ro.build.display.id')
    'ro.build.version.security_patch' = (Invoke-AdbGetProp $serial 'ro.build.version.security_patch')
    'ro.boot.sales_code' = (Invoke-AdbGetProp $serial 'ro.boot.sales_code')
    'ro.csc.sales_code' = (Invoke-AdbGetProp $serial 'ro.csc.sales_code')
    'persist.radio.multisim.config' = (Invoke-AdbGetProp $serial 'persist.radio.multisim.config')
    'gsm.sim.state' = (Invoke-AdbGetProp $serial 'gsm.sim.state')
    'gsm.sim.operator.alpha' = (Invoke-AdbGetProp $serial 'gsm.sim.operator.alpha')
}

$reportDir = Join-Path $PSScriptRoot '..\device-reports'
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outFile = Join-Path $reportDir "SIMBridge-device-$stamp.txt"

@(
    'SIMBridge - Device Diagnostics (no SMS, contacts, phone numbers, IMEI or ICCID are queried)'
    "Collected: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')"
    ''
    ($fields.GetEnumerator() | ForEach-Object { '{0}: {1}' -f $_.Key, $_.Value })
    ''
    'SIM slot state (Android telephony properties):'
    (Invoke-AdbGetProp $serial 'gsm.sim.state.1')
    (Invoke-AdbGetProp $serial 'gsm.sim.state.2')
    ''
    'Network interfaces (IP addresses only):'
    ((& adb -s $serial shell ip -4 addr show 2>$null | Out-String).Trim())
) | Set-Content -Path $outFile -Encoding utf8

Write-Host "گزارش ذخیره شد: $outFile" -ForegroundColor Green
Write-Host 'این گزارش شامل متن پیامک‌ها، مخاطبان، شماره تلفن، IMEI یا ICCID نیست.'
