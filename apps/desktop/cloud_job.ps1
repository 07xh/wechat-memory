[CmdletBinding()]
param([ValidateSet('Install','Stop','Status')][string]$Action='Status',
      [string]$Pythonw)
$ErrorActionPreference='Stop'
$name='WeChatMemory-CloudReadOnly'
$root=Join-Path $env:LOCALAPPDATA 'WeChatMemory'
$config=Join-Path $HOME 'wechat-memory-local.json'
$dispatch=Join-Path $root 'dispatch.py'
$marker=Join-Path $root 'managed-cloud'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$old=Get-ScheduledTask -TaskPath '\' | Where-Object { $_.TaskName -eq $name }
if ($old) {
    if ($old.Principal.UserId -notin @($identity.Name,$identity.User.Value,$env:USERNAME) -or
        $old.Actions.Count -ne 1 -or (Split-Path $old.Actions[0].Execute -Leaf) -ne 'pythonw.exe') {
        throw 'Unexpected existing job owner or executable. No change made.'
    }
}
if ($Action -eq 'Status') {
    if (!$old) { Write-Output 'Not installed'; return }
    $old | Select-Object TaskName, State
    Get-ScheduledTaskInfo -InputObject $old | Select-Object LastRunTime, LastTaskResult, NextRunTime
    $path=Join-Path $root 'poll.json'
    if (Test-Path -LiteralPath $path) { Get-Content -LiteralPath $path -Raw }
    return
}
if ($Action -eq 'Stop') {
    if ($old) {
        Disable-ScheduledTask -InputObject $old | Out-Null
        Stop-ScheduledTask -InputObject $old
    }
    return
}
foreach ($file in @($dispatch,$Pythonw,$config,"$config.cloud.json",(Join-Path $HOME '.wechat-memory\keys\device-token.dpapi'))) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}
$login=New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$login.Delay='PT15S'
$retry=New-ScheduledTaskTrigger -Daily -At '00:00'
$retry.Repetition=(New-ScheduledTaskTrigger -Once -At '00:00' -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)
$principal=New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
$job=New-ScheduledTaskAction -Execute $Pythonw -WorkingDirectory $root -Argument ('-I -X utf8 "' + $dispatch + '" poll "' + $config + '"')
$existing=Test-Path -LiteralPath $marker
$wasRunning=$old -and $old.State -eq 'Running'
if ($old) { $xml=Export-ScheduledTask -TaskPath '\' -TaskName $name }
$registered=$false
try {
    if ($wasRunning) { Stop-ScheduledTask -InputObject $old }
    Register-ScheduledTask -TaskPath '\' -TaskName $name -Action $job -Trigger @($login,$retry) -Principal $principal -Settings $settings -Force | Out-Null
    $registered=$true
    if (!$existing) { New-Item -Path $marker -ItemType File | Out-Null }
    $started=[DateTime]::UtcNow
    Start-ScheduledTask -TaskPath '\' -TaskName $name
    Start-Sleep -Seconds 3
    if ((Get-ScheduledTask -TaskPath '\' -TaskName $name).State -ne 'Running') { throw 'Background dispatcher failed to start' }
    $health=Join-Path $root 'poll.json'
    for ($i=0; $i -lt 15; $i++) {
        $entry=Get-Item -LiteralPath $health -ErrorAction SilentlyContinue
        if ($entry -and $entry.LastWriteTimeUtc -ge $started) {
            $result=Get-Content -LiteralPath $health -Raw | ConvertFrom-Json
            Write-Output ("Independent poller: " + $result.status)
            return
        }
        Start-Sleep -Seconds 1
    }
    Write-Warning 'Task registered but no new heartbeat yet. Check Background-Status.cmd.'
} catch {
    if ($registered) {
        Stop-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
        if (!$existing) { Remove-Item -LiteralPath $marker -ErrorAction SilentlyContinue }
        if ($old) { Register-ScheduledTask -TaskPath '\' -TaskName $name -Xml $xml -Force | Out-Null }
        else { Unregister-ScheduledTask -TaskPath '\' -TaskName $name -Confirm:$false }
    }
    if ($wasRunning) { Start-ScheduledTask -TaskPath '\' -TaskName $name }
    throw
}
