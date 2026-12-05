# ساخت و نصب IPA سیم‌بریج با Sideloadly

تاریخ ثبت: 2026-12-05

## تصمیم انتشار

TestFlight در مسیر تحویل SIMBridge استفاده نمی‌شود. خروجی iOS از GitHub Actions به‌صورت IPA بدون امضای نهایی Apple ساخته می‌شود و کاربر آن را با Sideloadly روی Windows و Apple ID رایگان خود امضا و نصب می‌کند.

## گردش کار

1. GitHub Actions سورس iOS را build می‌کند و برنامه را با Bundle ID ثابت `com.simbridge.ios` بسته‌بندی می‌کند.
2. Workflow فایل IPA را به‌عنوان Artifact نسخه‌دار منتشر می‌کند.
3. کاربر Artifact را از صفحهٔ Actions دانلود و ZIP را در صورت نیاز Extract می‌کند.
4. iPhone را با USB به Windows وصل می‌کند و Sideloadly را اجرا می‌کند.
5. IPA را در Sideloadly انتخاب می‌کند، Apple ID را وارد می‌کند و Start را می‌زند.
6. پس از نصب، در iPhone به Settings → General → VPN & Device Management رفته و Developer App مربوط را Trust می‌کند؛ نام دقیق منو ممکن است با نسخهٔ iOS فرق داشته باشد.
7. Developer Mode را در صورت درخواست iOS فعال می‌کند و دستگاه را Restart می‌کند.
8. برای تمدید برنامهٔ نصب‌شده با Apple Personal Team، IPA را دوباره با Sideloadly نصب/Refresh می‌کند.

## محدودیت‌ها و نکات امنیتی

- نصب با Apple ID رایگان، توزیع عمومی یا جایگزین App Store نیست و محدودیت‌های Personal Team اپل را دارد؛ اعتبار امضا کوتاه‌مدت است و باید پیش از انقضا Refresh انجام شود.
- رمز Apple ID را در GitHub، Issue، فایل پروژه یا پیام عمومی قرار ندهید؛ ورود فقط در Sideloadly و روی رایانهٔ مورد اعتماد انجام شود.
- Workflow نباید Certificate یا رمز Apple ID کاربر را ذخیره کند.
- IPA unsigned به‌تنهایی برنامهٔ نصب‌شده نیست؛ مرحلهٔ امضای Sideloadly ضروری است.
- قابلیت‌های Bluetooth، Background Modes و CallKit باید در خروجی واقعی و روی دستگاه بررسی شوند؛ موفقیت build به‌تنهایی تضمین اجرای پس‌زمینه یا صدای تماس نیست.
- برای هر نسخه، شمارهٔ نسخه/Build و SHA-256 فایل IPA و APK در یادداشت انتشار ثبت شود.

## معیار تحویل SIMBridge

هر انتشار آزمایشی باید حداقل شامل این دو فایل باشد:
- `SIMBridge-iOS-<version>.ipa` برای امضا و نصب با Sideloadly
- `SIMBridge-Android-<version>.apk` برای نصب روی Samsung A54

همراه artifact باید نسخهٔ سورس/commit، نتیجهٔ CI، SHA-256 و دستورالعمل نصب منتشر شود. IPA unsigned یا APK آزمایشی نباید به‌عنوان نسخهٔ نهایی تأییدشده معرفی شود.
