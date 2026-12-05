# اجزای تکمیلی Tether برای پایهٔ EZcall

## اصل انتخاب

EZcall پایهٔ محصول است. Tether فقط وقتی وارد SIMBridge می‌شود که یک قابلیت موردنیاز را EZcall ندارد یا پیاده‌سازی EZcall با سیاست SIMBridge تعارض دارد. کد Tether مستقیماً و بدون تطبیق وارد نمی‌شود؛ هر بخش باید با معماری EZcall، پروتکل مشترک و تست‌های آن سازگار شود.

## قابلیت‌هایی که در EZcall موجودند و دوباره‌نویسی نمی‌شوند

- Android Sender و iOS Client
- BLE GATT، QR pairing، احراز هویت و رمزنگاری دوطرفه
- کانال صوتی جدا از کانال فرمان
- SMS، مخاطبان، SIM selection و کنترل تماس
- CallKit، رابط SwiftUI و بازیابی اتصال
- Opus، بافر صوت و گزارش/تست کیفیت
- provisioning صوتی از مسیر Wireless Debugging، USB، Shizuku یا Root

## اجزای Tether که ارزش انتقال/اقتباس دارند

### 1. Android Call Companion غیر UI

EZcall فعلاً برای کنترل تماس از InCallService وابسته به ROLE_DIALER و UI تماس خودش استفاده می‌کند. این با الزام SIMBridge ناسازگار است.

از Tether برای طراحی مسیر جایگزین استفاده می‌کنیم:
- مجوز normal با نام CALL_COMPANION_APP در Manifest
- بررسی دسترسی MANAGE_ONGOING_CALLS از TelecomManager
- AppOp مربوطه فقط از shell و در Provisioning کاربر
- سرویس InCallService غیر UI
- پاسخ/رد/قطع از طریق Call API و BroadcastReceiver
- Samsung Phone همچنان Default Dialer و مالک UI تماس

محدودیت: فرمان `cmd telecom add-or-remove-call-companion-app` یک Telecom shell/test override است، API عمومی پایدار نیست و allowlist ممکن است با Restart سرویس Telecom پاک شود. تا زمانی که روی Samsung A54 آزمایش نشده، این مسیر را پایدار یا آمادهٔ انتشار نمی‌دانیم. مسیر CompanionDeviceManager و روش‌های رسمی‌تر Android نیز باید بررسی شوند.

### 2. چرخهٔ عمر helper صوتی

از بررسی Tether برای مدیریت process، health check، token، reconnect و recovery استفاده می‌کنیم. اما هیچ‌یک از این‌ها به‌تنهایی تضمین نمی‌کند که process با UID shell بعد از Restart اندروید باقی بماند.

ADB TCP روی پورت 5555 به‌صورت پیش‌فرض فعال نمی‌شود؛ ممکن است روی رابط‌های شبکه قابل دسترسی باشد و ریسک امنیتی دارد. هرگونه استفادهٔ احتمالی باید opt-in، محدود، قابل لغو و با هشدار روشن باشد.

### 3. مسیرهای صوتی ویژهٔ Samsung

Patchهای Tether برای انتخاب مسیرهای VOICE_DOWNLINK و AudioTrack با CALL_ASSISTANT فقط نقطهٔ شروع آزمایش هستند. ترتیب مسیرها باید با A54 و Android 17 اندازه‌گیری شود؛ انتخاب مسیر صوتی نباید صرفاً بر اساس مدل دستگاه hard-code شود.

## معیار پذیرش

- هیچ درخواست یا تغییر ROLE_DIALER وجود نداشته باشد.
- InCallService هیچ UI جایگزینی باز نکند.
- Samsung Phone پیش‌فرض باقی بماند.
- تماس واقعی از iPhone پاسخ داده، رد و قطع شود.
- صدای دوطرفه روی BLE با Wi-Fi خاموش کار کند.
- خاموش‌بودن Wireless Debugging پس از Provisioning و رفتار پس از reboot جداگانه تست شود.
- کیفیت صدا با iTell روی همان A54 مقایسه شود.
