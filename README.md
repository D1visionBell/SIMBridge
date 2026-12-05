# SIMBridge

**SIMBridge** دروازهٔ Bluetooth بین سیم‌کارت Android و رابط بومی iPhone است. سیم‌کارت در Samsung باقی می‌ماند و تماس و پیام از طریق BLE به iPhone منتقل می‌شود.

> وضعیت فعلی: شاخهٔ مهاجرت و توسعه است؛ هنوز نسخهٔ آمادهٔ نصب و تست نهایی نیست.

## معماری و منابع

- **پایهٔ اصلی: EZcall** — BLE، QR pairing، SMS، مخاطبان، CallKit و مسیر صوتی.
- **مکمل: Tether** — فقط برای قابلیت‌های لازم که در EZcall وجود ندارند، به‌ویژه الگوی Call Companion غیر UI و مدیریت helper.
- **معیار کیفیت: iTell** — رفتار Provisioning یک‌باره، کارکرد Bluetooth-only، پایداری تماس و کیفیت صدای دوطرفه.

## تصمیم‌های قطعی

- Samsung Phone برنامهٔ پیش‌فرض تماس Android باقی می‌ماند؛ SIMBridge نقش Default Dialer نمی‌گیرد.
- Wireless Debugging برای Provisioning اولیه یک‌بار مجاز است.
- هدف استفادهٔ روزمره فقط BLE است؛ تماس نباید به Wi-Fi یا روشن‌ماندن Wireless Debugging وابسته باشد.
- مسیر LAN/UDP audio در Android و iOS غیرفعال می‌شود.
- صدای واقعی دوطرفهٔ تماس سیم‌کارتی الزامی است؛ نمایش تماس یا دکمهٔ پاسخ به‌تنهایی کافی نیست.
- TestFlight در مسیر انتشار نیست؛ خروجی iOS یک IPA برای نصب با Sideloadly خواهد بود.
- ADB recovery اختیاری و پیش‌فرض خاموش است؛ فعال‌سازی آن هشدار امنیتی دارد و هنوز روی A54 باید آزمایش شود.

## شاخهٔ فعال

`simbridge/ezcall-mainline`

[مشاهدهٔ شاخه در GitHub](https://github.com/D1visionBell/SIMBridge/tree/simbridge/ezcall-mainline) · [Pull Request آزمایشی](https://github.com/D1visionBell/SIMBridge/pull/3)

شاخهٔ `main` تا زمان تکمیل و تأیید تست‌ها دست‌نخورده می‌ماند. PR فعلاً Draft است و نباید merge شود.

## مستندات اصلی

- [نقشهٔ راه و وضعیت پیاده‌سازی](docs/EZCALL_BASED_IMPLEMENTATION_PLAN_FA.md)
- [ماتریس EZcall / Tether / iTell](docs/EZCALL_TETHER_ITELL_FEATURE_MATRIX_FA.md)
- [خط مبنای کیفیت صوت و معیار مقایسه با iTell](docs/EZCALL_AUDIO_QUALITY_BASELINE_FA.md)
- [راهنمای ساخت IPA و نصب با Sideloadly](docs/SIMBRIDGE_IPA_SIDELOADLY_FA.md)
- [مکمل‌های فنی Tether](docs/TETHER_SUPPLEMENTAL_COMPONENTS_FA.md)
- [شواهد فنی iTell](docs/ITELL_1_7_52_REVERSE_ENGINEERING.md)

## کدهای SIMBridge و overlayها

`patches/ezcall/` شامل کدهای اختصاصی و overlayهایی است که روی نسخهٔ pinned EZcall اعمال می‌شوند:

- `apply-simbridge-policy.py` — Android policy، Call Companion، ADB recovery و BLE-only media
- `apply-simbridge-ios.py` — تنظیمات iOS، امضای Personal Team و BLE-only media
- `AdbRecovery.kt` — بازیابی اختیاری ADB پس از Provisioning
- `CallCompanionAccess.kt` و `CallCompanionProvisioning.kt` — دسترسی تماس غیر UI
- `CallAudioRouteTest.kt` — تست انتخاب مسیر صوتی Android
- `CallAudioBleOnlyCheck.swift` — بررسی BLE-only و همسانی پروفایل Opus

منابع پایه به‌صورت submodule pin شده‌اند:
- `upstream/ezcall`
- `upstream/tether`

## ساخت و تحویل

Workflow اصلی: [GitHub Actions](https://github.com/D1visionBell/SIMBridge/actions)

خروجی موردنظر:
- Android: APK آزمایشی قابل نصب روی Samsung A54
- iOS: IPA unsigned برای امضای محلی و نصب با Sideloadly

در آخرین بررسی، GitHub Actions قبل از شروع stepها runner اختصاص نداده بود؛ بنابراین تا زمان اجرای موفق workflow، APK و IPA را آمادهٔ تحویل محسوب نمی‌کنیم.

## معیار آماده‌شدن برای تست دو گوشی

1. ساخت Android و iOS و تست‌های CI موفق باشند.
2. Default Dialer در Android همچنان Samsung Phone باشد.
3. SMS و مخاطبان از BLE کار کنند.
4. تماس ورودی/خروجی با پاسخ، رد و قطع از iPhone کار کند.
5. صدای دوطرفهٔ واقعی فقط از BLE با Wi-Fi خاموش کار کند.
6. قطع و وصل Bluetooth، restart سرویس Telecom و reboot دستگاه بررسی شوند.
7. کیفیت صدا با iTell در شرایط یکسان مقایسه شود.
8. نصب IPA با Sideloadly روی iPhone تأیید شود.

تا قبل از عبور از این معیارها، نسخهٔ شاخهٔ فعال آزمایشی است و نباید به‌عنوان Release معرفی شود.
