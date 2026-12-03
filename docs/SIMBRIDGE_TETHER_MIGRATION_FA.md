# مهاجرت SIMBridge به پایه Tether 1.3.3

## وضعیت این شاخه

این شاخه از مخزن فعلی SIMBridge جدا شده و برای مهاجرت به سورس
[Tether v1.3.3](https://github.com/amirwmr/tether/tree/v1.3.3) استفاده می‌شود.
شاخه `main` دست‌نخورده باقی می‌ماند.

در این Commit هنوز کد Tether در مخزن SIMBridge کپی یا تغییر داده نشده است؛
Workflow جدید فقط سورس ثابت‌شده Tether را دریافت و نسخه پایه را Build می‌کند.
این کار عمداً قبل از اعمال Patchهای حساس تماس انجام می‌شود تا یک Build مرجع
قابل تکرار داشته باشیم.

## یافته‌های تأییدشده از سورس Tether 1.3.3

- Android Manifest، سرویس `TetherInCallService` را با
  `BIND_INCALL_SERVICE` ثبت می‌کند.
- برنامه برای نقش `ROLE_DIALER`، Activity شماره‌گیر و درخواست Role دارد.
- `Adb.kt` از کلید RSA/گواهی ذخیره‌شده برای اتصال دوباره به `adbd` استفاده
  می‌کند؛ Pairing اولیه با کد شش‌رقمی Wireless Debugging انجام می‌شود.
- `Adb.bootstrap` مجوزهای لازم را از طریق Shell اعطا می‌کند.
- `HelperBridge.kt` پردازش `app_process` را با UID مربوط به Shell اجرا می‌کند.
- Audio Helper از مسیرهای اختصاصی سیستم برای ضبط و تزریق صدای تماس استفاده
  می‌کند.
- راهنمای A54 در خود Tether، رفتار خاص Samsung هنگام قطع USB و راه‌اندازی
  دوباره `adbd` را ثبت کرده است.

## یافته‌های APK مرجع iTell 1.7.52

فایل ارسالی کاربر با نام `itell-1.7-52.apk` به‌صورت ایستا بررسی شد.
رشته‌ها و شناسه‌های DEX شامل موارد زیر هستند:

- `MANAGE_ONGOING_CALLS`
- `ensureCompanion`
- `add-or-remove-call-companion-app`
- `app_process` و نام پردازش `itell_shell`
- `keepAdbOn`

این شواهد با استفاده از مسیر Call Companion و یک پردازش Shell جداگانه سازگار
هستند؛ اما رشته‌های APK به‌تنهایی تمام ترتیب فرمان‌ها، مجوزها یا رفتار بعد از
Restart را ثابت نمی‌کنند. این جزئیات باید از رفتار runtime و مستندات Android
تأیید شوند. هیچ کد، گواهی، توکن یا لایسنس iTell کپی یا جعل نمی‌شود.

## معماری هدف

### تماس بدون Default Dialer

مسیر مورد بررسی، Android Call Companion است. قبل از حذف درخواست
`ROLE_DIALER` باید روی A54 ثابت شود که:

1. برنامه با روش رسمی/مجاز Companion ثبت می‌شود.
2. `InCallService` تماس‌های PSTN را در حالت Companion دریافت می‌کند.
3. Samsung Phone همچنان Default Dialer باقی می‌ماند.
4. پاسخ، رد، قطع تماس و تماس خروجی بدون از دست‌رفتن UI سیستم کار می‌کنند.

تا پیش از اثبات این موارد، مسیر فعلی Tether حذف نمی‌شود.

### راه‌اندازی Helper بدون Wireless Debugging دائمی

Tether از ADB Shell برای اجرای `app_process` استفاده می‌کند. هدف این است که
Pairing/Provisioning کاربرپسند و یک‌باره باشد، اما این موارد جداگانه تست شوند:

- خاموش‌کردن Wireless Debugging پس از Provisioning
- خاموش‌کردن Developer Options
- خاموش/روشن‌کردن Wi-Fi
- قطع USB در Samsung
- Force stop و بازشدن دوباره برنامه
- Restart کامل A54

اگر Android پس از خاموش‌شدن `adbd` اجازه اجرای مجدد Shell Helper را ندهد،
باید این محدودیت شفاف گزارش شود؛ نباید ادعای «بدون ADB دائمی» صرفاً بر اساس
Pairing یک‌باره ثبت شود.

### Bluetooth-only runtime

در زمان استفاده عادی، مسیر داده و صوت باید Bluetooth LE باشد. Wi-Fi فقط در
مرحله provisioning احتمالی یا اینترنت مستقل گوشی مجاز است و نباید transport
تماس/SMS بین دو گوشی باشد.

## ترتیب پیاده‌سازی

1. ساخت APK و IPA مرجع از Tether v1.3.3.
2. ثبت checksum و تست نسخه پایه روی Samsung A54 و iPhone.
3. اضافه‌کردن مسیر آزمایشی Call Companion، بدون حذف Dialer فعلی.
4. تست Companion و Default Dialer سامسونگ.
5. انتقال مدیریت تماس به Companion و سپس حذف UI درخواست Default Dialer.
6. بررسی چرخه عمر Shell Helper و provisioning یک‌باره.
7. تست BLE-only شامل SMS، مخاطبین، کنترل تماس و Opus دوطرفه.
8. تست Wireless CarPlay و مسیر صدای خودرو.
9. تغییر هویت محصول به SIMBridge و ساخت APK/IPA آزمایشی.

## معیار پذیرش روی Samsung A54

- Samsung Phone در تمام مدت Default Dialer باشد.
- بعد از Provisioning، Wireless Debugging و Developer Options خاموش باشند.
- تماس ورودی و خروجی قابل مدیریت باشد.
- صدای دوطرفه واقعی برقرار باشد؛ صرفاً شمارنده یا کنترل تماس کافی نیست.
- SMS و Contacts از BLE کار کنند.
- با خاموش‌کردن Wi-Fi ارتباط برنامه قطع نشود.
- پس از Restart گوشی، نیاز provisioning مجدد به‌طور دقیق ثبت شود.

## Workflow

از GitHub Actions و Workflow زیر برای ساخت نسخه مرجع استفاده می‌شود:

`.github/workflows/build-tether-baseline.yml`

Artifactها نسخه خام Tether 1.3.3 هستند و هنوز SIMBridge تغییر‌یافته محسوب
نمی‌شوند.
