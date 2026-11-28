# گزارش بررسی APK رسمی iTell و مرحله تشخیص سازگاری SIMBridge

**تاریخ بررسی:** ۲۸ نوامبر ۲۰۲۶  
**APK بررسی‌شده:** `itell-1.6-49.apk`  
**SHA-256:** `aab15e238a168607eccf05547e88aee69d91ddb71283c9fb3dd3112c55e86a03`

## ۱. محدوده و میزان قطعیت

این بررسی روی APK رسمی ارائه‌شده، رشته‌ها و ارجاع‌های DEX، کتابخانه‌های native و لاگ واقعی دو تماس انجام شده است. به‌علت در دسترس نبودن سورس اصلی و ابزار decompiler کامل در محیط ساخت، این گزارش ادعای بازیابی کامل سورس Kotlin/Java ندارد. مواردی که فقط از رشته‌ها استنباط شده‌اند با عنوان «نشانه» یا «استنباط» آمده‌اند.

**خود APK تجاری iTell در این بسته دست‌کاری نشده است.** این پروژه سورس مستقل SIMBridge را تغییر می‌دهد. سرویس تشخیصی جدید فقط UUIDهای مشاهده‌شده را منتشر می‌کند و احراز هویت، کلیدها، گواهی یا لایسنس iTell را جعل یا دور نمی‌زند.

## ۲. Bluetooth و GATT در iTell

در APK، مسیر واقعی GATT Server قابل مشاهده است؛ از جمله `BluetoothManager.openGattServer`، `BluetoothGattServer.addService`، `BluetoothLeAdvertiser.startAdvertising`، callbackهای نوشتن characteristic و اعلان notification. بنابراین نقش Android در این پیاده‌سازی، GATT Peripheral/Server است.

| بخش | UUID | یافته |
|---|---|---|
| سرویس اصلی | `7e1a0001-5b8f-4c2a-9d3e-2f6a1b0c9d01` | UUID سرویس GATT |
| Characteristic اول | `7e1a0002-5b8f-4c2a-9d3e-2f6a1b0c9d01` | یکی از دو کانال داده |
| Characteristic دوم | `7e1a0003-5b8f-4c2a-9d3e-2f6a1b0c9d01` | کانال داده دیگر |
| CCCD | `00002902-0000-1000-8000-00805f9b34fb` | Descriptor استاندارد اعلان‌ها |

در `BridgeService` فیلدهایی با نام‌های `control` و `audioChar` دیده می‌شوند. اما از استخراج ایستای فعلی، انتساب قطعی UUID شماره ۲ و ۳ به این دو نقش هنوز ثابت نشده است؛ به همین دلیل در کد تشخیصی SIMBridge فقط از نام‌های خنثی `observed_char_0002` و `observed_char_0003` استفاده شده است.

### دست‌دهی و رمزنگاری

رشته‌های پروتکل شامل `bridge-v1`، `hello`، `hello_ok`، `hello_err`، `pub`، `mac`، `pair`، `pair_ok`، `pair_err`، `genuine_req`، `genuine_bad`، `ready` و پیام‌های مربوط به جفت‌شدن و رمزگذاری لینک هستند. ارجاع‌هایی به کلید عمومی/خصوصی، تولید تصادفی، Base64 و مقایسه امن MAC نیز وجود دارد. فریم‌ها قطعه‌بندی می‌شوند و callback دریافت GATT به فیلدهایی مانند `frame` و `frag` ارجاع می‌دهد.

نتیجه: کپی‌کردن UUIDها یا ساخت دو Characteristic به‌تنهایی برای کارکردن iTell iOS کافی نیست. ابتدا باید دید iTell iOS اصلاً به سرویس آزمایشی متصل می‌شود یا نه؛ سپس مرحله handshake و اعتبارسنجی دستگاه/حساب تعیین‌کننده است.

## ۳. صدا و تماس

در APK، `libitellpcm.so` و ارجاع‌هایی به `AudioRecord`، `AudioTrack`، Opus و مسیرهای اختصاصی Audio HAL دیده می‌شود. نام‌هایی مانند `AUDIO_DEVICE_IN_TELEPHONY_RX`، `AUDIO_DEVICE_OUT_TELEPHONY_TX`، `AUDIO_OUTPUT_FLAG_INCALL_MUSIC` و `AUDIO_DEVICE_OUT_REMOTE_SUBMIX` در مسیر صوتی حضور دارند. همچنین رشته‌های مربوط به Wireless Debugging، ADB و فایل‌های کمکی صوتی در `/data/local/tmp/` دیده شده‌اند؛ این‌ها نشانه استفاده از مسیر کمکی سطح سیستم در برخی دستگاه‌ها هستند، نه اثبات اینکه تمام دستگاه‌ها و تمام تماس‌ها دقیقاً یک روش یکسان دارند.

### نتیجه لاگ واقعی کاربر

در فایل لاگ، دو تماس ورودی ثبت شده که هر دو از آیفون پاسخ داده شده‌اند:

- تماس اول: حدود ۲۱ ثانیه مکالمه؛ `to iPhone=1015`، `from iPhone=1030`، `iPhoneMicPeak=919` و `errors=0`.
- تماس دوم: حدود ۳۱ ثانیه مکالمه؛ `to iPhone=1518`، `from iPhone=1527`، `iPhoneMicPeak=9291` و `errors=0`.

هر دو تماس با Opus و مسیر صوتی فعال ثبت شده‌اند. در همان بازه‌ها، مسیر Wi-Fi تماس صریحاً غیرفعال گزارش شده (`no_wifi` / `call radio: not on Wi-Fi`) و فعالیت Bluetooth/GATT نیز در لاگ سیستم دیده می‌شود. آزمایش مستقل کاربر که با خاموش‌کردن Bluetooth ارتباط قطع می‌شود نیز مؤید ضروری‌بودن Bluetooth است. بااین‌حال، بدون capture سطح بسته، نمی‌توان از روی لاگ سیستم به‌تنهایی گفت تک‌تک بایت‌های صوتی دقیقاً از کدام characteristic عبور کرده‌اند.

### علت قطع‌شدن تماس‌ها

برای هر دو تماس، علت پایان از سمت remote گزارش شده (`CODE_USER_TERMINATED_BY_REMOTE` و `DisconnectCause REMOTE`). در این لاگ نشانه‌ای از قطع GATT به‌عنوان علت پایان تماس وجود ندارد. بنابراین بر اساس همین لاگ، قطع‌شدن‌ها به سمت مقابل/شبکه نسبت داده می‌شوند، نه خرابی اثبات‌شده Bluetooth.

**تماس خروجی در این فایل آزمایش نشده است.**

## ۴. اشتراک VPN اندروید با آیفون

در APK مسیرهایی برای تشخیص VPN فعال اندروید وجود دارد؛ از جمله تشخیص بسته‌های OpenVPN و WireGuard، خواندن اطلاعات `NetworkAgentInfo` و `OwnerUid` و کلیدهایی مانند `vpnOwner` و `vpnOn`.

همچنین سرور پراکسی محلی با پورت `8118` و مسیرهایی نظیر `/proxy.pac`، `/setup` و `/itell.mobileconfig` دیده می‌شود. قالب PAC شامل `ProxyType=Auto` و URL زیر است:

`http://172.27.77.1:8118/proxy.pac`

کد، HTTP `CONNECT` و پاسخ `200 Connection Established` را نیز پردازش می‌کند. تفسیر محتاطانه این است که iTell ترافیک HTTP/HTTPS سازگار با PAC را از یک پراکسی روی Android عبور می‌دهد و آن پراکسی احتمالاً از VPN فعال Android استفاده می‌کند. این سازوکار لزوماً به معنی ساخت VPN بومی iOS یا تونل‌کردن تمام ترافیک IP، UDP و QUIC نیست.

در لاگ دو تماس فعلی، برنامه `VPN no` گزارش کرده است؛ بنابراین این فایل لاگ، قابلیت اشتراک VPN را آزمایش نکرده است.

## ۵. اعتبارسنجی حساب و لایسنس

در APK مسیرهای backend مانند `/v1/device/activate`، `/v1/device/certify`، `/v1/device/challenge`، `/v1/device/refresh`، `/v1/me` و `/v1/me/phone` و رشته‌های مربوط به license/trial وجود دارد. این شواهد نشان می‌دهد ثبت و تأیید دستگاه/حساب بخشی از معماری برنامه است؛ اما به‌تنهایی ثابت نمی‌کند که iTell iOS حتماً هر Gateway غیررسمی را رد می‌کند. برای پاسخ قطعی باید رفتار واقعی iTell iOS در مقابل سرویس تشخیصی اندازه‌گیری شود.

## ۶. Twinimy به‌عنوان مرجع دوم

در APK ارسالی Twinimy نیز GATT Server و BLE advertiser، پیام‌های Bluetooth wake/ack و مسیرهای مختص سازندگان مختلف برای صدای تماس دیده می‌شوند. وجود رشته‌هایی درباره Wireless Debugging، Shizuku، Samsung و MediaTek نشان می‌دهد مسیر تماس/صدا به سازنده و نسخه Android وابسته است. از رشته‌ها به‌تنهایی نمی‌توان پروتکل دقیق Twinimy را بازسازی کرد.

## ۷. تغییرات این نسخه SIMBridge 0.1.9

- مسیر قبلی SMS روی WebSocket و پورت `8765` حفظ شده است.
- مجوزهای runtime مربوط به `BLUETOOTH_CONNECT` و `BLUETOOTH_ADVERTISE` اضافه شده‌اند.
- نوع Foreground Service در صورت اعطای مجوز Bluetooth، `connectedDevice` را نیز فعال می‌کند؛ در صورت ندادن مجوز Bluetooth، مسیر پیامک می‌تواند جداگانه فعال بماند.
- یک GATT Server تشخیصی با UUIDهای مشاهده‌شده در APK اضافه شده است.
- دو Characteristic با قابلیت read/write/notify/indicate و CCCD استاندارد ثبت می‌شوند.
- وضعیت advertising، اتصال، MTU، subscription به CCCD و اولین Write در Logcat و صفحه Gateway ثبت می‌شوند.
- محتوای خام درخواست‌های BLE در Logcat نوشته نمی‌شود؛ فقط اندازه و پیشوند SHA-256 ثبت می‌شود تا کلید یا اطلاعات pairing افشا نشود.

**محدودیت عمدی این نسخه:** هنوز handshake رمزنگاری‌شده iTell، موتور تماس، انتقال صوت Opus، تماس خروجی و پراکسی VPN در SIMBridge پیاده‌سازی نشده‌اند. این نسخه فقط سازگاری اولیه BLE را می‌سنجد و نباید به‌عنوان نسخه تماس آماده استفاده شود.

## ۸. روش آزمون

۱. نسخه Android Gateway را با workflow موجود در GitHub Actions بسازید و روی A54 نصب کنید.  
۲. در برنامه، رضایت لازم را فعال کنید، مجوزهای SMS/وضعیت تلفن و Bluetooth را بدهید و `شروع Gateway` را بزنید. وضعیت BLE باید «در حال انتشار سرویس تشخیصی BLE» شود.  
۳. برای اینکه دو تبلیغ‌کننده با UUID یکسان نتیجه تست را مبهم نکنند، موقتاً Bridge خود iTell Android را متوقف کنید؛ خود برنامه iTell را حذف نکنید.  
۴. ابتدا با یک BLE scanner روی iPhone وجود Service UUID بالا را بررسی کنید. سپس، اگر iTell iOS امکان انتخاب/جفت‌کردن دستگاه را می‌دهد، تلاش کنید Gateway تشخیصی SIMBridge را انتخاب کند. این مرحله ممکن است بعد از اتصال GATT به‌دلیل handshake انجام‌نشده رد شود؛ این دقیقاً همان چیزی است که می‌خواهیم ثبت کنیم.  
۵. در PowerShell ویندوز اجرا کنید:

```powershell
adb logcat -c
adb logcat -v time -s SIMBridgeBLEProbe:I SIMBridgeGateway:I SIMBridgeWebSocket:I
```

۶. پس از تست، Logcat را ذخیره و ارسال کنید. پیام‌های `BLE_ADVERTISE_STARTED`، `BLE_CONNECTION`، `BLE_MTU` و `BLE_WRITE` مشخص می‌کنند iTell iOS تا کدام مرحله جلو رفته است.

## ۹. تصمیم فنی بعد از آزمون

- اگر iTell iOS سرویس را کشف نکند: باید تبلیغ BLE، شناسه‌های مورد انتظار و نحوه scan را بررسی کنیم.
- اگر GATT وصل شود و Write اولیه برسد اما جفت‌شدن شکست بخورد: مرحله بعد بررسی فرمت handshake و وابستگی آن به گواهی/حساب است؛ این نسخه عمداً آن را جعل نمی‌کند.
- اگر backend یا certificate اختصاصی مانع شود: مسیر پایدار، تکمیل کلاینت مستقل SIMBridge برای iOS با رابطی الهام‌گرفته از تجربه iTell است، نه دورزدن لایسنس.
- پس از اثبات مسیر BLE، موتور تماس/Opus و تست تماس خروجی را جداگانه انجام می‌دهیم. قابلیت SMS فعلی در تمام این مراحل مستقل باقی می‌ماند.
