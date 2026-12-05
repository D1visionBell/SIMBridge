# راهنمای افزودن SIMBridge به TestFlight

تاریخ بررسی: 2026-12-05

## پیش‌نیاز مهم

برای توزیع از TestFlight باید عضویت فعال Apple Developer Program داشته باشید. حساب رایگان Apple برای نصب مستقیم روی دستگاه شخصی از Xcode مناسب است، اما به App Store Connect و TestFlight دسترسی توزیع نمی‌دهد. هزینهٔ استاندارد اعلام‌شده توسط Apple برابر 99 دلار آمریکا در سال است و مبلغ محلی ممکن است متفاوت باشد.

منابع رسمی:
- https://developer.apple.com/get-started/
- https://developer.apple.com/help/account/membership/program-enrollment
- https://developer.apple.com/testflight/

## مراحل کلی

1. **عضویت و App Store Connect**
   - در developer.apple.com با Apple Account وارد شوید و Apple Developer Program را فعال کنید.
   - وارد https://appstoreconnect.apple.com شوید.
   - در Apps یک App Record برای SIMBridge بسازید.
   - Bundle ID باید یکتا و دقیقاً با شناسهٔ داخل Archive یکسان باشد. نام، SKU، زبان اصلی و اطلاعات پایه را تکمیل کنید.

2. **تنظیم شناسه و امضا در Xcode**
   - در پروژه iOS، Team مربوط به عضویت پولی را انتخاب کنید.
   - Bundle Identifier اختصاصی SIMBridge را ثبت کنید.
   - برای هر Extension، App Group و Capability موردنیاز، شناسه و provisioning معتبر بسازید.
   - Version و Build Number را تنظیم کنید؛ هر upload جدید باید Build Number بالاتری داشته باشد.
   - Signing و entitlements را پیش از Archive بررسی کنید. IPA unsigned یا IPA ساخته‌شده با Personal Team قابل upload به TestFlight نیست.

3. **Archive و Upload**
   - روی Mac در Xcode دستگاه مقصد را Any iOS Device انتخاب کنید.
   - از Product → Archive یک Archive امضاشده بسازید.
   - در Organizer، Distribute App → App Store Connect → Upload را انتخاب کنید.
   - مراحل validation و upload را کامل کنید. می‌توان از Transporter یا ابزارهای مورد تأیید Apple نیز استفاده کرد.
   - بعد از upload، صبر کنید تا پردازش Apple تمام شود و Build در تب TestFlight ظاهر شود.

4. **Internal Testing**
   - در App Store Connect → Apps → SIMBridge → TestFlight، گروه Internal بسازید.
   - اعضای تیمی که در App Store Connect نقش مجاز دارند اضافه کنید؛ سقف Internal Testing برابر 100 نفر است.
   - Build را به گروه اضافه و بخش What to Test را تکمیل کنید.
   - معمولاً برای تست داخلی، بررسی Beta App Review لازم نیست.

5. **External Testing و لینک عمومی**
   - ابتدا یک گروه Internal بسازید؛ سپس در External Testing گروه جدید ایجاد کنید.
   - Build را به گروه External اضافه کنید و اطلاعات What to Test، ایمیل تماس و اطلاعات بازبینی Beta را کامل کنید.
   - برای اولین Build، Submit for Review را بزنید. پس از تأیید Apple، Start Testing/فعال‌سازی توزیع را انجام دهید.
   - در گروه External، بخش Testers → Create Public Link را انتخاب کنید.
   - Open to Anyone یا Filter by Criteria را برگزینید؛ در صورت نیاز محدودیت تعداد Tester بگذارید.
   - لینک عمومی را کپی و برای تسترها ارسال کنید. لینک عمومی قابل غیرفعال‌کردن است و هر کسی می‌تواند آن را بازنشر کند.
   - سقف تستر خارجی تا 10,000 نفر برای هر برنامه است.

6. **نصب روی iPhone**
   - تستر برنامهٔ TestFlight را از App Store نصب کند.
   - لینک دعوت را روی همان iPhone باز کند، دعوت را بپذیرد و Install را بزند.
   - Buildهای TestFlight حداکثر 90 روز قابل تست‌اند؛ برای ادامه باید Build جدید منتشر شود.

7. **بازخورد و انتشار Build جدید**
   - Crash، Feedback، تعداد نصب و Sessionها را در App Store Connect → TestFlight بررسی کنید.
   - برای هر نسخهٔ جدید Build Number را افزایش دهید، Archive و Upload را تکرار کنید و Build را به گروه‌ها اضافه کنید.

## نکته‌های ویژهٔ SIMBridge

- Workflow فعلی GitHub Actions فقط IPA unsigned آزمایشی می‌سازد؛ این فایل مستقیماً قابل افزودن به TestFlight نیست.
- برای TestFlight باید امضای توزیع App Store با Team و provisioning معتبر تنظیم شود؛ Certificate/Profiles و در صورت CI، App Store Connect API Key باید به‌صورت GitHub Secrets امن نگهداری شوند.
- کلید خصوصی، گواهی، API key، provisioning profile یا رمز Apple را داخل Git مخزن commit نکنید.
- ابتدا یک Build داخلی برای تست روی iPhone خودمان منتشر می‌کنیم؛ پس از تأیید عملکرد، گروه External و لینک عمومی را فعال می‌کنیم.
- تست TestFlight جایگزین تست سخت‌افزاری تماس نیست: باید A54 واقعی، سیم‌کارت، BLE، صدای دوطرفه، تماس قفل صفحه و خاموش بودن Wi-Fi/Wireless Debugging جداگانه بررسی شوند.

## منابع رسمی Apple

- TestFlight overview: https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/
- Upload builds: https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds/
- Add internal testers: https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/
- Invite external testers: https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers/
- Create public invitation link: https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers/#invite-testers-using-a-public-link
- Apple Developer Program: https://developer.apple.com/programs/
