param([string]$Python = "python")
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    & $Python -m venv .venv
    if ($LASTEXITCODE) { throw "Cannot create .venv. Use 64-bit Python 3.12." }
    $py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
    & $py -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw "Dependency installation failed" }
    & $py -c "import tkinter, soundcard, sounddevice, faster_whisper, mss, PIL, core, numpy"
    if ($LASTEXITCODE) { throw "Dependency check failed" }
    & $py -m unittest discover -s tests
    if ($LASTEXITCODE) { throw "Tests failed" }
    & $py -m PyInstaller --clean --noconfirm --onefile --windowed --noupx --name CS2Translator `
        --collect-data opencc --collect-all faster_whisper --collect-all ctranslate2 --collect-all soundcard `
        --collect-all onnxruntime --collect-all _sounddevice_data --collect-all av `
        --copy-metadata faster-whisper --copy-metadata huggingface-hub `
        --hidden-import mss.windows --hidden-import _cffi_backend starter.py
    if ($LASTEXITCODE) { throw "PyInstaller build failed" }
    $exe = Get-Item "dist\CS2Translator.exe"
    $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $exe.FullName).Hash
    "$digest  $($exe.Name)`n" | Set-Content -NoNewline -Encoding ascii -Path "$($exe.FullName).sha256"
    Write-Output $exe.FullName
} finally {
    Pop-Location
}

