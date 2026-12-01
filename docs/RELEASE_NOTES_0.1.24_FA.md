# SIMBridge 0.1.24 — آماده‌سازی و تشخیص مسیر صوتی

## هدف این نسخه
این نسخه بر اساس آزمایش واقعی کاربر با iTell 1.7.50 روی Galaxy A54 ساخته شده است: تماس سلولی با Wi-Fi خاموش و صدای دوطرفه از طریق Bluetooth کار کرده و آمار Opus تقریباً 250 فریم در هر پنج ثانیه در هر جهت گزارش شده است.

## تغییرات پیاده‌سازی‌شده
- Android versionName به `0.1.24` و versionCode به `22` افزایش یافت.
- iOS MARKETING_VERSION به `0.1.24` و CURRENT_PROJECT_VERSION به `22` افزایش یافت.
- ابزار فقط‌خواندنی `AudioRouteDiagnostics` به Android اضافه شد:
  - حالت AudioManager و دستگاه‌های ورودی/خروجی فعلی
  - دستگاه ارتباطی انتخاب‌شده (در API 31+)
  - موجود بودن encoder/decoder با MIME نوع `audio/opus`
  - وضعیت مجوز RECORD_AUDIO و وضعیت دسترسی CAPTURE_AUDIO_OUTPUT
- دکمه «اجرای بررسی صوتی» در صفحه Android اضافه شد. این ابزار صدا ضبط نمی‌کند و مسیر تماس را تغییر نمی‌دهد.
- iOS هنگام فعال شدن CallKit، دسته‌بندی/حالت AudioSession، نرخ نمونه‌برداری، اندازه بافر و مسیرهای ورودی/خروجی را ثبت می‌کند.
- گزینه‌ها و دکمه‌های درخواست Default Dialer از UI برنامه حذف شدند. این نسخه هیچ نقشی را درخواست نمی‌کند و برنامه Phone سامسونگ را تغییر نمی‌دهد.
- منطق موجود SMS، مخاطبین، Pairing و ارتباط BLE داده‌ها عمداً بازنویسی نشده است.

## محدودیت صریح این نسخه
**این نسخه هنوز Audio Bridge واقعی ندارد.** هیچ فریم صوتی Opus از طریق BLE ارسال یا دریافت نمی‌شود و صدای سلولی A54 به iPhone منتقل نمی‌شود.

علت: API عمومی Android برای برنامه عادی اجازه ضبط `VOICE_CALL` / `VOICE_UPLINK` / `VOICE_DOWNLINK` یا تزریق مستقیم به مسیر `TELEPHONY_TX` را نمی‌دهد. مجوز `CAPTURE_AUDIO_OUTPUT` یک مجوز privileged/signature است و این برنامه آن را درخواست نمی‌کند. شواهد iTell از `incall_music_uplink`, `AUDIO_DEVICE_OUT_TELEPHONY_TX` و PCM device نشان‌دهنده مسیر vendor-specific سامسونگ است؛ اما هنوز روش دقیق دسترسی iTell به آن مسیر و شرایط مجوزدهی آن اثبات نشده است.

افزودن ارسال Opus به characteristic فعلی DATA به‌صورت JSON/Base64 نیز در این نسخه انجام نشده؛ صف fragment فعلی با پاسخ برای هر قطعه طراحی شده و بدون آزمون throughput/latency برای صدای real-time مناسب فرض نمی‌شود.

## آزمایش تشخیصی روی A54
1. نسخه Android را نصب کنید و Gateway را اجرا کنید.
2. در برنامه، «اجرای بررسی صوتی» را بزنید.
3. در کامپیوتر اجرا کنید:
   ```powershell
   adb logcat -c
   adb logcat -v time -s SIMBridgeAudio:I
   ```
4. خروجی `AUDIO_DIAG` را ذخیره و برای بررسی بفرستید.
5. برای مشاهده مسیر iOS، یک تماس آزمایشی برقرار کنید و diagnostics را از برنامه کپی کنید؛ خطوط `CALLKIT audio session activated` و `AUDIO_DIAG` را نگه دارید.

## مرحله بعد برای Audio Bridge واقعی
پیش از پیاده‌سازی capture/injection باید روی همان firmware A54 روشن شود که iTell چگونه PCM call path را فعال می‌کند و آیا روش قابل‌استفاده‌ای بدون Root، Wireless Debugging و تغییر Default Dialer وجود دارد. پس از اثبات این نقطه، باید:
1. کانال رسانه‌ای مستقل و کم‌تأخیر BLE با کنترل ازدست‌رفتن/ترتیب فریم طراحی شود؛
2. Opus encoder/decoder سازگار در Android و iOS اضافه شود؛
3. PCM تماس در هر دو جهت به این کدک متصل شود؛
4. تماس واقعی با Wi-Fi خاموش و آزمون latency/jitter/drop انجام شود.

## وضعیت ساخت
این بسته تغییرات سورس است. در محیط تولید فایل، Android Gradle build و Xcode build اجرا نشده‌اند و روی A54/iPhone نیز تست نشده‌اند. نسخه را نباید Audio Bridge آماده یا انتشار عمومی تلقی کرد.
