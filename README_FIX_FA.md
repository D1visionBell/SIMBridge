# SIMBridge iOS 0.1.6 — Fix Missing CFBundleExecutable

## علت خطا

در IPA قبلی، فایل `ios-client/Info.plist` فاقد کلید الزامی `CFBundleExecutable` بود. پیام Sideloadly در مرحله نصب این موضوع را صریحاً اعلام می‌کند:

`MissingBundleExecutable ... SimBridge.app has missing or invalid CFBundleExecutable in its Info.plist`

این خطا با خطای قبلی 403 فرق دارد: این بار IPA تا مرحله نصب/اعتبارسنجی Bundle رسیده و مشکل در metadata بسته برنامه است.

## اصلاح

- افزودن `CFBundleExecutable` با مقدار `$(EXECUTABLE_NAME)`.
- استفاده از مقادیر Build Setting برای Bundle ID، نام محصول و نسخه‌ها تا اطلاعات plist با تنظیمات Xcode همگام بماند.
- افزودن اعتبارسنجی در Workflow: `plutil -lint`، خواندن `CFBundleExecutable`، بررسی وجود فایل اجرایی و executable بودن آن.
- باز کردن IPA ساخته‌شده و تکرار اعتبارسنجی روی `Payload/SimBridge.app` پیش از Upload Artifact.

## اعمال روی GitHub

محتویات این Patch را در ریشه Repository موجود کپی و فایل‌های هم‌نام را جایگزین کنید:

- `ios-client/Info.plist`
- `.github/workflows/build-ios-unsigned-ipa.yml`

سپس Commit و Push کنید و Workflow آیفون را اجرا کنید. Artifact جدید باید `SIMBridge-iOS-unsigned-IPA-validated` باشد.

## نصب

IPA قبلی را کنار بگذارید و فقط Artifact جدید را با Sideloadly امضا و نصب کنید. اگر نسخه قبلی SIMBridge نصب شده، هنگام نصب به همان Bundle ID توجه کنید؛ Sideloadly ممکن است Bundle ID را برای Apple ID رایگان تغییر دهد.

## دامنه تضمین

این Patch علت مشخص‌شده در پیام Sideloadly را اصلاح می‌کند و Workflow از ارسال IPAای که فاقد executable معتبر باشد جلوگیری می‌کند. اجرای واقعی Xcode 27 و نصب روی دستگاه در این محیط انجام نشده و باید نتیجه GitHub Actions و نصب مجدد تأیید شود.
