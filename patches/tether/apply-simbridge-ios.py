#!/usr/bin/env python3
"""Brand the pinned Tether iOS client as SIMBridge and give it an independent URL scheme."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]/"upstream"/"tether"/"ios"
REPORT=ROOT/"Tether/App/ProblemReportBuilder.swift"
LINKVIEWS=ROOT/"Tether/Views/LinkViews.swift"

def once(text, old, new, label):
    n=text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected exactly one anchor, found {n}")
    return text.replace(old,new,1)

# App identity and camera-openable pairing/dial URL scheme.
xcconfig=ROOT/"Config/Tether.xcconfig"
xc=xcconfig.read_text()
xc=once(xc,"TETHER_BUNDLE_ID = com.example.tether","TETHER_BUNDLE_ID = com.simbridge.ios","iOS bundle identifier")
xc=once(xc,"TETHER_DISPLAY_NAME = Cellular","TETHER_DISPLAY_NAME = SIMBridge","iOS display name")
xcconfig.write_text(xc)

plist=ROOT/"Tether/Resources/Info.plist"
p=plist.read_text()
p=once(p,"<string>app.tether.dial</string>","<string>app.simbridge.dial</string>","URL type name")
p=once(p,"<string>tether</string>","<string>simbridge</string>","registered URL scheme")
p=p.replace("Tether connects to your Android phone","SIMBridge connects to your Android phone")
p=p.replace("Tether group here","SIMBridge group here")
plist.write_text(p)

# The generated QR code uses simbridge://; parsers continue to accept old tether:// QR codes.
dial=ROOT/"TetherCore/Sources/TetherCore/DialLink.swift"
d=dial.read_text()
d=once(d,'public static let scheme = "tether"','public static let scheme = "simbridge"',"dial URL scheme")
d=once(d,'case scheme:','case scheme, "tether":',"legacy dial URL parsing")
d=d.replace("the app's own `tether:` scheme","the app's own `simbridge:` scheme")
d=d.replace("`tether://dial", "`simbridge://dial")
dial.write_text(d)

pair=ROOT/"TetherCore/Sources/TetherCore/Util.swift"
q=pair.read_text()
q=once(q,'public static let linkPrefix = "tether://pair?c="','public static let linkPrefix = "simbridge://pair?c="',"pair QR link prefix")
q=once(q,'return t.hasPrefix("tether://pair?") || t.hasPrefix("tether:pair?") || t.hasPrefix("tether://pair/?")',
'''return t.hasPrefix("simbridge://pair?") || t.hasPrefix("simbridge:pair?") || t.hasPrefix("simbridge://pair/?") ||
            t.hasPrefix("tether://pair?") || t.hasPrefix("tether:pair?") || t.hasPrefix("tether://pair/?")''',
"legacy pairing link parser")
q=q.replace("`tether://pair", "`simbridge://pair")
pair.write_text(q)

# Brand the iPhone diagnostic report and the few direct SwiftUI audio warnings.
r=REPORT.read_text()
r=once(r,'return "Cellular \\(v) (\\(b)) · iPhone app"','return "SIMBridge \\(v) (\\(b)) · iPhone app"',"iOS report app identity")
REPORT.write_text(r)
l=LINKVIEWS.read_text()
l=l.replace("This Android phone\'s software gives Tether no call audio","This Android phone\'s software gives SIMBridge no call audio")
LINKVIEWS.write_text(l)

# Update visible localized scheme examples and test fixtures. Keep typed tether1: codes unchanged.
for base in [ROOT/"Tether/Resources", ROOT/"TetherCore/Tests", ROOT/"TetherTests", ROOT/"TetherUITests"]:
    if not base.exists():
        continue
    for p in base.rglob("*"):
        if not p.is_file() or p.suffix not in {".strings",".swift"}:
            continue
        try:
            t=p.read_text()
        except UnicodeDecodeError:
            continue
        if p.suffix==".strings":
            out=[]
            for line in t.splitlines():
                if " = " in line and line.rstrip().endswith(";"):
                    left,right=line.split(" = ",1)
                    right=right.replace("Tether","SIMBridge").replace("tether://pair","simbridge://pair").replace("tether://dial","simbridge://dial")
                    line=left+" = "+right
                out.append(line)
            t="\n".join(out)+"\n"
        else:
            t=t.replace("tether://pair","simbridge://pair").replace("tether://dial","simbridge://dial")
        p.write_text(t)

print("SIMBridge iOS identity and simbridge:// scheme applied; legacy tether:// links remain parseable.")
