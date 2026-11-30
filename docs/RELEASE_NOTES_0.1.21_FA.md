# SIMBridge 0.1.21

- Version metadata advanced to 0.1.21 (Android versionCode 19; iOS build 19).
- Added static analysis report for the user-provided iTell 1.7.50 APK.
- Existing BLE pairing, SMS, contacts, call-state and signalling code remains unchanged.
- No audio media bridge is claimed in this build: the iTell media packet direction, MTU, framing and Koala preset mapping are not proven by static APK inspection.
- Android Default Dialer role is not requested automatically. Do not select SIMBridge as the default calling app.
