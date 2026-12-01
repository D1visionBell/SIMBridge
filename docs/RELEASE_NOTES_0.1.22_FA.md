# SIMBridge 0.1.22 — عیب‌یابی CallKit

- نسخه Android به `0.1.22` با `versionCode=20` و نسخه iOS به `0.1.22` با `build=20` افزایش یافت.
- ثبت خطای CallKit هنگام رد کردن تماس ورودی کامل‌تر شد: `NSError.domain`، `code`، `localizedDescription`، `userInfo` و خطای underlying.
- رویدادهای شروع گزارش تماس، رد شدن گزارش به‌علت nil بودن Provider یا وجود تماس قبلی، `providerDidReset` و دریافت actionهای پاسخ/قطع ثبت می‌شوند.
- منطق تماس، BLE، پیامک و مخاطبین عمداً تغییر رفتاری نکرده‌اند؛ این بسته برای جمع‌آوری علت دقیق خطای `com.apple.CallKit.error` است، نه ادعای رفع قطعی آن.
- هیچ تغییری در Default Dialer اندروید درخواست یا اعمال نشده است.
- این سورس در این محیط با Xcode یا دستگاه واقعی build/test نشده است.
