# Clean reset of the demo workspace only. Results, usage log and encoder cache are kept. Stop the API first.
Remove-Item "$PSScriptRoot\runtime\workspace.db*" -ErrorAction SilentlyContinue; "Workspace reset."
