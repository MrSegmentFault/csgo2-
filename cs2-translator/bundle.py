import sys, zipfile, subprocess
from pathlib import Path
root=Path(sys.base_prefix)
dist=Path('dist')
dist.mkdir(exist_ok=True)
with zipfile.ZipFile('dist/runtime.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
    import os
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ('__pycache__','test','tests','idlelib','Scripts','libs','include')]
        if Path(folder)==root: dirs[:]=[d for d in dirs if d in ('Lib','DLLs','tcl')]
        for name in files:
            p=Path(folder)/name
            if p.parent==root and name not in ('python.exe','pythonw.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'): continue
            if p.suffix not in ('.pyc','.pdb','.whl'): z.write(p,p.relative_to(root))
    for p in ['app.py','quick.py','offline.py','core.py','hardware.py','desktop.py','starter.py','requirements.txt']: z.write(p)
subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/target:winexe','/platform:x64','/r:System.IO.Compression.FileSystem.dll','/r:System.IO.Compression.dll','/resource:dist/runtime.zip,runtime','/out:dist/CS2Translator-Setup.exe','Launcher.cs'],check=True)

