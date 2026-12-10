# Offline convenience wrapper; the actual verifier is shared with run.py.
param([switch]$Strict)
$Root = Split-Path -Parent $PSScriptRoot
$Arguments = @("verify")
if ($Strict) { $Arguments += "--strict" }
python (Join-Path $Root "run.py") @Arguments
exit $LASTEXITCODE
