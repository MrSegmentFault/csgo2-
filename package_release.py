from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import shutil
base = Path(__file__).resolve().parent
out = base/'release'/'v0.3.0'
out.mkdir(exist_ok=True,parents=True)
src = base/'cs2-translator'
exe = src/'dist'/'CS2Translator-Setup.exe'
files = [base/f for f in ('README.md','RELEASE.md','.gitignore','publish.ps1','package_release.py','.github/workflows/windows.yml','.github/workflows/desktop.yml')]
files += [src/f for f in ('app.py','callouts.py','offline.py','quick.py','tests/test_quick.py','core.py','desktop.py','hardware.py','starter.py','Launcher.cs','bundle.py','build_native.sh','build.ps1','requirements.txt','tests/test_core.py','tests/test_desktop.py','tests/test_hardware.py')]
digest = lambda data: sha256(data).hexdigest()
archive = out/'CS2Translator-v0.3.0.zip'
with ZipFile(archive,'w',ZIP_DEFLATED) as z:
    lines=[]
    for path in files+[exe]:
        name=path.relative_to(base).as_posix()
        data=path.read_bytes()
        z.writestr(name,data)
        lines.append(f'{digest(data)}  {name}\n')
    z.writestr('MANIFEST.sha256',''.join(lines))
with ZipFile(archive) as z:
    assert z.testzip() is None
    for line in z.read('MANIFEST.sha256').decode().splitlines():
        sha,name=line.split('  ',1)
        assert digest(z.read(name))==sha
offline=src/'dist'/'CS2Translator-Offline.exe'
for f in (exe,offline,base/'RELEASE.md',base/'README.md'):
    shutil.copyfile(f,out/f.name)
def file_hash(path):
    h=sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(4*1024*1024):
            h.update(chunk)
    return h.hexdigest()
(out/'SHA256SUMS.txt').write_text(''.join(f'{file_hash(f)}  {f.name}\n' for f in [archive,out/exe.name,out/offline.name,out/'RELEASE.md',out/'README.md']),encoding='ascii',newline='\n')
print('Verified',len(lines),'files',archive)
