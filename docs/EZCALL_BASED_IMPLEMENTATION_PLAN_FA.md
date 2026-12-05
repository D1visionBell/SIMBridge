# نقشهٔ پیاده‌سازی SIMBridge بر پایهٔ EZcall

تاریخ: 2026-12-05

## تصمیم اصلی

از این شاخه به بعد EZcall پایهٔ اصلی پیاده‌سازی SIMBridge است. سورس آن به‌صورت Git submodule و روی Commit ثابت زیر pin شده است:

- Repository: https://github.com/ehsatn/EZcall
- Commit: `f7a772f01a055a6c599d4be10a68c88bfef6883c`
- License: MIT
- مسیر: `upstream/ezcall`

Tether حذف نشده و به‌عنوان منبع ثانویه برای قابلیت‌هایی که در EZcall وجود ندارند یا با نیاز SIMBridge سازگار نیستند نگه داشته می‌شود:

- مسیر Call Companion غیر UI و نمونهٔ provisioning آن
- کدهای کمکی چرخهٔ عمر audio helper و بازیابی
- پیاده‌سازی‌های جایگزین و تست‌های Android که در EZcall معادل مناسبی ندارند

iTell فقط معیار کیفیت و رفتار محصول است؛ سورس، باینری، کلید یا اسرار اختصاصی آن کپی نمی‌شود.

## چرا EZcall پایه است؟

در Commit pin شده، ساختار پروژه شامل Android Sender، Android Receiver، برنامهٔ بومی iOS، پروتکل مشترک، مستندات امنیت، تست‌های Android و iOS، تست‌های صوت و workflowهای ساخت است. پروتکل BLE آن کانال کنترل و صوت را جدا می‌کند و شامل framing، fragmentation، pairing با QR، ECDH P-256، HKDF-SHA256، AES-256-GCM، شمارندهٔ ضدبازپخش و key rotation است.

این بلوغ و پوشش تست، مبنای بهتری از شاخهٔ آزمایشی Tether برای محصول SIMBridge فراهم می‌کند.

## سیاست‌های SIMBridge که باید روی پایه اعمال شوند

1. سیم‌کارت در Samsung A54 باقی می‌ماند و iPhone کلاینت اصلی است.
2. Android Default Dialer هرگز تغییر نمی‌کند؛ هیچ درخواست `ROLE_DIALER`، فیلتر `ACTION_DIAL` یا UI جایگزین تماس نباید در خروجی SIMBridge باشد.
3. سرویس تماس Android باید غیر UI باشد. الگوی Call Companion در Tether برای بررسی و port کردن این بخش استفاده می‌شود؛ صرف تغییر metadata از UI به non-UI به‌تنهایی کافی نیست و باید چرخهٔ Telecom، مجوزها و فرمان‌های پاسخ/رد/قطع روی A54 آزمایش شوند.
4. Wireless Debugging فقط برای Provisioning اولیه مجاز است. بعد از آن ارتباط روزمرهٔ گوشی‌ها باید BLE باشد. مهم: مستندات خود EZcall می‌گویند helper صوتی با UID مربوط به shell تا زمان Restart اندروید اجرا می‌شود و بعد از reboot ممکن است نیاز به راه‌اندازی دوباره داشته باشد. بنابراین «یک بار Pair شدن ADB» را با «ماندگاری helper بعد از reboot بدون ADB/Wi-Fi» یکی فرض نمی‌کنیم. این مورد باید جداگانه حل و روی A54 اثبات شود.
5. انتقال تماس، SMS و مخاطب نباید به Wi-Fi وابسته باشد.
6. صدای واقعی دوطرفه الزامی است؛ موفقیت signaling یا CallKit به معنی موفقیت صوت نیست.
7. Root و گزینهٔ Apps and ADB موردنیاز نیست.
8. خروجی iOS، IPA برای نصب با Sideloadly است؛ TestFlight در مسیر انتشار نیست.

## ماتریس انتخاب قابلیت‌ها

| حوزه | پایهٔ انتخابی | استفاده از Tether | معیار iTell |
|---|---|---|---|
| BLE و QR pairing | EZcall | فقط در صورت نیاز برای سازگاری یا recovery | اتصال پایدار و pairing ساده |
| رمزنگاری و پروتکل | EZcall protocol v1 و بردارهای آزمون آن | فقط قابلیت مکمل با بررسی امنیتی | عدم افشای محتوا و رفتار قابل اتکا |
| SMS و مخاطبان | EZcall Sender + iOS | حفظ هر قابلیت مکملی که در EZcall کم باشد | ارسال/دریافت بدون گم‌شدن و sync پایدار |
| CallKit و UI آیفون | EZcall iOS | فقط اصلاحات لازم برای سازگاری | رفتار روان، اعلان و بازیابی تماس |
| Android call ownership | بازطراحی EZcall برای Companion غیر UI | Call Companion spike و lifecycle از Tether | بدون تغییر Default Dialer |
| دسترسی صوتی shell | EZcall audio engine به‌عنوان baseline | lifecycle/recovery و helperهای Tether در صورت نیاز | دوطرفه، کیفیت و تأخیر حداقل هم‌سطح iTell |
| تست‌ها | تست‌های مشترک EZcall | افزودن regressionهای SIMBridge/Tether | تست واقعی روی A54 و iPhone |

## مراحل اجرایی

### مرحله 1 — تثبیت و ممیزی سورس
- checkout زیرماژول EZcall روی Commit pin شده در CI.
- ثبت dependency/license و حذف وابستگی‌های ناخواسته به Sender/Receiver دوم Android از محصول نهایی.
- ساخت baseline Android و iOS بدون انتشار artifact به‌عنوان نسخهٔ SIMBridge.
- ثبت تفاوت‌های واقعی سورس با سیاست‌های SIMBridge.

### مرحله 2 — SIMBridge Android Sender
- حفظ قابلیت‌های Sender مربوط به BLE، SMS، مخاطبان، SIM و مدیریت تماس.
- حذف ورودی Dialer و هرگونه درخواست ROLE_DIALER.
- تبدیل مسیر تماس به Companion غیر UI با port کردن حداقل کد لازم از Tether.
- بررسی سازگاری Telecom روی Android 17 و Samsung؛ APIهای مخفی/آزمایشی باید صریحاً علامت‌گذاری شوند.

### مرحله 3 — صوت و Provisioning
- استفاده از EZcall CallAudio/CallAudioServer و Opus به‌عنوان baseline.
- مسیر اختیاری LAN/Wi-Fi در Android و iOS غیرفعال می‌شود؛ همهٔ بسته‌های صوتی باید از Audio RX/TX روی BLE عبور کنند.
- مقایسهٔ Audio routeهای Samsung با شواهد iTell روی همان گوشی.
- یک بار Wireless Debugging برای provisioning مجاز است.
- بررسی جداگانهٔ helper پس از خاموش شدن Wi-Fi، Wireless Debugging، Developer Options، توقف adbd و reboot.
- بررسی مسیر iTell شامل grant یک‌بارهٔ WRITE_SECURE_SETTINGS، ACCESS_RESTRICTED_SETTINGS، keepAdbOn و recovery پس از reboot؛ این مسیر از DEX strings/method references مشاهده شده، اما رفتار دقیق adbKeep و bind scope پورت TCP هنوز روی A54 اثبات نشده است.
- قابلیت local ADB TCP از Tether فقط به‌صورت گزینهٔ اختیاری و با هشدار امنیتی بررسی می‌شود؛ به‌صورت پیش‌فرض فعال نخواهد شد.

### مرحله 4 — iOS
- استفاده از RelayWire، BLE، CallAudio، CallKit و رابط SwiftUI از EZcall.
- برای IPA مخصوص Sideloadly، targetهای Widget و AutoFill از اپ اصلی جدا می‌شوند و entitlementهای App Groups، Default Calling/Messaging و Credential Provider اعمال نمی‌شوند؛ Siri shortcut و entitlement آن فعلاً حفظ شده‌اند، اما سازگاری آن با Apple Personal Team باید در مرحلهٔ امضای واقعی بررسی شود. اگر پروفایل رایگان Siri را نپذیرد، این قابلیت اختیاری را بدون تأثیر بر CallKit و BLE غیرفعال می‌کنیم.
- اعمال Bundle ID و برند SIMBridge.
- حذف capabilityها و entitlementهایی که با Apple Personal Team/Sideloadly ناسازگارند؛ فقط پس از بررسی هر entitlement و اثرش.
- حفظ background reconnect و بررسی واقعی روی iOS هدف.

### مرحله 5 — کیفیت و پذیرش
- تست‌های protocol، security، fragmentation، reconnect و key rotation.
- تست SMS/Contacts/Call control روی A54.
- تست تماس واقعی دوطرفه در هر دو جهت و ثبت کیفیت، latency، jitter، packet loss، underrun، echo و مصرف باتری.
- تست Wi-Fi off و Wireless Debugging off پس از provisioning.
- تست Default Dialer قبل/بعد و حین تماس.
- تست CarPlay/خودرو؛ تا قبل از تست واقعی ادعای سازگاری نمی‌کنیم.

### مرحله 6 — تحویل
- GitHub Actions سبز برای Android و iOS.
- APK مخصوص Samsung A54 و IPA مخصوص Sideloadly.
- SHA-256، Commit SHA، release notes و راهنمای نصب کنار artifact.
- نسخه فقط بعد از عبور تست‌های واقعی دستگاه به کاربر برای آزمون نهایی تحویل می‌شود.

## نکتهٔ مهم دربارهٔ زمان

این مهاجرت صرفاً تغییر نام یا چند patch نیست: EZcall شامل چندین target اندروید، iOS، پروتکل، audio engine و workflowهای مستقل است. پایه‌گرفتن از آن زمان را نسبت به بازنویسی کم می‌کند، اما سازگاری تماس غیر-default-dialer و پایداری صدای shell روی Samsung باید واقعاً ساخته و آزمایش شود. تا وقتی CI و تست دستگاه موفق نشده‌اند، نسخهٔ قابل نصب نهایی اعلام نمی‌شود.

## تاریخچهٔ پایه

- شاخهٔ جدید: `simbridge/ezcall-mainline`
- نقطهٔ شروع: SIMBridge commit `1fa902046d6ac40e954f5132ec87430f5ee1c087`
- EZcall submodule pin: `f7a772f01a055a6c599d4be10a68c88bfef6883c`
- Tether submodule حفظ شده است: `upstream/tether` (Commit `d1f97d3fc73b1910890a1073060bf06e0a85a5e8`)
- شاخهٔ `main` تغییر داده نشده است.


## پیشرفت پیاده‌سازی EZcall foundation — 2026-12-05

- شاخهٔ مستقل `simbridge/ezcall-mainline` مستقیماً از `main` ساخته شد؛ `main` دست‌نخورده است. PR آزمایشی شمارهٔ 3: https://github.com/D1visionBell/SIMBridge/pull/3
- EZcall روی Commit ثابت `f7a772f01a055a6c599d4be10a68c88bfef6883c` در `upstream/ezcall` اضافه شد.
- Tether در `upstream/tether` به‌عنوان مرجع ثانویه حفظ شد.
- Overlay Android در `patches/ezcall/apply-simbridge-policy.py` اضافه شد: حذف ACTION_DIAL و درخواست ROLE_DIALER، حذف SenderDialerActivity از سورس و تمام ورودی‌های آن از Manifest، MainActivity و RelayService notification، تبدیل InCallService به non-UI، تعریف Call Companion، Provisioning با Wireless Debugging بعد از Pairing و شناسهٔ برنامهٔ `com.simbridge.gateway`.
- Call Companion provisioning اکنون AppOp مربوط به MANAGE_ONGOING_CALLS را یک بار در هر boot ثبت می‌کند؛ چون Telecom allowlist موقتی است، آن را هنگام راه‌اندازی صوت و با watchdog هر ۶۰ ثانیه در سرویس foreground دوباره اعمال می‌کند.
- گزینهٔ اختیاری و پیش‌فرض‌خاموش ADB recovery اضافه شده است: پس از رضایت کاربر، WRITE_SECURE_SETTINGS و ACCESS_RESTRICTED_SETTINGS را می‌گیرد، از مسیر TLS فرمان `tcpip:5555` را می‌فرستد، اتصال legacy روی `127.0.0.1:5555` را با HMAC/ADB identity proof اعتبارسنجی می‌کند و در صورت موفقیت، ADB را پس از boot و هنگام اجرای RelayService فعال نگه می‌دارد. این گزینه Wi-Fi یا Wireless Debugging را روشن نمی‌کند.
- ADB TCP ممکن است روی همهٔ رابط‌های شبکه گوش دهد؛ قبل از فعال‌سازی هشدار صریح نمایش داده می‌شود و وضعیت bind در نتیجه گزارش می‌شود. کارکرد بعد از reboot و نوع bind روی A54 هنوز باید روی دستگاه واقعی تأیید شود.
- Overlay صوتی، مسیر LAN/Wi-Fi را در Android و iOS غیرفعال می‌کند: Android سرور LAN را باز نمی‌کند و `lanPcm=false` است؛ iOS نیز capabilityهای `lan_audio` و `lan_pcm_10` را تبلیغ نمی‌کند، `LanAudio` را نمی‌سازد و `NSLocalNetworkUsageDescription` حذف می‌شود.
- Overlay iOS در `patches/ezcall/apply-simbridge-ios.py` اضافه شد: حذف وابستگی Widget/AutoFill از اپ اصلی و تغییر نام برنامه به SIMBridge برای IPA قابل نصب با Sideloadly.
- Workflow جدید `.github/workflows/build-ezcall-foundation.yml` برای build/test Android و بررسی Swift و بسته‌بندی APK/IPA ایجاد شد.
- کدهای SIMBridge از scriptهای طولانی جدا شدند و در `patches/ezcall/AdbRecovery.kt`، `CallCompanionAccess.kt`، `CallCompanionProvisioning.kt`، `CallAudioRouteTest.kt` و `CallAudioBleOnlyCheck.swift` قابل مشاهده‌اند.
- پروفایل صوتی فعلی EZcall در دو سمت Opus تک‌کاناله، 48 kHz، فریم 960 نمونه‌ای/20 ms و سقف 56 kbps است. فعلاً تغییرش نمی‌دهیم؛ نرخ PCM مشاهده‌شدهٔ 16 kHz در لاگ‌های iTell به‌تنهایی تنظیم Opus نهایی را مشخص نمی‌کند. مقایسهٔ A/B روی همان دستگاه‌ها معیار تغییر خواهد بود.

### بررسی‌های محلی انجام‌شده روی ZIP ارسالی

- Anchorهای اصلی overlay با سورس ZIP ارسالی تطبیق داده شدند و مسیرهای حذف Dialer بررسی شدند. پس از آخرین تغییرات BLE-only و ADB recovery، اجرای کامل overlayها و build واقعی هنوز در انتظار runner است؛ بنابراین موفقیت نهایی overlay ادعا نمی‌شود.
- بررسی‌های policy تأیید کردند ACTION_DIAL، ROLE_DIALER و IN_CALL_SERVICE_UI از مسیر Android حذف می‌شوند.
- APK واقعی iTell 1.7.52 از Library بازیابی و DEX string/method inspection انجام شد: `grantSelf` شامل WRITE_SECURE_SETTINGS و ACCESS_RESTRICTED_SETTINGS است؛ ADB controller شامل `settings put global adb_enabled 1`، `tcpip:5555` و `service.adb.tcp.port` است. رفتار دقیق و bind scope هنوز نیاز به تست دارد.
- ShellBinderProvider در SIMBridge هنوز پیاده‌سازی نشده؛ فعلاً audio helper خود EZcall با loopback TCP و HMAC احراز هویت می‌شود.
- Kotlin فایل‌های CallCompanionAccess و CallCompanionProvisioning با stubهای API کامپایل شدند؛ AdbRecovery نیز با stubهای Android کامپایل و تست میزبان enable/keep-alive/disable را گذراند.
- اسکریپت Swift مربوط به BLE-only و parity پروفایل Opus با fixture محلی اجرا شد؛ بررسی واقعی فایل‌های overlay شده باید در macOS CI انجام شود.
- `ios/Checks/CallRoutingCheck.swift` موفق شد.
- بررسی Swift مبتنی بر CryptoKit در این محیط Linux اجرا نشد، چون CryptoKit در Swift Linux در دسترس نیست؛ باید در macOS CI اجرا شود.
- Gradle در این محیط اجرا نشد، چون wrapper نیاز به دانلود Gradle دارد و دسترسی شبکهٔ این محیط مسدود است.
- GitHub Actions runهای `47478933344`، `47479608286` و اجراهای بین آن‌ها بلافاصله با runner_id صفر و بدون هیچ step خاتمه یافتند؛ بنابراین این failureها هنوز نتیجهٔ build/test نیستند و باید دسترسی/ظرفیت runner در GitHub بررسی شود.
- آخرین اجراهای `47484219387` و `47484215499` نیز با `runner_id=0` و صفر step خاتمه یافتند؛ تا رفع این وضعیت هیچ نتیجه‌ای دربارهٔ موفق یا ناموفق بودن compile واقعی نمی‌توان گرفت.

### محدودیت‌های باز

- Call Companion روی Samsung A54 هنوز روی دستگاه اثبات نشده است. فرمان `cmd telecom add-or-remove-call-companion-app` یک مسیر shell/test override است و ممکن است پس از restart سرویس Telecom نیاز به ثبت مجدد داشته باشد.
- helper صوتی shell در EZcall طبق مستند upstream با restart اندروید متوقف می‌شود؛ روشن‌کردن دوبارهٔ آن بدون Wireless Debugging یا Wi-Fi هنوز حل نشده است. گزینه‌های iTell شامل grant یک‌بارهٔ WRITE_SECURE_SETTINGS و recovery از ADB بررسی می‌شوند، اما هیچ ADB TCP یا re-enable خودکار بدون رضایت صریح فعال نخواهد شد.
- کیفیت صدای BLE-only هنوز با تماس واقعی روی A54/iPhone و در مقایسه با iTell اندازه‌گیری نشده است؛ تست باید packet loss، jitter، bitrate، تأخیر، underrun و کیفیت ادراکی را ثبت کند.
- IPA unsigned و APK هنوز از CI دریافت نشده‌اند؛ workflow باید روی runner واقعی سبز شود.
