$ErrorActionPreference = 'Stop'
$requiredVersion = '9.3.1'
$gradle = Get-Command gradle -ErrorAction SilentlyContinue
if (-not $gradle) {
    throw "Gradle $requiredVersion is required once to generate the wrapper. Install Gradle $requiredVersion and add gradle.bat to PATH, then rerun this script."
}
& gradle wrapper --gradle-version $requiredVersion --distribution-type bin
if ($LASTEXITCODE -ne 0) { throw "Gradle wrapper generation failed with exit code $LASTEXITCODE" }
Write-Host "Gradle wrapper generated for $requiredVersion. Build with .\gradlew.bat :app:assembleDebug"
