$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

Set-Location $root
py -m streamlit run (Join-Path $root "streamlit_app.py")
