# Build PrecisionCalculator.apk without Gradle/Android Studio.
# Requirements: JDK 17 (JAVA_HOME or -JdkPath) and Android SDK (platform 37,
# build-tools 37). Run from the project root or android folder:
#   powershell -ExecutionPolicy Bypass -File android\build_apk.ps1

param(
    [string]$SdkPath = "$env:ANDROID_HOME",
    [string]$JdkPath = $env:JAVA_HOME
)

$ErrorActionPreference = "Stop"

$androidDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SdkPath) { $SdkPath = "C:\Users\Nutzer\AppData\Local\Android\Sdk" }
if (-not $JdkPath) { $JdkPath = "C:\Users\Nutzer\jdk17\jdk-17.0.21.1+2" }

$androidJar = Join-Path $SdkPath "platforms\android-37.0\android.jar"
$buildTools = Join-Path $SdkPath "build-tools\37.0.0"
$keyStore = Join-Path $env:USERPROFILE ".android\debug.keystore"

if (-not (Test-Path $androidJar)) { throw "android.jar nicht gefunden: $androidJar" }
if (-not (Test-Path (Join-Path $buildTools "aapt2.exe"))) { throw "build-tools 37.0.0 nicht gefunden: $buildTools" }
if (-not (Test-Path (Join-Path $JdkPath "bin\javac.exe"))) { throw "JDK 17 nicht gefunden: $JdkPath" }
if (-not (Test-Path $keyStore)) { throw "debug.keystore nicht gefunden: $keyStore" }

$env:JAVA_HOME = $JdkPath
$env:PATH = (Join-Path $JdkPath "bin") + ";" + $env:PATH

$build = Join-Path $androidDir "build"
if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Force -Path $build | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $build "gen") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $build "classes") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $build "dex") | Out-Null

$resZip = Join-Path $build "res.zip"
$baseApk = Join-Path $build "base.apk"
$genDir = Join-Path $build "gen"
$classesDir = Join-Path $build "classes"
$dexDir = Join-Path $build "dex"
$unalignedApk = Join-Path $build "app-unaligned.apk"
$alignedApk = Join-Path $build "app-aligned.apk"
$finalApk = Join-Path $build "PrecisionCalculator.apk"

Write-Output "1/6: aapt2 compile"
& (Join-Path $buildTools "aapt2.exe") compile --dir (Join-Path $androidDir "res") -o $resZip
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile fehlgeschlagen" }

Write-Output "2/6: aapt2 link (R.java + base APK mit Assets)"
& (Join-Path $buildTools "aapt2.exe") link -I $androidJar -o $baseApk --manifest (Join-Path $androidDir "AndroidManifest.xml") --java $genDir -A (Join-Path $androidDir "assets") $resZip
if ($LASTEXITCODE -ne 0) { throw "aapt2 link fehlgeschlagen" }

Write-Output "3/6: javac"
$rJava = Join-Path $genDir "com\pr0polis\precisioncalculator\R.java"
$mainJava = Join-Path $androidDir "src\com\pr0polis\precisioncalculator\MainActivity.java"
& (Join-Path $JdkPath "bin\javac.exe") -encoding UTF-8 -classpath $androidJar -d $classesDir $rJava $mainJava
if ($LASTEXITCODE -ne 0) { throw "javac fehlgeschlagen" }

Write-Output "4/6: d8"
$classFiles = Get-ChildItem (Join-Path $classesDir "com\pr0polis\precisioncalculator") -Recurse -Filter *.class | ForEach-Object { $_.FullName }
& (Join-Path $buildTools "d8.bat") --output $dexDir --lib $androidJar --min-api 21 --release @classFiles
if ($LASTEXITCODE -ne 0) { throw "d8 fehlgeschlagen" }

Write-Output "5/6: classes.dex in APK + zipalign"
$dexFile = Join-Path $dexDir "classes.dex"
if (-not (Test-Path $dexFile)) { throw "classes.dex nicht erzeugt" }

$mergeScript = @'
import sys, zipfile
base, dex, out = sys.argv[1], sys.argv[2], sys.argv[3]
with zipfile.ZipFile(base, "r") as zin, zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zout:
    for info in zin.infolist():
        if info.filename != "classes.dex":
            zout.writestr(info, zin.read(info.filename))
    zout.write(dex, "classes.dex")
'@
$mergePath = Join-Path $build "merge_dex.py"
Set-Content -Path $mergePath -Value $mergeScript -Encoding UTF8
& python $mergePath $baseApk $dexFile $unalignedApk
if ($LASTEXITCODE -ne 0) { throw "DEX-Merge fehlgeschlagen" }

& (Join-Path $buildTools "zipalign.exe") -f 4 $unalignedApk $alignedApk
if ($LASTEXITCODE -ne 0) { throw "zipalign fehlgeschlagen" }

Write-Output "6/6: apksigner"
& (Join-Path $buildTools "apksigner.bat") sign --ks $keyStore --ks-pass pass:android --key-pass pass:android --ks-key-alias androiddebugkey --out $finalApk $alignedApk
if ($LASTEXITCODE -ne 0) { throw "apksigner fehlgeschlagen" }

& (Join-Path $buildTools "apksigner.bat") verify --verbose $finalApk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify fehlgeschlagen" }

$size = (Get-Item $finalApk).Length
Write-Output "APK=$finalApk SIZE=$size"
