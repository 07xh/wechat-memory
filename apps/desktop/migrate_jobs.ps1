[CmdletBinding(SupportsShouldProcess)]
param()
# Migrate only existing jobs for this Windows user. Preserve triggers and settings.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'WeChatMemory'
$config = Join-Path $HOME 'wechat-memory-local.json'
$user = [Security.Principal.WindowsIdentity]::GetCurrent()
$dispatcher = Join-Path $root 'dispatch.py'
$version = @(Get-Content (Join-Path $root 'current.json') -Raw | ConvertFrom-Json)[0]
if ($version -notmatch '^[a-f0-9]{64}$') { throw 'Invalid installed version' }
$payload = Join-Path $root "versions\$version\payload"
foreach ($file in @($dispatcher, $config, "$config.cloud.json", (Join-Path $payload 'cloud_poll.py'), (Join-Path $HOME '.wechat-memory\keys\device-token.dpapi'))) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}
$sync = Get-ScheduledTask -TaskPath '\' -TaskName ('WechatMemory-ReadOnlyAudit-' + $user.User.Value)
$poll = Get-ScheduledTask -TaskPath '\' -TaskName 'WeChatMemory-CloudReadOnly'
foreach ($task in @($sync,$poll)) {
    if ($task.Principal.UserId -notin @($user.Name,$user.User.Value,$env:USERNAME) -or
        $task.Actions.Count -ne 1 -or (Split-Path $task.Actions[0].Execute -Leaf) -ne 'pythonw.exe') {
        throw 'Unexpected task owner or action'
    }
}
if (!$sync.Actions[0].Arguments.Contains($config)) { throw 'Unexpected sync configuration' }
if (!$PSCmdlet.ShouldProcess($root,'Use installed release for existing sync and cloud jobs')) { return }
$marker = Join-Path $root 'managed-cloud'
$already = Test-Path -LiteralPath $marker
$restart = $poll.State -eq 'Running'
if ($sync.State -eq 'Running') { throw 'Wait for this sync to finish' }
function Set-MemoryJob($job, $mode) {
    $arguments = '-I -X utf8 "' + $dispatcher + '" ' + $mode + ' "' + $config + '"'
    $action = New-ScheduledTaskAction -Execute $job.Actions[0].Execute -Argument $arguments -WorkingDirectory $root
    Set-ScheduledTask -TaskName $job.TaskName -TaskPath $job.TaskPath -Action $action | Out-Null
}
try {
    if ($restart) { Stop-ScheduledTask -InputObject $poll }
    if (!$already) { New-Item -ItemType File -Path $marker | Out-Null }
    Set-MemoryJob $sync 'sync'
    Set-MemoryJob $poll 'poll'
} catch {
    if (!$already -and (Test-Path -LiteralPath $marker)) { Remove-Item -LiteralPath $marker }
    foreach ($job in @($sync,$poll)) {
        Set-ScheduledTask -TaskName $job.TaskName -TaskPath $job.TaskPath -Action $job.Actions | Out-Null
    }
    throw
} finally {
    if ($restart) { Start-ScheduledTask -TaskName $poll.TaskName }
}
