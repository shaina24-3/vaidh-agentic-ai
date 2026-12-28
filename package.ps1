# Builds VAIDH_submission.zip from an allow-list, then reopens the ZIP and checks what is really inside.
# Never included: the two restricted answer files, secrets, environments, caches, local databases, personal notes.
$ErrorActionPreference = 'Stop'; $r = $PSScriptRoot; $out = "$r\VAIDH_submission.zip"; $new = "$r\VAIDH_submission.new.zip"
$s = Join-Path ([IO.Path]::GetTempPath()) ("vaidh-" + [guid]::NewGuid()); New-Item -ItemType Directory $s | Out-Null
try {
  foreach ($d in 'adapters','backend','docs','experiments','frontend','results','tests','VAIDH_Agentic_AI_Data_230') {
    robocopy "$r\$d" "$s\$d" /E /XD node_modules .next __pycache__ .pytest_cache .venv runtime models .git /XF .env .env.* *.pyc *.log *.db *.db-wal *.db-shm *.tsbuildinfo expected.json reference_evidence.json REPORT_NOTES.md DEMO_SCRIPT.md /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "copy failed: $d" }
  }
  # Saved rate-limit errors contain a private Groq account ID: hide it in this copy, never in the local results
  Get-ChildItem "$s\results" -Recurse -File | ForEach-Object { $t = [IO.File]::ReadAllText($_.FullName); $u = $t -creplace 'org_[a-z0-9]{20,}', 'org_HIDDEN'; if ($u -cne $t) { [IO.File]::WriteAllText($_.FullName, $u, (New-Object Text.UTF8Encoding $false)) } }
  foreach ($f in 'README.md','PROJECT_STATUS.md','requirements.txt','requirements.lock.txt','.env.example','.gitignore','.gitattributes','run.ps1','reset.ps1','test.sh','package.ps1') { Copy-Item "$r\$f" $s }
  if (Test-Path $new) { Remove-Item $new -Force }
  & "$env:SystemRoot\System32\tar.exe" -a -c -f $new -C $s .
  if ($LASTEXITCODE) { throw 'ZIP failed' }
  & "$r\.venv\Scripts\python.exe" "$r\experiments\check_zip.py" $new
  if ($LASTEXITCODE) { Remove-Item $new -Force; throw 'The ZIP failed its content check, so it was deleted.' }
  Move-Item $new $out -Force; "{0} ({1:N1} MB)" -f $out, ((Get-Item $out).Length / 1MB)
} finally { Remove-Item $s -Recurse -Force -ErrorAction SilentlyContinue }
exit 0
