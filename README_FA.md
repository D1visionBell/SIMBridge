# SIMBridge iOS Wi-Fi connection fix 0.1.7

این Patch دو اصلاح دارد:

1. مقدار پیش‌فرض IP در آیفون خالی شده است؛ `192.168.43.1` آدرس ثابت/فرضی قبلی بود و از شبکه خوانده نمی‌شد.
2. کلاینت iOS منتظر پیام `PAIRING_REQUIRED` از سرور اندروید می‌ماند و سپس پیام `AUTH` را می‌فرستد تا ارسال احراز هویت پیش از برقرارشدن WebSocket رخ ندهد.

## اعمال Patch
فایل‌های داخل `ios-client/SimBridge` را در همان مسیر پروژه جایگزین کنید، Commit و Push کنید و Workflow iOS را دوباره اجرا کنید. سپس IPA جدید را با Sideloadly نصب کنید.

## آدرس صحیح
- در A54، IP رابط Wi-Fi/Hotspot را وارد کنید، نه آدرس‌های `rmnet`.
- بهترین مرجع، مقدار `Router` در Settings > Wi-Fi > (i) شبکه Hotspot روی آیفون است.
- پورت در برنامه ثابت و برابر 8765 است؛ در فیلد IP فقط آدرس را وارد کنید.
- Gateway اندروید باید قبل از Connect فعال باشد و آیفون به Hotspot همان گوشی متصل باشد.

این Patch به‌تنهایی ارتباط واقعی را اثبات نمی‌کند؛ باید با هر دو دستگاه روی شبکه محلی تست شود.


### بررسی فنی iTell و آزمون BLE

گزارش تحلیل APK و روش اجرای تست سازگاری اولیه iTell iOS در `docs/ITELL_APK_ANALYSIS_AND_PROBE_FA.md` قرار دارد. نسخه 0.1.9 شامل GATT diagnostic probe است و هنوز کلاینت تماس/صوت یا handshake اختصاصی iTell محسوب نمی‌شود.


## نسخه 0.1.10 — توقف BLE آزمایشی خودکار

- اجرای خودکار GATT/Advertising با UUIDهای مشاهده‌شده در iTell از سرویس اصلی حذف شد.
- درخواست مجوز Bluetooth دیگر شرط شروع Gateway پیامک نیست.
- نوع Foreground Service به `remoteMessaging` محدود شد تا زمان پیاده‌سازی ماژول BLE مستقل.
- WebSocket پیامک روی پورت 8765 و CallStateMonitor حفظ شده‌اند.
- کد تشخیصی قدیمی برای مطالعه باقی مانده، اما هیچ ارجاع اجرایی از Gateway ندارد.
- Pairing واقعی iTell و Pairing مستقل SIMBridge هنوز پیاده‌سازی نشده‌اند.

نقشه راه دو مسیر در `docs/ROADMAP_AND_DUAL_TRACK_PLAN_FA.md` آمده است.


## نسخه 0.1.11 — زیرساخت اولیه Pairing مستقل

- QR اختصاصی `simbridgepair:v1` با کلید موقت P-256 و nonce تصادفی اضافه شد.
- BLE Advertising و GATT Server فقط با فشردن دکمه Pairing فعال می‌شوند؛ شروع Gateway پیامک همچنان مستقل است.
- سرویس و UUIDهای BLE اختصاصی SIMBridge هستند و از UUIDهای iTell استفاده نمی‌کنند.
- محاسبه اولیه ECDH و HKDF-SHA256 اضافه شده است.
- WebSocket پیامک، پورت 8765 و CallStateMonitor حفظ شده‌اند.
- این نسخه هنوز Pairing کامل نیست؛ کلاینت BLE آیفون، احراز اصالت دوطرفه، تأیید کلید و رمزنگاری داده هنوز در مرحله بعد قرار دارند.
- جزئیات و محدودیت‌ها: `docs/RELEASE_NOTES_0_1_11_FA.md` و `protocol/PROTOCOL.md`.
