$ErrorActionPreference = 'Stop'
$target = $env:WWM_TARGET
$stage = $env:WWM_STAGE
$backup = "$target.$([Guid]::NewGuid().ToString('N')).bak"
$replaced = $false
try {
    if ((Get-FileHash -LiteralPath $stage -Algorithm SHA256).Hash -ne $env:WWM_HASH) { throw 'Downloaded file failed verification.' }
        $deadline = [DateTime]::UtcNow.AddSeconds(45)
        do {
            try {
                [IO.File]::Replace($stage, $target, $backup)
                $replaced = $true
            } catch [IO.IOException] {
                if ([DateTime]::UtcNow -ge $deadline) { throw }
                Start-Sleep -Milliseconds 250
            }
        } until ($replaced)
    $lock = [IO.File]::Open($target, 'Open', 'Read', 'Read')
    try {
        if ((Get-FileHash -InputStream $lock -Algorithm SHA256).Hash -ne $env:WWM_HASH) { throw 'Installed file failed verification.' }
        Start-Process -FilePath $target -WorkingDirectory ([IO.Path]::GetDirectoryName($target))
    } finally { $lock.Dispose() }
    $replaced = $false
    [IO.File]::Delete($backup)
} catch {
    $message = $_.Exception.Message
    if ($replaced -and [IO.File]::Exists($backup)) {
        try { [IO.File]::Replace($backup, $target, $stage) } catch { $message += " Backup: $backup" }
    }
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show($message, 'WWM update failed')
} finally {
    [IO.File]::Delete($stage)
}
