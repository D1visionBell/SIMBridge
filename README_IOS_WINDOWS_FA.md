# ساخت و نصب SIMBridge روی iPhone با Windows + GitHub Actions + Apple ID رایگان

## مدل کار

- سورس Swift و پروژه Xcode داخل `ios-client/` نگهداری می‌شود.
- GitHub Actions با Runner مک‌اواس دارای Xcode 27 فایل IPA بدون امضا می‌سازد.
- فایل IPA از بخش Actions > اجرای موفق > Artifacts دانلود می‌شود.
- روی Windows با ابزار Sideloadly و Apple ID شخصی، IPA امضا و روی iPhone نصب می‌شود.

این روش برای نصب و آزمایش شخصی است؛ انتشار عمومی در App Store یا TestFlight با Apple ID رایگان ممکن نیست.

## بارگذاری در Repository

فایل `.github/workflows/build-ios-unsigned-ipa.yml` باید در همین مسیر داخل ریشه مخزن GitHub باشد. پوشه `ios-client/` و فایل Scheme مشترک Xcode نیز باید بارگذاری شوند.

پس از Commit و Push، از زبانه Actions گردش‌کار `Build SIMBridge iOS unsigned IPA` را اجرا کنید. اجرای دستی نیز با دکمه Run workflow ممکن است.

Runner با برچسب `xcode-27` اجرا می‌شود و از Xcode 27 و iOS 27 SDK استفاده می‌کند. این workflow هیچ Apple ID، گواهی امضا یا رمز عبوری دریافت نمی‌کند؛ خروجی عمداً unsigned است.

## دانلود IPA

1. وارد Repository شوید.
2. زبانه Actions را باز کنید.
3. اجرای موفق `Build SIMBridge iOS unsigned IPA` را باز کنید.
4. از قسمت Artifacts فایل `SIMBridge-iOS-unsigned-IPA` را دانلود و Extract کنید.
5. فایل `SIMBridge-unsigned.ipa` را استخراج کنید.

## نصب با Apple ID رایگان در Windows

روش پیشنهادی: Sideloadly از وب‌سایت رسمی `https://sideloadly.io/`.

1. Sideloadly را فقط از وب‌سایت رسمی دریافت کنید.
2. طبق راهنمای فعلی Sideloadly، در Windows نسخه وب iTunes و iCloud را نصب کنید؛ نسخه‌های Microsoft Store ممکن است برای شناسایی دستگاه مناسب نباشند.
3. iPhone را با کابل USB وصل کنید و روی گوشی پیام Trust This Computer را تأیید کنید.
4. فایل `SIMBridge-unsigned.ipa` را داخل Sideloadly بکشید.
5. Apple ID خود را فقط داخل برنامه Sideloadly وارد کنید و کد تأیید دومرحله‌ای را در همان برنامه تکمیل کنید.
6. نصب را اجرا کنید.
7. در iPhone اگر لازم شد به Settings > General > VPN & Device Management بروید و Developer App مربوط به حساب خود را Trust کنید.
8. SIMBridge را باز کنید و دسترسی Local Network را در پنجره مجوز iOS Allow کنید.

**امنیت:** Apple ID، رمز عبور، کد 2FA، فایل گواهی یا provisioning profile را در GitHub، مخزن سورس، GitHub Secrets یا گفتگو قرار ندهید. این Workflow نیازی به هیچ‌کدام ندارد.

## محدودیت‌های Apple ID رایگان

- امضای Personal Team معمولاً 7 روز اعتبار دارد؛ پس از انقضا باید برنامه مجدداً امضا و نصب/تازه‌سازی شود.
- اپل برای Personal Team محدودیت تعداد App ID، دستگاه و برنامه هم‌زمان دارد.
- Sideloadly امکان auto-refresh را معرفی می‌کند؛ این قابلیت به اجرای ابزار روی Windows و دسترسی مجدد به دستگاه وابسته است.
- با Apple ID رایگان نمی‌توان این IPA را به‌عنوان برنامه عمومی در App Store یا TestFlight منتشر کرد.
- برای انتشار رسمی عمومی، عضویت Apple Developer Program و فرآیند App Store Connect لازم است.

## نکات شبکه برای اولین اتصال

- اول A54 را به‌عنوان Hotspot روشن کنید.
- iPhone را به همان Hotspot وصل کنید.
- در Android Gateway، IP محلی Wi-Fi/Hotspot و Pairing Token را از خود صفحه برنامه بخوانید.
- IP را به‌صورت دستی در اپ آیفون وارد کنید؛ IP رابط اینترنت موبایل (`rmnet`) را وارد نکنید.
- Port در نسخه فعلی `8765` است.
- خودِ اتصال Wi-Fi به‌تنهایی اتصال WebSocket را برقرار نمی‌کند؛ در iPhone باید Connect را بزنید.
- نسخه فعلی برای تست زنده هنگام باز بودن اپ iPhone طراحی شده است. iOS ممکن است اتصال محلی را در پس‌زمینه متوقف کند.

## وضعیت امنیتی

این MVP از WebSocket محلی بدون TLS استفاده می‌کند. آن را فقط روی Hotspot شخصی و برای تست کنترل‌شده به کار ببرید. قبل از استفاده روزمره یا انتشار عمومی باید WSS/TLS، احراز هویت قوی‌تر و مدیریت امن کلیدها تکمیل شود.
