<#
.SYNOPSIS
    Kitap Takip için Windows Görev Zamanlayıcı (Task Scheduler) görevi kurar veya kaldırır.
.EXAMPLE
    .\setup_schedule.ps1                 # Varsayılan: Her Pazar 11:00
    .\setup_schedule.ps1 -Frequency Daily -Time "10:00"
    .\setup_schedule.ps1 -Remove
#>
param(
    [ValidateSet("Daily", "Weekly")]
    [string]$Frequency = "Weekly",
    [string]$Time = "11:00",
    [string]$DayOfWeek = "Sunday",
    [switch]$Remove
)

$TaskName = "LibrettoOtomatikGuncelleme"
$ProjectDir = $PSScriptRoot
$PythonExe = Join-Path $ProjectDir ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = Join-Path $ProjectDir ".venv\Scripts\python.exe"
}
$ScriptPath = Join-Path $ProjectDir "check_updates.py"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Zamanlanmış görev kaldırıldı: $TaskName"
    exit 0
}

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory $ProjectDir
if ($Frequency -eq "Daily") {
    $Trigger = New-ScheduledTaskTrigger -Daily -At $Time
} else {
    $Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $DayOfWeek -At $Time
}
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Kitap dizilerinde yeni çıkan kitapları kontrol eder ve Excel listelerini günceller." -Force | Out-Null
Write-Host "Otomatik kontrol görevi kuruldu: $TaskName ($Frequency, $Time)"
