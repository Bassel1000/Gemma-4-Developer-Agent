$ErrorActionPreference = 'Continue'
$out = 'C:\Users\basse\AppData\Local\Temp\opencode\kaggle_run6'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$deadline = (Get-Date).AddHours(10)
$status = ''
while ((Get-Date) -lt $deadline) {
    $status = (kaggle kernels status basselashraf/gemma-4-developer-agent 2>&1 | Out-String).Trim()
    $status | Out-File -FilePath "$out\status.txt" -Encoding utf8
    if ($status -match 'COMPLETE|ERROR|CANCEL|FAIL') { break }
    Start-Sleep -Seconds 300
}
$status | Out-File -FilePath "$out\final_status.txt" -Encoding utf8
kaggle kernels logs basselashraf/gemma-4-developer-agent 2>&1 | Out-File -FilePath "$out\kernel.log" -Encoding utf8
kaggle kernels output basselashraf/gemma-4-developer-agent -p $out 2>&1 | Out-File -FilePath "$out\download.log" -Encoding utf8
Write-Output "DONE $status"
