# R2 final merge + tables. Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File <WORKDIR>\R2_final\run_r2_final.ps1
$F = "<WORKDIR>\R2_final"; $env:PYTHONIOENCODING = "utf-8"
& "python" "$F\r2_final.py" 2>&1 | Tee-Object -FilePath "$F\run_r2_final_last.log"
