#!/usr/bin/env python3
"""Brand the pinned Tether iOS client as a separate SIMBridge build without changing protocol code."""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[2]/"upstream"/"tether"/"ios"
plist=ROOT/"Tether/Resources/Info.plist"
text=plist.read_text()
text=text.replace("Tether connects to your Android phone", "SIMBridge connects to your Android phone")
text=text.replace("Tether group here", "SIMBridge group here")
plist.write_text(text)
for p in (ROOT/"Tether/Resources").glob("*.lproj/Localizable.strings"):
    out=[]
    for line in p.read_text().splitlines():
        if " = " in line and line.rstrip().endswith(";"):
            left,right=line.split(" = ",1)
            right=right.replace("Tether","SIMBridge")
            line=left+" = "+right
        out.append(line)
    p.write_text("\n".join(out)+"\n")
print("SIMBridge iOS display strings applied; CallKit, Bluetooth LE and audio capabilities are unchanged.")
