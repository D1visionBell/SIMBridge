# ساخت APK پروژه SIMBridge با GitHub Actions

این مخزن طوری تنظیم شده است که GitHub به‌صورت ابری APK آزمایشی اندروید را بسازد. برای این کار نیازی به نصب Android Studio، JDK یا Gradle روی ویندوز نیست.

## روش پیشنهادی: GitHub Desktop

1. فایل `SIMBridge_GitHub_Ready.zip` را دانلود و Extract کنید.
2. GitHub Desktop را نصب و وارد حساب GitHub خود شوید: https://desktop.github.com/
3. از منوی `File > New repository` یک مخزن با نام `SIMBridge` بسازید. مسیر محلی را انتخاب کنید؛ برای شروع بهتر است مخزن را **Private** نگه دارید.
4. محتویات پوشه Extract‌شده را داخل پوشه مخزن تازه‌ساخته‌شده کپی کنید. دقت کنید پوشه‌های `.github`، `android-gateway`، `ios-client`، `protocol` و فایل‌های README مستقیماً در ریشه مخزن قرار بگیرند؛ نباید یک پوشه اضافی `SIMBridge_MVP` بین ریشه مخزن و این پوشه‌ها ایجاد شود.
5. در GitHub Desktop در قسمت Summary بنویسید `Add SIMBridge source and Android build workflow` و روی `Commit to main` بزنید.
6. روی `Publish repository` کلیک کنید. برای توسعه اولیه گزینه Private را نگه دارید.
7. پس از انتشار، در صفحه مخزن GitHub وارد زبانه `Actions` شوید و Workflow با نام `Build SIMBridge Android APK` را باز کنید.
8. با هر Push به شاخه `main` یا `master`، ساخت خودکار اجرا می‌شود. برای اجرای دستی نیز `Run workflow` را بزنید.
9. وقتی وضعیت اجرا سبز شد، وارد همان اجرای موفق شوید. پایین صفحه در بخش `Artifacts` فایل `SIMBridge-debug-APK` را دانلود کنید.
10. ZIP دانلودشده را Extract کنید. فایل `app-debug.apk` داخل آن قرار دارد.

## روش جایگزین بدون GitHub Desktop

می‌توانید از سایت GitHub یک Repository بسازید و فایل‌ها را با `Add file > Upload files` بارگذاری کنید؛ اما باید ساختار پوشه‌ها حفظ شود و پوشه مخفی `.github/workflows` نیز حتماً آپلود شود. برای جلوگیری از اشتباه در ساختار پوشه‌ها، GitHub Desktop پیشنهاد می‌شود.

## ساختار لازم در ریشه Repository

```text
SIMBridge/
├── .github/
│   └── workflows/
│       └── build-android-apk.yml
├── android-gateway/
│   ├── app/
│   ├── build.gradle.kts
│   └── settings.gradle.kts
├── ios-client/
├── protocol/
├── docs/
├── tools/
├── README_FA.md
└── README_GITHUB_FA.md
```

## تنظیمات ساخت

Workflow از تنظیمات موجود پروژه استفاده می‌کند:

- JDK: 17
- Gradle: 8.13 (نصب‌شده در Runner؛ Wrapper لازم نیست)
- Android compile SDK: 36
- Android build-tools: 36.0.0
- Android min SDK: 34
- Android target SDK: 36
- خروجی: Debug APK با نام `app-debug.apk`

## نکات مهم

- این فایل **Debug APK** می‌سازد و برای آزمایش روی Galaxy A54/A53 است؛ خروجی Release امضاشده برای Google Play نیست.
- برای نصب روی گوشی، APK را دانلود و منتقل کنید. هنگام نصب ممکن است لازم باشد اجازه `Install unknown apps` را برای مرورگر یا فایل‌منیجر فعال کنید.
- اگر اجرای GitHub Actions قرمز شد، روی همان اجرای ناموفق کلیک کنید، مرحله قرمز `Build debug APK` را باز کنید و متن خطا را بفرستید. از روی خطا اصلاح می‌کنیم.
- APK ساخته‌شده هنوز تأیید سازگاری با A53 و A54 محسوب نمی‌شود؛ نصب و آزمون واقعی روی هر دو لازم است.
- کلید امضای Release، رمزها، فایل‌های keystore و اطلاعات خصوصی را هرگز به مخزن یا فایل Workflow اضافه نکنید. برای انتشار عمومی، امضای Release و مدیریت امن GitHub Secrets باید جداگانه تنظیم شود.
- مخزن را تا زمان بررسی کد و تکمیل سیاست‌های مجوز SMS/تماس Google Play خصوصی نگه دارید؛ عمومی بودن مخزن به معنی تأیید برنامه در Google Play نیست.


## 0.1.13 – BLE-backed WebSocket authentication
After a successful SIMBridge BLE pairing, the iOS client stores the pairing secret in Keychain and Android stores it encrypted with Android Keystore. WebSocket authentication can then use a fresh HMAC-SHA256 challenge-response, so the user no longer needs to type the legacy token. The Android IP address and Connect action are still required. The legacy token remains as a fallback. Note: this release authenticates the WebSocket session; it does not yet encrypt SMS payloads end-to-end.


## نسخه 0.1.16

همگام‌سازی مخاطبین اندروید به آیفون از طریق BLE رمزنگاری‌شده اضافه شده است. برای جزئیات و روش آزمایش به `docs/RELEASE_NOTES_0_1_16_FA.md` مراجعه کنید.


## Version 0.1.17

Fixes BLE contact-sync crashes by bounding notification fragments to the negotiated ATT MTU and the 512-byte GATT attribute-value limit. Notification errors are handled without crashing the gateway. The encrypted frame format and SMS path remain unchanged.


## تماس‌ها / Call status (0.1.18)

نسخه 0.1.18 وضعیت تماس هر سیم‌کارت را از Android به آیفون از مسیر BLE رمزنگاری‌شده می‌فرستد. نمایش شماره تماس‌گیرنده اختیاری است و به مجوز حساس `READ_CALL_LOG` وابسته است؛ بدون آن، وضعیت تماس و اسلات سیم‌کارت همچنان گزارش می‌شود. آیفون شماره را با مخاطبین همگام‌شده تطبیق می‌دهد. پاسخ، رد، تماس خروجی و انتقال صدا هنوز در این نسخه پیاده‌سازی نشده‌اند.

## Version 0.1.19 — Incoming call screen

When `CALL_STATE_CHANGED` with `RINGING` reaches iOS, the app now presents an in-app full-screen incoming-call view. It resolves the caller against synced contacts and displays the phone number and SIM slot when available. The view closes when `IDLE` arrives. Answer/reject controls are not implemented yet. See `docs/RELEASE_NOTES_0_1_19_FA.md` for the test plan.
