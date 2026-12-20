[CmdletBinding(SupportsShouldProcess)]
param(
    [ValidateSet('Plan','Install','Status','Remove','Dashboard')][string]$Action = 'Plan',
    [string]$Config = (Join-Path $HOME 'wechat-memory-local.json')
)
$ErrorActionPreference = 'Stop'
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent()
$name = 'WechatMemory-ReadOnlyAudit-' + $user.User.Value
if ($Action -eq 'Remove') {
    if ($PSCmdlet.ShouldProcess($name,'Remove read-only audit')) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
    }
    return
}
$exe = (Get-Command python.exe -CommandType Application | Select-Object -First 1).Source
$scriptPath = Join-Path $PSScriptRoot 'scheduled.py'
$path = (Resolve-Path -LiteralPath $Config).ProviderPath
if ($Action -eq "Dashboard") {
    & $exe -X utf8 $scriptPath $path --dashboard
    if ($LASTEXITCODE -eq 0) { Invoke-Item -LiteralPath ($path + ".audit.html") }
    return
}
if ($Action -eq 'Status') {
    & $exe -X utf8 $scriptPath $path --status
    exit $LASTEXITCODE
}
$exe = Join-Path (Split-Path $exe) 'pythonw.exe'
if (!(Test-Path -LiteralPath $exe)) { throw 'pythonw.exe required for silent scheduling' }
$scriptPath = Join-Path $PSScriptRoot 'background.py'
$arguments = '-X utf8 "' + $scriptPath + '" "' + $path + '"'
$work = $PSScriptRoot
$root = Join-Path $env:LOCALAPPDATA 'WeChatMemory'
$dispatch = Join-Path $root 'dispatch.py'
if ((Test-Path -LiteralPath $dispatch) -and $PSScriptRoot.StartsWith("$root\versions\", [StringComparison]::OrdinalIgnoreCase)) {
    $arguments = '-I -X utf8 "' + $dispatch + '" sync "' + $path + '"'
    $work = $root
}
if ($Action -eq 'Plan') {
    [pscustomobject]@{Task=$name; Program=$exe; Arguments=$arguments; IntervalMinutes=15}
    return
}
if ($PSCmdlet.ShouldProcess($name,'Install read-only audit for current user')) {
    $daily = New-ScheduledTaskTrigger -Daily -At '00:00'
    $daily.Repetition = (New-ScheduledTaskTrigger -Once -At '00:00' -RepetitionInterval (New-TimeSpan -Minutes 15) -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
    $login = New-ScheduledTaskTrigger -AtLogOn -User $user.Name
    $login.Delay = 'PT45S'
    $job = New-ScheduledTaskAction -Execute $exe -Argument $arguments -WorkingDirectory $work
    $options = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 14) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 2)
    $principal = New-ScheduledTaskPrincipal -UserId $user.Name -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $name -Action $job -Trigger @($daily,$login) -Settings $options -Principal $principal -Force
}
