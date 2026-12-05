#!/usr/bin/env python3
"""SIMBridge product branding, Android namespace and generated launcher icons."""
from pathlib import Path
import json, re
import cairosvg

ROOT = Path(__file__).resolve().parents[2]
ASSET = ROOT / "assets" / "simbridge-app-icon.svg"
ANDROID = ROOT / "upstream" / "ezcall" / "android"
IOS = ROOT / "upstream" / "ezcall" / "ios"
NATIVE_ANDROID = ROOT / "android-gateway"
NATIVE_IOS = ROOT / "ios-client"

if not ASSET.exists():
    raise SystemExit(f"Missing SIMBridge icon source: {ASSET}")

def replace_branding(base):
    suffixes = {".kt", ".java", ".aidl", ".xml", ".plist", ".strings", ".xcstrings", ".swift", ".pbxproj", ".xcscheme", ".kts", ".json", ".entitlements"}
    for p in base.rglob("*"):
        if not p.is_file() or p.suffix not in suffixes:
            continue
        try:
            s = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        old = s
        s = s.replace("app.ezcall.android", "com.simbridge.gateway").replace("app.ezcall", "com.simbridge")
        s = s.replace("EZCALL_", "SIMBRIDGE_")
        s = s.replace("EZcall", "SIMBridge").replace("EasyCall", "SIMBridge").replace("Ezcall", "SIMBridge")
        if s != old:
            p.write_text(s, encoding="utf-8")

def android_icons(res):
    for density, px in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
        folder = res / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        cairosvg.svg2png(url=str(ASSET), write_to=str(folder / "simbridge_launcher.png"), output_width=px, output_height=px)
        cairosvg.svg2png(url=str(ASSET), write_to=str(folder / "simbridge_foreground.png"), output_width=px*3, output_height=px*3)
    adaptive = res / "mipmap-anydpi-v26" / "simbridge_launcher.xml"
    adaptive.parent.mkdir(parents=True, exist_ok=True)
    adaptive.write_text(
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        ' <background android:drawable="@android:color/black"/>\n'
        ' <foreground android:drawable="@mipmap/simbridge_foreground"/>\n'
        ' <monochrome android:drawable="@mipmap/simbridge_foreground"/>\n'
        '</adaptive-icon>\n', encoding="utf-8")

def main():
    if ANDROID.exists():
        replace_branding(ANDROID)
        manifest = ANDROID / "app/src/main/AndroidManifest.xml"
        s = manifest.read_text(encoding="utf-8")
        s = re.sub(r'android:icon="@mipmap/[^"]+"', 'android:icon="@mipmap/simbridge_launcher"', s)
        s = re.sub(r'android:roundIcon="@mipmap/[^"]+"', 'android:roundIcon="@mipmap/simbridge_launcher"', s)
        s = s.replace('android:label="@string/s_sender_name"', 'android:label="SIMBridge"')
        manifest.write_text(s, encoding="utf-8")
        gradle = ANDROID / "app/build.gradle.kts"
        s = gradle.read_text(encoding="utf-8")
        s = s.replace('namespace = "app.ezcall.android"', 'namespace = "com.simbridge.gateway"')
        s = s.replace('applicationId = "app.ezcall.android"', 'applicationId = "com.simbridge.gateway"')
        s = s.replace('versionCode = 21', 'versionCode = 22').replace('versionName = "0.1.21"', 'versionName = "0.1.22"')
        gradle.write_text(s, encoding="utf-8")
        android_icons(ANDROID / "app/src/main/res")
    if ANDROID.exists():
        # AIDL requires the physical path to match its declared Java package.
        aidl_root = ANDROID / "app/src/main/aidl"
        if aidl_root.exists():
            for aidl in list(aidl_root.rglob("*.aidl")):
                match = re.search(r"^\s*package\s+([A-Za-z0-9_.]+)\s*;", aidl.read_text(encoding="utf-8"), re.M)
                if match:
                    target = aidl_root / Path(*match.group(1).split(".")) / aidl.name
                    if target != aidl:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        aidl.replace(target)
    if IOS.exists():
        replace_branding(IOS)
        # Keep Xcode's project paths synchronized with every branded source filename.
        for p in sorted(IOS.rglob("*"), key=lambda x: len(x.parts), reverse=True):
            if p.name and ("Ezcall" in p.name or "EasyCall" in p.name):
                new_name = p.name.replace("Ezcall", "SIMBridge").replace("EasyCall", "SIMBridge")
                p.rename(p.with_name(new_name))
        assets = IOS / "ezcall/Assets.xcassets"
        iconset = assets / "SIMBridgeAppIcon.appiconset"
        iconset.mkdir(parents=True, exist_ok=True)
        cairosvg.svg2png(url=str(ASSET), write_to=str(iconset / "AppIcon.png"), output_width=1024, output_height=1024)
        (iconset / "Contents.json").write_text(json.dumps({
            "images":[{"filename":"AppIcon.png","idiom":"universal","platform":"ios","size":"1024x1024"}],
            "info":{"author":"xcode","version":1}
        }, indent=2) + "\n", encoding="utf-8")
        pbx = IOS / "ezcall.xcodeproj/project.pbxproj"
        if pbx.exists():
            s = pbx.read_text(encoding="utf-8").replace("EzcallAppIcon", "SIMBridgeAppIcon")
            s = s.replace("EZCALL_BUNDLE_IDENTIFIER", "SIMBRIDGE_BUNDLE_IDENTIFIER")
            s = s.replace("EZCALL_CALLING_APP_ENTITLEMENTS", "SIMBRIDGE_CALLING_APP_ENTITLEMENTS")
            pbx.write_text(s, encoding="utf-8")
        ent = IOS / "SIMBridge.entitlements"
        if not ent.exists():
            old = IOS / "Ezcall.entitlements"
            if old.exists():
                old.rename(ent)
    # The repository also ships the native SIMBridge gateway clients. Brand those
    # actual app targets too; patching only the upstream EZcall tree leaves the
    # installed Android launcher icon and iOS app icon untouched.
    if NATIVE_ANDROID.exists():
        replace_branding(NATIVE_ANDROID)
        manifest = NATIVE_ANDROID / "app/src/main/AndroidManifest.xml"
        s = manifest.read_text(encoding="utf-8")
        s = re.sub(r'android:label="[^"]+"', 'android:label="SIMBridge"', s, count=1)
        s = re.sub(r'android:icon="[^"]+"', 'android:icon="@mipmap/simbridge_launcher"', s, count=1)
        if 'android:icon=' not in s:
            s = s.replace('<application\n', '<application\n        android:icon="@mipmap/simbridge_launcher"\n')
        s = re.sub(r'android:roundIcon="[^"]+"', 'android:roundIcon="@mipmap/simbridge_launcher"', s, count=1)
        manifest.write_text(s, encoding="utf-8")
        android_icons(NATIVE_ANDROID / "app/src/main/res")
    if NATIVE_IOS.exists():
        replace_branding(NATIVE_IOS)
        assets = NATIVE_IOS / "SimBridge/Assets.xcassets"
        iconset = assets / "AppIcon.appiconset"
        iconset.mkdir(parents=True, exist_ok=True)
        cairosvg.svg2png(url=str(ASSET), write_to=str(iconset / "AppIcon.png"), output_width=1024, output_height=1024)
        (iconset / "Contents.json").write_text(json.dumps({
            "images":[{"filename":"AppIcon.png","idiom":"universal","platform":"ios","size":"1024x1024"}],
            "info":{"author":"xcode","version":1}
        }, indent=2) + "\n", encoding="utf-8")
        pbx = NATIVE_IOS / "SimBridge.xcodeproj/project.pbxproj"
        if pbx.exists():
            s = pbx.read_text(encoding="utf-8")
            if "Assets.xcassets" not in s:
                s = s.replace(
                    'A00000000000000000000046 /* BLEPairingManager.swift */ = { isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = BLEPairingManager.swift; sourceTree = "<group>"; };',
                    'A00000000000000000000046 /* BLEPairingManager.swift */ = { isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = BLEPairingManager.swift; sourceTree = "<group>"; };\n    A00000000000000000000047 /* Assets.xcassets */ = { isa = PBXFileReference; lastKnownFileType = folder.assetcatalog; path = Assets.xcassets; sourceTree = "<group>"; };'
                )
                s = s.replace('A00000000000000000000046,); path = SimBridge;', 'A00000000000000000000046, A00000000000000000000047,); path = SimBridge;')
                s = s.replace('A00000000000000000000080 /* Resources */ = { isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ();', 'A00000000000000000000080 /* Resources */ = { isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = (A00000000000000000000066,);')
                s = s.replace('A00000000000000000000065 = { isa = PBXBuildFile; fileRef = A00000000000000000000046; };',
                    'A00000000000000000000065 = { isa = PBXBuildFile; fileRef = A00000000000000000000046; };\n    A00000000000000000000066 = { isa = PBXBuildFile; fileRef = A00000000000000000000047; };')
            s = s.replace('MARKETING_VERSION = 0.1.24;', 'ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon; MARKETING_VERSION = 0.1.24;')
            pbx.write_text(s, encoding="utf-8")
    print("SIMBridge branding applied to upstream and native Android/iOS app targets.")

if __name__ == "__main__":
    main()
