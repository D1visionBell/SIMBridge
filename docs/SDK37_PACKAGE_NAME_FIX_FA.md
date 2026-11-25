# اصلاح نصب Android SDK 37 برای GitHub Actions — SIMBridge 0.1.4-dev

## علت خطا

در خروجی SDK Manager، شناسه `platforms;android-37` پیدا نمی‌شود. شناسه رسمی بسته Android 17 در SDK Repository به شکل زیر است:

`platforms;android-37.0`

هشدار «sdkmanager is deprecated» صرفاً هشدار ابزار است و علت توقف Build نیست.

## نکته سازگاری مسیر

پلتفرم پس از نصب در مسیر `platforms/android-37.0` قرار می‌گیرد، اما AGP هنگام استفاده از `compileSdk = 37` مسیر `platforms/android-37` را جست‌وجو می‌کند. Workflow بعد از نصب، در صورت نبودن مسیر دوم، یک symlink با نام `android-37` به `android-37.0` می‌سازد.

## فایل‌هایی که باید جایگزین شوند

فقط این فایل در Repository موجود جایگزین شود:

`.github/workflows/build-android-apk.yml`

نیازی به تغییر `compileSdk = 37`، AGP `9.1.1` یا Gradle `9.3.1` نیست. `targetSdk = 36` نیز بدون تغییر باقی می‌ماند.

## مراحل GitHub

1. فایل ZIP را استخراج کنید.
2. مسیر `.github/workflows/build-android-apk.yml` داخل ZIP را در همان مسیر Repository کپی و جایگزین کنید.
3. Commit و Push کنید.
4. از تب Actions اجرای جدید را باز کنید.

در مرحله نصب SDK، انتظار می‌رود `platforms;android-37.0` نصب شود و سپس تست وجود فایل `platforms/android-37/android.jar` موفق باشد.

## وضعیت اعتبارسنجی

این Patch بر اساس شناسه بسته API 37 و رفتار مسیر مورد انتظار AGP تهیه شده است. هنوز روی Repository کاربر اجرا نشده است؛ موفقیت Build فقط پس از اجرای GitHub Actions قابل تأیید است.
