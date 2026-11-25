# ساخت APK پروژه SIMBridge با GitHub Actions

این مخزن با GitHub Actions، APK آزمایشی اندروید را در فضای ابری می‌سازد؛ برای این کار روی ویندوز نیازی به نصب Android Studio، JDK یا Gradle نیست.

## اصلاح خطای `checkDebugAarMetadata`

در نسخه قبلی، Compose BOM نسخه `2026.09.00` کتابخانه‌های Compose `1.12.x` را انتخاب می‌کرد، اما پروژه با `compileSdk 36` و Android Gradle Plugin `8.11.1` ساخته می‌شد. Compose 1.12 به API 37 و AGP 9.1.1 نیاز دارد. این نسخه، زنجیره ابزار را هماهنگ کرده است:

- Android Gradle Plugin: `9.1.1`
- Gradle: `9.3.1`
- JDK: `17`
- Android compile SDK: `37`
- Android Build Tools: `36.0.0`
- Compose BOM: `2026.09.00`
- Android min SDK: `34`
- Android target SDK: `36` (عمداً از compileSdk جدا نگه داشته شده)
- خروجی: `app-debug.apk`

AGP 9 از Kotlin داخلی پشتیبانی می‌کند؛ بنابراین پلاگین `org.jetbrains.kotlin.android` حذف شده و پلاگین Compose Compiler با نسخه `2.2.10` هم‌تراز با KGP اعلام‌شده برای AGP 9.1.1 باقی مانده است.

## روش به‌روزرسانی مخزن موجود

1. ZIP اصلاح‌شده را دانلود و استخراج کنید.
2. محتویات پوشه `SIMBridge_MVP` داخل ZIP را به ریشه Repository محلی خود کپی کنید و اجازه دهید فایل‌های هم‌نام جایگزین شوند.
3. در GitHub Desktop، تغییرات را با پیام `Fix AGP 9.1.1 and API 37 build` Commit کنید.
4. روی `Push origin` بزنید.
5. در GitHub وارد زبانه `Actions` شوید و اجرای `Build SIMBridge Android APK` را باز کنید. Push به شاخه `main` یا `master` نیز Workflow را خودکار اجرا می‌کند.
6. پس از سبز شدن اجرا، Artifact با نام `SIMBridge-debug-APK-api37` را دانلود کنید.
7. ZIP خروجی را Extract کنید و `app-debug.apk` را روی Galaxy A54 و سپس A53 نصب کنید.

## ساختار لازم در ریشه Repository

```text
SIMBridge/
├── .github/workflows/build-android-apk.yml
├── android-gateway/
│   ├── app/
│   ├── build.gradle.kts
│   ├── settings.gradle.kts
│   └── gradle/wrapper/gradle-wrapper.properties
├── ios-client/
├── protocol/
├── docs/
├── tools/
├── README_FA.md
└── README_GITHUB_FA.md
```

## نکات

- `compileSdk=37` برای کامپایل وابستگی Compose لازم است؛ این به معنی `targetSdk=37` نیست. target فعلاً 36 است.
- Workflow از Gradle نصب‌شده روی Runner استفاده می‌کند؛ وجود فایل‌های `gradlew` در مخزن برای این Workflow ضروری نیست.
- خروجی فعلی Debug APK است، نه Release امضاشده برای Google Play.
- موفقیت Build فقط کامپایل را تأیید می‌کند؛ تشخیص دو Subscription، دریافت/ارسال SMS و سازگاری واقعی A54/A53 باید روی دستگاه‌ها جداگانه آزمایش شود.
- تا زمان تکمیل TLS، سیاست مجوزهای SMS و بررسی امنیتی، این نسخه را فقط برای تست محلی استفاده کنید.

## ساخت iOS از Windows با GitHub Actions

راهنمای کامل ساخت IPA بدون امضا و نصب شخصی با Apple ID رایگان در فایل `README_IOS_WINDOWS_FA.md` قرار دارد. Workflow مربوط به iOS: `.github/workflows/build-ios-unsigned-ipa.yml`.
