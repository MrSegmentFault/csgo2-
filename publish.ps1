$ErrorActionPreference = 'Stop'
$repo = 'MrSegmentFault/csgo2-'
$tag = 'v0.3.0'
$assets = Join-Path $PSScriptRoot "release/$tag"
function Invoke-Checked([string]$exe, [string[]]$paramsList) {
    & $exe @paramsList
    if ($LASTEXITCODE) { throw "$exe failed ($LASTEXITCODE)" }
}
Invoke-Checked gh @('auth','status')
$sum = Join-Path $assets 'SHA256SUMS.txt'
foreach ($line in (Get-Content $sum)) {
    $sha,$name = $line -split '  ',2
    if ((Get-FileHash -LiteralPath (Join-Path $assets $name)).Hash -ne $sha) { throw "Bad hash: $name" }
}
$zip = Join-Path $assets "CS2Translator-$tag.zip"
$dest = Join-Path $env:TEMP ("cs2-publish-" + [guid]::NewGuid())
$source = "$dest-source"
Expand-Archive -LiteralPath $zip -DestinationPath $source
Invoke-Checked gh @('repo','clone',$repo,$dest)
Push-Location $dest
try {
    if (git tag --list $tag) { throw "Tag already exists: $tag" }
    $branch = git branch --show-current
    if (!$branch) { throw 'Missing default branch' }
    $files = @()
    foreach ($line in (Get-Content (Join-Path $source 'MANIFEST.sha256'))) {
        $sha,$file = $line -split '  ',2
        if ($file -like '*/dist/*') { continue }
        $from = Join-Path $source $file
        if ((Get-FileHash -LiteralPath $from).Hash -ne $sha) { throw "Bad source: $file" }
        $target = Join-Path $dest $file
        if (Test-Path -LiteralPath $target) {
            if ((Get-FileHash -LiteralPath $target).Hash -eq $sha) { continue }
            if ($file -eq 'README.md') { $file = 'CS2Translator-README.md'; $target = Join-Path $dest $file }
            if ($file -eq '.gitignore') { continue }
            if (Test-Path -LiteralPath $target) { throw "Review existing file: $file" }
        }
        New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
        Copy-Item -LiteralPath $from -Destination $target
        $files += $file
    }
    if ($files.Count) {
        Invoke-Checked git (@('add','--') + $files)
        Invoke-Checked git @('commit','-m',"Release CS2 Translator $tag")
        Invoke-Checked git @('push','origin',"HEAD:$branch")
    }
    $rev = git rev-parse HEAD
    if ($LASTEXITCODE) { throw 'Missing release commit' }
    Invoke-Checked gh @('release','create',$tag,'--repo',$repo,'--target',$rev,'--title',"CS2 Translator $tag",'--notes-file',(Join-Path $assets 'RELEASE.md'),$zip,$sum,(Join-Path $assets 'CS2Translator-Offline.exe'),(Join-Path $assets 'CS2Translator-Setup.exe'),(Join-Path $assets 'README.md'),(Join-Path $assets 'RELEASE.md'))
    Invoke-Checked gh @('release','view',$tag,'--repo',$repo,'--json','url,assets')
} finally { Pop-Location }
