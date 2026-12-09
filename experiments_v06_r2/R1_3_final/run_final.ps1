# R1.3 final merge + paper tables. Run on the i9 AFTER the box sync has pulled the latest parts from
# i7win10, i7win11b, office (and vivo) into R1_3_collected\<host>\parts (the i9 cannot reach those PCs itself; i9 parts are
# read live from R1_3_i9). Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File <WORKDIR>\R1_3_final\run_final.ps1
param([string]$ExpectMd5 = "FC625D164240F1FD93B13A135A4352E2")
$R = "<WORKDIR>"; $F = "$R\R1_3_final"; $Py = "python"
"--- freshness of part folders (newest held-out part) $(Get-Date -Format s)"
foreach ($h in "i7win10","i7win11b","office","vivo") { $n = Get-ChildItem "$R\R1_3_collected\$h\parts" -Filter heldout__*.csv -ErrorAction SilentlyContinue | Sort LastWriteTime | Select -Last 1; "  $h  $($n.LastWriteTime)  ($(@(Get-ChildItem "$R\R1_3_collected\$h\parts" -Filter heldout__*.csv).Count) held-out files)" }
$n = Get-ChildItem "$R\R1_3_i9\results\r1_3\parts" -Filter heldout__*.csv | Sort LastWriteTime | Select -Last 1; "  i9 (live)  $($n.LastWriteTime)"
$env:PYTHONIOENCODING = "utf-8"
& $Py "$F\r1_3_final.py" --expect-md5 $ExpectMd5 2>&1 | Tee-Object -FilePath "$F\run_final_last.log"
