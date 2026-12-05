# ماتریس معماری SIMBridge: EZcall، Tether و iTell

## ترتیب اولویت منابع

1. **EZcall: پایهٔ اصلی** برای Android، iOS، BLE، QR pairing، SMS، مخاطبان، CallKit و مسیر صوتی.
2. **Tether: منبع مکمل** فقط برای قابلیت‌هایی که در EZcall وجود ندارند یا پیاده‌سازی EZcall برای نیاز SIMBridge مناسب نیست؛ به‌ویژه الگوی Call Companion غیر UI، مدیریت helper و تجربهٔ provisioning.
3. **iTell: معیار رفتاری و کیفیت** برای راه‌اندازی یک‌باره، کارکرد روزمرهٔ Bluetooth-only، کیفیت مکالمه، بازیابی اتصال و تجربهٔ کاربری. هیچ کد اختصاصی iTell بدون بررسی مجوز و سازگاری کپی نمی‌شود.

## ماتریس قابلیت‌ها

| قابلیت | وضعیت EZcall پایه | نقش Tether | معیار iTell / تصمیم SIMBridge |
|---|---|---|---|
| BLE و QR pairing | موجود | الگوی مکمل در صورت نیاز | Pairing ساده و پایدار |
| SMS و مخاطبان | موجود | فقط رفع شکاف‌های مشخص | بدون اختلال در همگام‌سازی |
| رابط بومی iOS | موجود | الگوی تکمیلی | تجربهٔ یکپارچه |
| CallKit | موجود | الگوی تکمیلی | پاسخ، رد و قطع قابل‌اعتماد |
| تماس صوتی Opus | موجود؛ 48 kHz، mono، 20 ms | helper/lifecycle مکمل | A/B واقعی با iTell |
| LAN/UDP audio | در EZcall اختیاری | استفاده نمی‌شود | مسیر تماس فقط BLE |
| Android default dialer | در نسخهٔ پایهٔ EZcall وجود دارد | الگوی non-UI Call Companion | Samsung Phone باید پیش‌فرض بماند |
| Call Companion غیر UI | نیازمند overlay | منبع فنی اصلی برای الگوی غیر UI | بدون جایگزینی رابط Phone |
| ADB provisioning | موجود | lifecycle و مدیریت helper مکمل | Wireless Debugging یک‌بار؛ روزمره بدون Wi-Fi |
| بازیابی پس از Telecom restart | نیازمند تکمیل | lifecycle/watchdog مکمل | اتصال و تماس بدون دخالت کاربر |
| Widgets و AutoFill | در نسخهٔ پایه موجود | خارج از نیاز فعلی | حذف از IPA برای ساده‌سازی امضای رایگان |
| TestFlight | مسیر انتشار انتخاب‌شده نیست | — | IPA برای Sideloadly |
| CarPlay | باید روی دستگاه سنجیده شود | — | تست واقعی، نه صرفاً فرض از CallKit |

## تصمیم‌های قطعی محصول

- نام محصول SIMBridge باقی می‌ماند؛ EZcall فقط پایهٔ فنی است.
- Samsung Phone پیش‌فرض می‌ماند؛ SIMBridge نقش Dialer نمی‌گیرد.
- یک‌بار Wireless Debugging برای Provisioning اولیه قابل قبول است.
- بعد از Provisioning، هدف استفادهٔ روزمره فقط BLE است؛ Wi-Fi و Wireless Debugging نباید پیش‌نیاز تماس باشند.
- مسیر LAN audio در هر دو سمت غیرفعال است.
- ADB recovery اختیاری و پیش‌فرض خاموش است؛ فعال‌سازی آن باید هشدار امنیتی واضح داشته باشد.
- TestFlight حذف شده؛ IPA unsigned برای Sideloadly ساخته می‌شود.
- iTell معیار مقایسهٔ کیفیت و رفتار است، نه منبع کپی کورکورانه.

## وضعیت صوت

EZcall در هر دو سمت Opus تک‌کاناله با نرخ 48 kHz، فریم 20 ms و سقف 56 kbps دارد. در لاگ‌های قبلی iTell نرخ PCM ورودی 16 kHz مشاهده شده، اما این عدد به‌تنهایی تنظیم نهایی Opus را مشخص نمی‌کند. بنابراین پروفایل EZcall فعلاً حفظ می‌شود و پس از تست یکسان روی A54 و iPhone با iTell مقایسه خواهد شد.

## مواردی که هنوز اثبات نشده‌اند

- کارکرد واقعی ADB recovery روی firmware دقیق Samsung A54، خصوصاً بعد از reboot
- دوام Call Companion allowlist پس از restart سرویس Telecom
- صدای دوطرفهٔ BLE در تماس واقعی سیم‌کارتی با Wi-Fi خاموش
- برابری یا برتری کیفیت صوت نسبت به iTell
- سازگاری Bluetooth route و CarPlay
- امضای IPA با Apple Personal Team و نصب پایدار با Sideloadly

هیچ‌یک از این موارد تا تست واقعی نباید «تکمیل‌شده» اعلام شود.
