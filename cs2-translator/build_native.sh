#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
os=$(uname -s)
arch=$(uname -m)
case "$os" in
  Darwin) backend=darwin; capture=darwin; extra=(--collect-all _sounddevice_data) ;;
  Linux) backend=xorg; capture=linux; extra=() ;;
  *) echo "Use build.ps1 on Windows" >&2; exit 1 ;;
esac
"${PYTHON:-python3}" -m venv .venv
py=.venv/bin/python
"$py" -m pip install -r requirements.txt
"$py" -c 'import tkinter, sounddevice, faster_whisper, mss, PIL, core, numpy'
"$py" -m unittest discover -s tests
"$py" -m PyInstaller --clean --noconfirm --windowed --onedir --noupx \
  --name CS2Translator --collect-data opencc --collect-all faster_whisper --collect-all ctranslate2 \
  --collect-all onnxruntime --collect-all av --copy-metadata faster-whisper \
  --copy-metadata huggingface-hub --hidden-import _cffi_backend \
  --hidden-import "pynput.keyboard._$backend" --hidden-import "pynput.mouse._$backend" \
  --hidden-import "pynput._util.$backend" --hidden-import "mss.$capture" \
  "${extra[@]}" app.py
cd dist
if [[ "$os" == Darwin ]]; then
  test -x CS2Translator.app/Contents/MacOS/CS2Translator
  /usr/libexec/PlistBuddy -c 'Add :NSMicrophoneUsageDescription string Record push-to-talk speech and routed game audio for translation.' CS2Translator.app/Contents/Info.plist
  codesign --force --deep --sign - CS2Translator.app
  ditto -c -k --keepParent CS2Translator.app "CS2Translator-macOS-$arch.zip"
else
  test -x CS2Translator/CS2Translator
  tar -czf "CS2Translator-Linux-$arch.tar.gz" CS2Translator
fi
