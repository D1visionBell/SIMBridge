# سرویس APNs برای SIMBridge

این سرویس کلید خصوصی APNs را فقط روی سرور نگه می‌دارد. فایل `.p8` را هرگز داخل APK، IPA، مخزن عمومی یا گوشی اندروید قرار ندهید.

## پیش‌نیاز اپل

- عضویت Apple Developer Program و فعال‌کردن Push Notifications برای App ID با شناسه `com.d1visionbell.simbridge`.
- ساخت APNs Auth Key از بخش Certificates, Identifiers & Profiles و نگهداری امن فایل `.p8`.
- فعال‌کردن Push Notifications capability و entitlement `aps-environment` برای اپ iOS.
- نسخه نصب‌شده باید با provisioning profile دارای Push entitlement امضا شود. IPA unsigned فعلی به‌تنهایی این entitlement را فراهم نمی‌کند.

## راه‌اندازی سرویس

نیازمند Node.js 20 یا جدیدتر است؛ وابستگی npm خارجی ندارد.

1. این پوشه را روی یک سرور دارای HTTPS عمومی مستقر کنید (reverse proxy مثل Caddy/Nginx توصیه می‌شود).
2. متغیرهای `.env.example` را در محیط سرور تنظیم کنید. `SIMBRIDGE_API_KEY` را با یک secret تصادفی قوی جایگزین کنید.
3. فایل `.p8` را خارج از پوشه پروژه و با دسترسی محدود قرار دهید.
4. اجرا: `node server.mjs`
5. سلامت: `GET /health`
6. آدرس پایه سرویس و همان API key را در تنظیمات APNs برنامه Android وارد کنید.

`APNS_ENVIRONMENT=sandbox` برای نصب توسعه‌ای و `production` برای نسخه توزیعی است؛ باید با entitlement امضای برنامه تطابق داشته باشد. تنظیم فعلی Release در پروژه برای نصب توسعه‌ای روی گوشی، `development` است. برای انتشار production باید entitlement و متغیر سرویس را هماهنگ به `production` تغییر دهید.

## جریان کار

- iOS پس از اجازه اعلان و ثبت موفق APNs، device token را دریافت می‌کند.
- پس از اتصال WebSocket و AUTH، iOS token را با پیام `APNS_REGISTER` به Gateway اندروید می‌فرستد.
- هنگام SMS ورودی، Android Gateway فقط یک اعلان عمومی (بدون متن پیامک) را به این سرویس می‌فرستد.
- این سرویس اعلان را با HTTP/2 به APNs ارسال می‌کند.

## API

`POST /v1/notify` با `Authorization: Bearer <SIMBRIDGE_API_KEY>` و JSON:

```json
{"deviceToken":"<hex-token>","title":"پیامک جدید","body":"پیامک جدید از +..."}
```

این MVP token را در حافظه دائمی ذخیره نمی‌کند؛ Android در هر اعلان token را می‌فرستد. قبل از استفاده عمومی، محدودسازی نرخ، TLS اجباری، لاگ‌زدایی، مدیریت چند دستگاه و ذخیره‌سازی امن اضافه کنید.
