# اصلاح چرخه اتصال iOS — نسخه 0.1.7 (Build 7)

## یافته از سورس نسخه تشخیصی

در `GatewayClient.connect()` پاک‌سازی اتصال قبلی از طریق `disconnect(reason: "connect-reset")` انجام می‌شد. علاوه بر آن، دکمه Disconnect در `ContentView` همیشه نمایش داده می‌شد؛ حتی وقتی اتصال هنوز شروع نشده یا در مرحله handshake بود. لاگ آخر نشان می‌داد closure دکمه Disconnect از داخل `ContentView` اجرا شده است. این لاگ لمس فیزیکی کاربر را اثبات نمی‌کند، اما اجرای مسیر همان دکمه را نشان می‌دهد.

## تغییرات

- پاک‌سازی اتصال قبلی از مسیر مستقل `cleanupForReconnect()` انجام می‌شود و دیگر به مسیر Disconnect کاربر وارد نمی‌شود.
- سه حالت رابط کاربری از هم جدا شده‌اند:
  - قطع: فقط Connect نمایش داده می‌شود.
  - در حال اتصال: ProgressView و Cancel نمایش داده می‌شود.
  - متصل: فقط Disconnect نمایش داده می‌شود.
- `isConnecting` به‌عنوان state مستقل اضافه شده است.
- Cancel و Disconnect دو عملیات مجزا هستند و علت هرکدام جداگانه در diagnostics ثبت می‌شود.
- تغییر وضعیت‌های اصلی اتصال در diagnostics ثبت می‌شود.
- نسخه iOS به 0.1.7 و build number به 7 افزایش یافته است.

## روش تست

1. فایل‌های ZIP را در ریشه repository استخراج و فایل‌ها را جایگزین کنید.
2. تغییرات را commit و push کنید.
3. در GitHub Actions، workflow مربوط به Build SIMBridge iOS unsigned IPA را اجرا کنید.
4. Artifact جدید را دریافت و با Sideloadly نصب کنید.
5. در حالی که Android Gateway روی `10.65.247.178:8765` فعال است، فقط یک بار Connect را بزنید.
6. در حالت اتصال باید دکمه Cancel دیده شود؛ Disconnect نباید تا قبل از AUTH_OK نمایش داده شود.
7. اگر اتصال باز هم قطع شد، diagnostics را Copy کنید. این بار باید مشخص شود مسیر پایان اتصال `cancel-button`، `disconnect-button` یا خطای RECEIVE بوده است.

## نکته اعتبارسنجی

در این محیط Xcode/macOS برای اجرای build واقعی در دسترس نیست؛ بنابراین ZIP از نظر ساختار و تغییرات سورس بررسی شده، اما کامپایل Xcode تأیید نشده است. build نهایی باید در GitHub Actions انجام شود. این patch به‌تنهایی تضمین نمی‌کند که handshake شبکه موفق شود؛ هدف آن حذف مسیر اشتباه/زودهنگام Disconnect و شفاف‌سازی علت قطع است.
