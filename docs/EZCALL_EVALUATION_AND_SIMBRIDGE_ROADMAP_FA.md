# ارزیابی EZcall و نقشهٔ راه تکمیل SIMBridge

تاریخ ثبت: 2026-12-05

## تصمیم معماری

EZcall از نظر بلوغ محصول، مستندسازی، پوشش قابلیت‌ها و آزمون‌ها از شاخهٔ آزمایشی فعلی SIMBridge/Tether جلوتر است. پیشنهاد: EZcall مرجع فنی و رفتاری باشد، اما محصول نهایی در مخزن SIMBridge و با هویت، رابط کاربری، سیاست امنیتی و محدودیت‌های خودمان توسعه یابد؛ نه اینکه صرفاً نام برنامه عوض شود یا کل مخزن کورکورانه جایگزین شود.

سورس ZIP ارسالی EZcall تحت MIT معرفی شده است. در صورت انتقال مستقیم هر قطعه کد، اعلان حق‌نشر و مجوز MIT باید حفظ و در THIRD_PARTY/NOTICE ثبت شود. مسیر ترجیحی، پیاده‌سازی مستقل بر اساس رفتار مستند و پروتکل‌های عمومی است. کد، باینری، کلید یا اسرار اختصاصی iTell نباید کپی شوند.

## الزام‌های قطعی SIMBridge

- سیم‌کارت در Samsung A54 باقی می‌ماند و iPhone رابط اصلی است.
- هرگز Default Dialer اندروید درخواست یا تغییر داده نشود؛ Samsung Phone مالک رابط تماس سیستم بماند.
- استفادهٔ روزمره فقط BLE باشد؛ Wi-Fi مسیر انتقال تماس، SMS یا مخاطب نباشد.
- درخواست Wireless Debugging فقط یک‌بار در مرحلهٔ Provisioning اولیه مجاز است؛ پس از اتمام راه‌اندازی، استفادهٔ روزمره باید با Wi-Fi و Wireless Debugging خاموش ممکن باشد. این رفتار باید روی A54 عملاً اثبات شود.
- Root و گزینهٔ Apps and ADB لازم نباشد.
- صدای واقعی تماس در هر دو جهت الزامی است؛ نمایش CallKit یا موفقیت فرمان Answer کافی نیست.
- SMS، مخاطبان، تماس ورودی/خروجی، پاسخ/رد/قطع تماس، رمزنگاری، بازیابی اتصال و در صورت امکان CarPlay حفظ شوند.
- دستگاه مرجع: Samsung A54 SM-A546E/DS با Android 17 و iPhone با iOS 27.2.1؛ بررسی A53/Android 16 پس از تثبیت A54.

## یافته‌های ZIP ارسالی EZcall

### نقاط قوت قابل اقتباس

1. پروتکل BLE v1 مستند با UUIDهای مجزای کنترل و صوت، framing، قطعه‌بندی ATT، احراز هویت ECDH P-256، HKDF-SHA256، AES-256-GCM، شمارندهٔ ضدبازپخش و چرخش کلید.
2. کانال صوتی Audio RX/TX جدا از کانال فرمان و همگام‌سازی است.
3. پوشش محصول شامل Android Sender، Android Receiver و iOS؛ QR pairing، چند گیرنده، CallKit، SMS، مخاطب، وضعیت اتصال و تست صوت.
4. همگام‌سازی مجدد، وضعیت ارسال SMS، خطای ارسال، بازیابی تماس و داده‌های محلی در راهنمای iOS شرح داده شده‌اند.
5. بردار تست مشترک Kotlin/Swift، تست‌های Android و UI testهای iOS، بررسی‌های Swift و مستندات امنیتی/پروتکل دارد.
6. راهنمای ساخت IPA، نسخهٔ TestFlight و گردش انتشار دارد.

### موارد ناسازگار با SIMBridge

- Manifest نسخهٔ ارسالی EZcall دارای Activity با فیلتر ACTION_DIAL و InCallService با IN_CALL_SERVICE_UI=true است. این رفتار با الزام SIMBridge برای باقی‌ماندن Samsung Phone به‌عنوان Dialer و UI تماس در تضاد است. در SIMBridge فقط Companion غیر UI قابل بررسی است؛ هیچ ACTION_DIAL یا ROLE_DIALER نباید وارد محصول شود.
- راهنمای EZcall برای راه‌اندازی صدای تماس Wireless debugging را ذکر می‌کند. سورس آن مسیرهای Local ADB، مجوز USB و Shizuku نیز دارد؛ بنابراین EZcall اثبات نمی‌کند که نیاز به ADB پس از راه‌اندازی یک‌باره حل شده است.
- مسیر صدای EZcall به Setup و سخت‌افزار وابسته است؛ نباید ادعای سازگاری عمومی از آن برداشت کرد.
- معماری دو اپلیکیشن Sender/Receiver در Android الزاماً برای SIMBridge که Android Sender و iPhone Client می‌خواهد مناسب نیست.

## نقشهٔ راه پیاده‌سازی در SIMBridge

### 0 — تثبیت مبنا و ثبت شواهد
- شاخهٔ مهاجرت فعلی و Tether v1.3.3 به‌عنوان baseline آزمایشی نگهداری شود؛ main دست‌نخورده بماند.
- هر تغییر با SHA، نتیجهٔ CI، artifact و وضعیت تست دستگاه ثبت شود.
- ZIP ارسالی EZcall منبع مقایسه است و جایگزین مخزن SIMBridge نیست.

### 1 — BLE و پروتکل
- پروتکل SIMBridge و EZcall از نظر framing، MTU، fragmentation، backpressure، reconnect، key rotation و امنیت مقایسه شوند.
- کانال کنترل و صوت جدا باشند.
- رمزنگاری استاندارد و بردار تست مشترک Android/iOS استفاده شود؛ رمزنگاری دست‌ساز ممنوع.
- سازگاری نسخه‌ای و مهاجرت pairingهای قبلی بدون شکستن SMS/Contacts طراحی شود.
- پیش از جایگزینی پروتکل، تست interoperability و قطع/وصل طولانی اجرا شود.

### 2 — تماس بدون Default Dialer
- الگوی Android Call Companion غیر UI بررسی‌شده در iTell/Tether استفاده شود.
- CALL_COMPANION_APP و InCallService بدون IN_CALL_SERVICE_UI؛ نبود ACTION_DIAL و عدم درخواست ROLE_DIALER در تست Manifest اجباری باشد.
- AppOp و Telecom allowlist فعلی آزمایشی‌اند؛ فرمان Telecom مخفی و غیر API پایدار است و باید روی A54 آزموده شود.
- بازیابی ثبت Companion پس از Restart سرویس Telecom/گوشی هنوز حل نشده است.
- Samsung Phone باید قبل/بعد Setup و هنگام تماس Default Dialer باقی بماند.

### 3 — Shell helper و Provisioning
- در شاخهٔ فعلی Tether helper به‌صورت app_process با نام SIMBridge و token محیطی راه‌اندازی شده؛ این تغییر به‌تنهایی چرخهٔ عمر adbd را حل نمی‌کند.
- Shell Binder Provider و AIDL مستقل برای مدیریت lifecycle، health و attach در طرح ثبت شده‌اند؛ هنوز کامل پیاده‌سازی نشده‌اند.
- درخواست یک‌بارهٔ Wireless Debugging در EZcall قابل قبول است و نیازی به حذف آن از SIMBridge نداریم؛ معیار، عدم نیاز به روشن‌ماندن آن پس از Provisioning است. سورس EZcall مسیرهای Local ADB/USB/Shizuku نیز دارد؛ lifecycle دستیار صوتی پس از پایان Provisioning باید روی A54 تست شود.
- recovery مانند فعال‌سازی TCP 5555 باید پیش‌فرض خاموش، opt-in، قابل لغو و با بررسی سطح دسترسی شبکه باشد. بازکردن پورت ناامن ممنوع.
- تست‌های مستقل: خاموشی Wireless Debugging، خاموشی Developer Options، Wi-Fi off/on، force-stop، مرگ process، reboot، قطع USB و بازیابی بدون Wi-Fi.

### 4 — صدای دوطرفه و کیفیت
- iTell روی A54 معیار کیفی است. لاگ ذخیره‌شده VOICE_DOWNLINK در 16 kHz mono و AudioTrack با CALL_ASSISTANT/FLAG_CALL_REDIRECTION را نشان می‌دهد؛ این مقادیر باید دوباره روی دستگاه اندازه‌گیری شوند و hard-code نشوند.
- Patch فعلی VOICE_DOWNLINK را برای Samsung در اولویت گذاشته و AudioTrack سازگار با CALL_ASSISTANT را به‌صورت guarded experiment اضافه کرده؛ برابری کیفیت هنوز اثبات نشده است.
- MODE_CALL_REDIRECT روی Samsung فعلاً پیش‌فرض فعال نیست، چون خطر قطع downlink دارد.
- MediaCodec Opus و Concentus با sample rate، bitrate و frame duration یکسان A/B شوند.
- معیارها: کیفیت شنیداری هر دو جهت، تأخیر، jitter، underrun، frame loss، echo، clipping، مصرف CPU/باتری/دما و پایداری تماس.
- CarPlay و اتصال صوتی خودرو هنوز تست نشده‌اند.

### 5 — iOS و IPA برای Sideloadly
- رابط بومی SwiftUI و CallKit حفظ شوند؛ BLE background restoration و reconnect با تست واقعی بررسی شوند.
- TestFlight از برنامهٔ تحویل SIMBridge حذف شده است؛ کاربر از حساب رایگان Apple استفاده می‌کند و خروجی تحویل باید IPA قابل امضا/نصب با Sideloadly باشد.
- GitHub Actions نسخهٔ Release را بدون امضای نهایی Apple تولید و بسته‌بندی می‌کند؛ سپس Sideloadly روی Windows با Apple ID کاربر آن را امضا و روی iPhone نصب می‌کند. در صورت نیاز به provisioning مخصوص دستگاه/حساب، Sideloadly آن را در مرحلهٔ نصب مدیریت می‌کند.
- خروجی CI باید نام‌گذاری نسخه‌دار، دارای Bundle ID ثابت SIMBridge و همراه با APK اندروید باشد. محدودیت‌های Apple Personal Team از جمله انقضای امضا و نیاز به Refresh باید در راهنمای نصب توضیح داده شود.
- TestFlight نیازمند عضویت پولی Apple Developer Program است؛ حساب رایگان فقط نصب مستقیم روی دستگاه شخصی با محدودیت provisioning را می‌دهد.
- metadata، export compliance، privacy و راهنمای تست پیش از تست بیرونی کامل شوند.

### 6 — پذیرش انتشار
- CI سبز Android و iOS، تست واحد و static checks.
- تست واقعی A54/iPhone: pairing، SMS، contacts، تماس ورودی/خروجی، answer/reject/end، صدای واقعی دوطرفه، Wi-Fi خاموش، Wireless Debugging خاموش، reboot و recovery.
- Samsung Phone در تمام مدت Default Dialer باقی بماند.
- پس از قبولی، IPA مخصوص Sideloadly برای iPhone و APK امضاشده برای A54 تولید شود.
- artifact آزمایشی یا unsigned نسخهٔ نهایی معرفی نشود.

## سابقهٔ کار SIMBridge تا 2026-12-05

### شاخه و پایه
- مخزن: D1visionBell/SIMBridge
- شاخه: simbridge/tether-1.3.3-migration
- upstream: Tether v1.3.3 به‌صورت submodule pin شده؛ main دست‌نخورده است.
- PR شمارهٔ 1 برای بررسی مهاجرت باز است.
- آخرین SHA مشاهده‌شده: dc934c76109d51f9ab2c65d199a9d5a8c5b93fc1 (2026-12-04).

### تغییرات ثبت‌شده در Git
- baseline build و workflow برای Android و iOS اضافه شد.
- overlay مستقل برای هویت SIMBridge در iOS و Android ایجاد شد.
- آزمایش Call Companion بدون Default Dialer اضافه شد؛ CALL_COMPANION_APP باقی می‌ماند و MANAGE_ONGOING_CALLS فقط AppOp است، نه permission در Manifest.
- مسیر Dialer/Tether UI و intentهای مرتبط در patch آزمایشی حذف شده‌اند؛ Samsung Phone باید UI اصلی بماند.
- Helper صوتی shell با app_process و token از environment به‌جای command line تنظیم شده است.
- بررسی iTell 1.7.52 و مقایسهٔ صوت/Companion در مستندات مستقل ثبت شده‌اند.
- طرح Shell Binder Provider، AIDL، recovery و audio quality parity ثبت شده؛ این قسمت‌ها هنوز کامل نیستند.

### آخرین CI مشاهده‌شده
Run [47402107776](https://github.com/D1visionBell/SIMBridge/actions/runs/47402107776):
- iOS baseline unsigned IPA: موفق
- Android baseline build و tests: موفق
- iOS CallKit/BLE experiment IPA: موفق
- Android Call Companion experiment: ناموفق

علت خطای Android Companion در commit بالا: Screen.kt به شناسه‌های disableTcpKeep، adb_tcp_disabled و adb_tcp_disable_failed ارجاع می‌دهد که در patch آن build موجود نیستند. این خطای compile باید قبل از artifact بعدی اصلاح شود. این run APK جدید Companion تولید نکرد.

### وضعیت واقعی
این شاخه هنوز نسخهٔ نهایی قابل تست دو گوشی نیست. CI سبز کامل نیست، Shell Binder lifecycle و recovery حل نشده و تماس صوتی دوطرفه بدون Wi-Fi/ADB دائمی روی A54 اثبات نشده است. APK/IPAهای قبلی فقط experiment یا unsigned baseline هستند.

## تصمیمات تکمیلی کاربر در 2026-12-05

- Wireless Debugging یک‌بار در Provisioning اولیه مجاز است؛ الزام روشن‌ماندن آن یا نیاز به Wi-Fi در استفادهٔ روزمره مردود است.
- TestFlight به دلیل نداشتن عضویت پولی Apple Developer از مسیر انتشار حذف شد؛ خروجی نهایی iOS باید IPA قابل نصب با Sideloadly باشد.

## فایل‌های EZcall بررسی‌شده
README.fa.md، README.md، AGENTS.md، THIRD_PARTY.md، AndroidManifest.xml، CallAudioServer.kt، ShizukuAudioLauncher.kt، LocalAdb.kt، UsbAudioAuthorization.kt، ios/README.md، CallAudio.swift، RelayWire.swift، docs/protocol-v1.md، docs/security.md و tests/protocol-v1.json.

این سند تحلیل سورس و نقشهٔ راه است، نه ادعای تکمیل پیاده‌سازی یا تست روی گوشی.


---

## تصمیم معماری جدید — ۵ دسامبر ۲۰۲۶

با تصمیم کاربر، پایهٔ اصلی توسعه از Tether به **EZcall** تغییر کرد:

- سورس EZcall به‌صورت submodule در `upstream/ezcall` و روی Commit ثابت‌شده نگهداری می‌شود.
- Tether حذف نمی‌شود؛ فقط منبع مکمل برای قابلیت‌های غایب یا ضعیف‌تر EZcall خواهد بود.
- iTell معیار مقایسهٔ کیفیت و رفتار محصول است، نه پایهٔ کپی‌برداری.
- Wireless Debugging برای Provisioning اولیه مجاز است؛ ارتباط روزمرهٔ دو گوشی باید BLE باشد.
- تغییر Default Dialer اندروید ممنوع است. مسیر Dialer UI و درخواست ROLE_DIALER در EZcall باید با Call Companion غیر UI جایگزین شود.
- TestFlight از مسیر تحویل حذف است؛ خروجی iOS باید IPA قابل نصب با Sideloadly باشد.

سورس EZcall در Commit پین‌شده، Opus تک‌کانالهٔ 48 kHz با فریم‌های 20 ms، پروتکل رمزنگاری‌شدهٔ BLE، QR pairing، SMS، مخاطبان، مدیریت SIM و CallKit را مستند می‌کند. مستند خود EZcall می‌گوید پس از Restart اندروید، برای راه‌اندازی دوبارهٔ صوت باید Wireless Debugging فعال و Audio دوباره شروع شود؛ این محدودیت تا زمان تست واقعی A54 نباید پنهان یا به‌عنوان «کاملاً یک‌بار برای همیشه» توصیف شود.

جزئیات منبع و قیود تطبیق در [UPSTREAM_EZCALL.md](../UPSTREAM_EZCALL.md) ثبت شده است.
