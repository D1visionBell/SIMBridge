# طرح کانال صوتی SIMBridge — پیش‌نویس فنی

## اصل طراحی
رسانه صوتی نباید به پیام‌های JSON مربوط به SMS/مخاطبین/فرمان تماس تزریق شود. یک کانال مستقل لازم است تا صف‌های کنترلی و صوتی یکدیگر را مسدود نکنند.

## پروفایل هدف اولیه
- Codec: Opus
- نرخ نمونه‌برداری PCM: 48 kHz mono (مشاهده‌شده در decoder آزمایش iTell؛ هنوز الزام نهایی SIMBridge نیست)
- هدف اولیه packetization: 20 ms/frame، قابل تنظیم پس از اندازه‌گیری
- دو جریان منطقی: `ANDROID_TO_IOS` و `IOS_TO_ANDROID`
- media frames: timestamp افزایشی، sequence مستقل هر جهت، flags و payload رمز‌شده
- jitter buffer محدود و drop کردن فریم‌های دیررس؛ عدم انباشته‌کردن تأخیر
- احراز هویت با کلیدهای مشتق‌شده از pairing فعلی؛ nonce/sequence مستقل برای هر جهت
- توقف فوری capture/playback هنگام پایان تماس، قطع BLE یا deactivation شدن CallKit

## چرا این پروتکل هنوز کد نشده؟
GATT فعلی یک characteristic داده با پیام‌های AES-GCM و fragmentation ترتیبی دارد. پیاده‌سازی فعلی برای پیام‌های معمولی است و برای stream پیوسته، latency و backpressure آن اندازه‌گیری نشده است. ارسال audio روی همین مسیر قبل از تست throughput ممکن است پیامک/فرمان‌ها را هم گرسنه کند. characteristic جداگانه، MTU واقعی، نرخ notification/write و زمان‌بندی باید با trace واقعی اندازه‌گیری شوند.

## مرز پلتفرم Android
ساخت MediaCodec Opus encoder/decoder به‌تنهایی دسترسی به صدای تماس را ایجاد نمی‌کند. برنامه عادی نمی‌تواند روی همه دستگاه‌ها صدای سلولی را capture کند یا PCM را مستقیماً به مسیر uplink تماس تزریق کند. مسیر مشاهده‌شده در A54/iTell ظاهراً vendor-specific است؛ قبل از کدنویسی باید دسترسی، SELinux، مجوز و lifecycle آن روی firmware مورد آزمایش اثبات شود. هیچ راهکار Root/ADB/Default Dialer در این طرح مفروض نیست.

## وضعیت
این سند طرح است، نه پیاده‌سازی اجرایی. تا وقتی PCM واقعی تماس از/به A54 قابل دسترس نباشد، ادعای Audio Bridge دوطرفه معتبر نیست.
