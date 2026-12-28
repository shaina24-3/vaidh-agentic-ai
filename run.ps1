# Starts encoder, API and UI. Ctrl+C in each window stops it.
$r = $PSScriptRoot; $py = "$r\.venv\Scripts\python.exe"; $b = "$r\backend"
Start-Process $py -ArgumentList '-m','uvicorn','vaidh.encoder_service:app','--port','8099' -WorkingDirectory $b
Start-Process $py -ArgumentList '-m','uvicorn','vaidh.api:app','--port','8000' -WorkingDirectory $b
Set-Location "$r\frontend"; npm run dev
