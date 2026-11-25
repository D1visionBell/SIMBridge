$ErrorActionPreference = 'Stop'
$gradle = Get-Command gradle -ErrorAction SilentlyContinue
if (-not $gradle) {
    throw 'Gradle 8.13 is required once to generate the wrapper. Install Gradle 8.13 and add gradle.bat to PATH, then rerun this script.'
}
& gradle wrapper --gradle-version 8.13 --distribution-type bin
if ($LASTEXITCODE -ne 0) { throw "Gradle wrapper generation failed with exit code $LASTEXITCODE" }
Write-Host 'Gradle wrapper generated. Build with .\gradlew.bat :app:assembleDebug'
