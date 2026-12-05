#!/usr/bin/env python3
"""Make the EZcall iOS target suitable for SIMBridge + Apple Personal Team sideloading."""
from pathlib import Path
import plistlib

ROOT = Path("upstream/ezcall")
PROJECT = ROOT / "ios/ezcall.xcodeproj/project.pbxproj"

def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one project anchor, found {count}")
    return text.replace(old, new, 1)

project = PROJECT.read_text()
project = once(
    project,
    '                AA0000000000000000000080 /* Embed App Extensions */,\n',
    "",
    "remove embedded app extensions build phase",
)
project = once(
    project,
    '            dependencies = (AA0000000000000000000082 /* PBXTargetDependency */, AF110000000000000000000C /* PBXTargetDependency */,);',
    '            dependencies = ();',
    "remove widget and autofill target dependencies",
)
if "Embed App Extensions" in project:
    raise SystemExit("Main app still embeds optional extensions")
PROJECT.write_text(project)

# Rebrand the static Info.plist; the upstream target does not generate it from build settings.
INFO = ROOT / "ios/ezcall/Info.plist"
info = plistlib.loads(INFO.read_bytes())
info["CFBundleDisplayName"] = "SIMBridge"
info["CFBundleName"] = "SIMBridge"
info.pop("CFBundleURLTypes", None)  # No widget deep link or default-messaging URL scheme in the Personal Team build.
INFO.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_XML, sort_keys=False))

# The Sideloadly build deliberately has no App Groups, Siri, default-calling,
# messaging-app or credential-provider entitlement. Core BLE, SMS relay and
# CallKit remain in the main app; widgets/Autofill/Siri are excluded.
print("SIMBridge iOS Personal Team policy overlay applied")
