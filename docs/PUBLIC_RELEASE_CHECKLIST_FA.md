# چک‌لیست انتشار عمومی و حریم خصوصی

## Google Play

- [ ] تعیین use case در Play Console: connected-device companion / cross-device sync
- [ ] ارسال Permissions Declaration برای `RECEIVE_SMS` و `SEND_SMS` و هر مجوز حساس اضافه‌شده
- [ ] دریافت تأیید کتبی Play پیش از اتکای نسخه عمومی به این مجوزها
- [ ] پرهیز از `READ_SMS`, `WRITE_SMS`, `READ_CALL_LOG` تا وقتی واقعاً لازم و تأیید نشده‌اند
- [ ] disclosure برجسته قبل از permission prompt: متن پیامک و فرستنده برای نمایش روی آیفون به دستگاه جفت‌شده منتقل می‌شود
- [ ] consent صریح، قابل لغو، و صفحه Disconnect / Delete local data
- [ ] Privacy Policy عمومی و Data Safety درست
- [ ] target API 36+
- [ ] تکمیل اعلام Foreground Service Type `remoteMessaging`
- [ ] عدم استفاده تبلیغاتی یا تحلیلی از SMS، شماره تلفن و محتوای تماس

## App Store

- [ ] توضیح روشن عملکرد companion و اینکه SMSها در SIMBridge نمایش داده می‌شوند، نه Messages
- [ ] Local Network purpose string
- [ ] توضیح دقیق جمع‌آوری/ذخیره/انتقال داده و رضایت کاربر
- [ ] APNs فقط برای اعلان‌های مرتبط، با رعایت قوانین Apple
- [ ] PushKit فقط برای تماس VoIP واقعی و مطابق دستورالعمل Apple؛ نه برای پیامک
- [ ] تست TestFlight روی iOS 27 و نسخه‌های هدف

## امنیت الزامی پیش از انتشار

- [ ] WSS / TLS 1.3
- [ ] احراز هویت مقاوم و Pairing با کلید عمومی/گواهی pin شده، نه توکن ثابت
- [ ] رمزنگاری end-to-end پیام‌ها
- [ ] مدیریت لغو جفت‌سازی و چرخش کلیدها
- [ ] rate limiting، anti-replay، sequence number و idempotency
- [ ] پاک‌سازی امن logها و عدم log کردن SMS body/phone number
- [ ] رمزنگاری دیتابیس iOS و Android و سیاست retention مشخص
- [ ] تست نفوذ و بازبینی threat model

## تست دستگاه واقعی

- [ ] Galaxy A53، دو SIM فیزیکی و SMS دوطرفه
- [ ] Galaxy A54، دو SIM فیزیکی و SMS دوطرفه
- [ ] هر دو اسلات با اپراتورهای مختلف
- [ ] تأیید اینکه SMS_RECEIVED روی هر Firmware شناسه/اسلات SIM را در extras می‌فرستد؛ در غیر این صورت تصمیم درباره Default SMS Handler و تعهدات رابط کاربری آن
- [ ] پیامک multipart / Unicode فارسی / عربی / emoji
- [ ] پیامک طولانی و محدودیت کاراکتر
- [ ] پیامک بدون فرستنده معتبر / شماره کوتاه
- [ ] عدم شبکه، SIM غیرفعال، تعویض SIM و reboot
- [ ] خاموش/روشن‌کردن Hotspot و reconnect
- [ ] Doze / battery optimization / screen-off
- [ ] آیفون foreground/background/locked
- [ ] duplicate delivery و retry
- [ ] ارسال همزمان از دو SIM


## تأیید سازگاری A53 و A54

- [ ] نصب همان APK روی Galaxy A53 `SM-A536E/DS`, Android 16 / API 36
- [ ] نصب همان APK روی Galaxy A54 `SM-A546E/DS`, Android 17 / API 37
- [ ] تست SIM 1 و SIM 2 روی هر دو گوشی با اپراتور واقعی
- [ ] تست SMS_RECEIVED و تشخیص SIM ID بدون حدس‌زدن
- [ ] تست ارسال با هر دو Subscription ID
- [ ] تست اتصال Hotspot و اتصال مجدد
- [ ] تست صفحه خاموش، Doze، reboot و محدودیت باتری
- [ ] تست وضعیت تماس برای هر اشتراک
- [ ] بررسی Permission Declaration مربوط به Cross-device SMS/Call Sync در Play Console؛ تأیید را قطعی فرض نکنید
- [ ] بررسی امنیتی WSS/TLS، نگهداری token و حفاظت داده پیش از انتشار
