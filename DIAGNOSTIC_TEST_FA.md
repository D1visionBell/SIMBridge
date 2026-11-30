# بسته تشخیصی SIMBridge 0.1.5

این نسخه برای تشخیص خطای `Send failed: cancelled` است؛ هنوز علت خطا را از پیش فرض نمی‌گیرد.

## تغییرات
- در iOS رویدادهای CONNECT، RECEIVE، PAIRING_REQUIRED، AUTH، نتیجه ارسال، خطای NSError و کد/دلیل بسته‌شدن WebSocket ثبت می‌شود.
- در صفحه برنامه بخش `Connection diagnostics` اضافه شده است. دکمه `Copy diagnostics` همه رویدادها را کپی می‌کند.
- شناسه اتصال مانع اثرگذاری callbackهای اتصال قدیمی روی اتصال جدید می‌شود.
- در Android لاگ‌های WS_OPEN، WS_RECEIVED، AUTH_CHECK، AUTH_ACCEPTED، AUTH_REJECTED و WS_CLOSED اضافه شده است. خود Pairing Token هرگز در لاگ نوشته نمی‌شود.
- نسخه iOS به 0.1.5 (Build 5) و نسخه Android به 0.1.5-diagnostic (versionCode 5) افزایش یافته است.

## روش آزمایش
1. سورس کامل این بسته را در مخزن GitHub جایگزین نسخه قبلی کنید و Push کنید.
2. از Actions هر دو workflow ساخت iOS و Android را اجرا کنید.
3. APK جدید Android را نصب کنید؛ سپس Gateway را باز و سرویس را Start کنید.
4. IPA جدید را با Sideloadly امضا و نصب کنید.
5. iPhone را به Hotspot گوشی Android متصل کنید. داخل SIMBridge همان IP محلی Hotspot و Pairing Token را وارد و Connect را بزنید.
6. اگر وصل نشد، از بخش `Connection diagnostics` گزینه `Copy diagnostics` را بزنید و متن را ارسال کنید.
7. هم‌زمان در PowerShell ویندوز این دستور را اجرا کنید تا لاگ سمت Android ثبت شود:

```powershell
adb logcat -c
adb logcat -v time -s SIMBridgeGateway SIMBridgeWebSocket
```

پس از یک بار زدن Connect، خروجی PowerShell را هم ارسال کنید.

## تفسیر اولیه
- اگر Android هیچ `WS_OPEN` ثبت نکند، اتصال WebSocket به سرور نرسیده است.
- اگر `WS_OPEN` و `WS_SENT type=PAIRING_REQUIRED` ثبت شود ولی iOS پیام `PAIRING_REQUIRED` را نبیند، باید مسیر دریافت/Handshake سمت iOS بررسی شود.
- اگر `AUTH_CHECK matched=false` باشد، Token واردشده با Token سرور یکی نیست.
- اگر `AUTH_ACCEPTED` ثبت شود اما iOS `AUTH_OK` نگیرد، پاسخ سرور یا دریافت آن باید بررسی شود.
- اگر `AUTH_ACCEPTED` ثبت نشود و `WS_CLOSED code=1008` دیده شود، سرور اتصال را در مرحله احراز هویت رد کرده است.

این سورس در محیط فعلی از نظر ساخت Xcode/Android قابل Build واقعی نیست؛ باید نتیجه دو workflow در GitHub Actions موفق باشد. هیچ تغییری در پورت، IP یا پروتکل پیام‌ها انجام نشده است.

## تست کنترل تماس 0.1.20

1. APK و IPA نسخه 0.1.20 را نصب کنید.
2. روی A54 در برنامه SIMBridge گزینه «فعال‌سازی SIMBridge به‌عنوان برنامه پیش‌فرض تماس» را بزنید و درخواست Android را تأیید کنید.
3. Gateway و BLE Pairing را شروع کنید و مطمئن شوید کانال امن BLE آماده است.
4. از گوشی سوم به سیم‌کارت A54 تماس بگیرید؛ صفحه تماس CallKit باید روی آیفون نمایش داده شود.
5. از آیفون پاسخ دهید؛ انتظار می‌رود در Android لاگ `CALL_CONTROL action=ANSWER success=true` و در iOS نتیجه `CALL_CONTROL_RESULT` دیده شود. سپس `CALL_STATE_CHANGED state=OFFHOOK` باید برسد.
6. تماس را با دکمه قطع در آیفون خاتمه دهید؛ انتظار می‌رود فرمان `HANGUP` پذیرفته و وضعیت `IDLE` دریافت شود.
7. یک تماس جداگانه بگیرید و این بار با دکمه رد تماس آن را رد کنید؛ انتظار می‌رود فرمان `DECLINE` و سپس `IDLE` ثبت شود.
8. پیامک و همگام‌سازی مخاطبین را دوباره آزمایش کنید.
9. برای بازگرداندن Phone سامسونگ، دکمه تنظیمات Default Apps را بزنید و Phone سامسونگ را در بخش Phone app انتخاب کنید.

### خطاهای متداول

- `DEFAULT_DIALER_REQUIRED`: SIMBridge هنوز برنامه پیش‌فرض تماس نیست.
- `IN_CALL_SERVICE_NOT_READY`: Telecom هنوز InCallService را متصل نکرده؛ تماس جدید را پس از فعال‌سازی نقش آزمایش کنید.
- `NO_MATCHING_CALL`: هنگام دریافت فرمان، تماس ورودی/فعال متناظر در Telecom وجود نداشته است.

**محدودیت صدا:** موفقیت پاسخ/قطع تماس به معنی انتقال صدای مکالمه به آیفون نیست. در 0.1.20 فقط کنترل سیگنالینگ تماس انجام می‌شود.
