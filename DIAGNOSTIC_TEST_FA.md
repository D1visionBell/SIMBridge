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
