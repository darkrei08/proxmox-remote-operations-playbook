[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$SourceRoot,
    [Parameter(Mandatory)]
    [string]$VirtioRoot,
    [Parameter(Mandatory)]
    [string]$MountRoot,
    [int]$InstallIndex = 1
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$bootWim = Join-Path $SourceRoot 'sources\boot.wim'
$installWim = Join-Path $SourceRoot 'sources\install.wim'
$drivers = @(
    (Join-Path $VirtioRoot 'vioscsi\w11\AMD64\vioscsi.inf'),
    (Join-Path $VirtioRoot 'viostor\w11\AMD64\viostor.inf'),
    (Join-Path $VirtioRoot 'NetKVM\w11\AMD64\netkvm.inf'),
    (Join-Path $VirtioRoot 'Balloon\w11\AMD64\balloon.inf')
)

foreach ($path in @($bootWim, $installWim) + $drivers) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required file not found: $path"
    }
}
New-Item -ItemType Directory -Path $MountRoot -Force | Out-Null

function Invoke-Dism {
    param([Parameter(Mandatory)][string[]]$Arguments)
    & dism.exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "DISM failed with exit code ${LASTEXITCODE}: $($Arguments -join ' ')"
    }
}

function Add-DriversToImage {
    param(
        [Parameter(Mandatory)][string]$Image,
        [Parameter(Mandatory)][int]$Index,
        [Parameter(Mandatory)][string]$MountPath
    )
    New-Item -ItemType Directory -Path $MountPath -Force | Out-Null
    try {
        Invoke-Dism @('/Mount-Image', "/ImageFile:$Image", "/Index:$Index", "/MountDir:$MountPath")
        foreach ($driver in $drivers) {
            Invoke-Dism @('/Image:' + $MountPath, '/Add-Driver', "/Driver:$driver")
        }
        Invoke-Dism @('/Unmount-Image', "/MountDir:$MountPath", '/Commit')
    } catch {
        & dism.exe /Unmount-Image "/MountDir:$MountPath" /Discard | Out-Null
        throw
    }
}

# boot.wim index 2 is the Windows Setup environment in standard media.
Add-DriversToImage -Image $bootWim -Index 2 -MountPath (Join-Path $MountRoot 'boot')
Add-DriversToImage -Image $installWim -Index $InstallIndex -MountPath (Join-Path $MountRoot 'install')
Write-Output 'VirtIO driver injection completed for boot.wim and install.wim.'
