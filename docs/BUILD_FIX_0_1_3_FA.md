# اصلاح خطای GitHub Actions – SIMBridge 0.1.3-dev

## علت

در لاگ نسخه قبلی، Task زیر شکست خورده بود:

` :app:checkDebugAarMetadata `

Compose BOM با نسخه `2026.09.00` کتابخانه‌های Compose سری `1.12.x` را resolve کرده است. این سری به `compileSdk 37` و حداقل Android Gradle Plugin `9.1.1` نیاز دارد؛ درحالی‌که Workflow قبلی از AGP `8.11.1`، Gradle `8.13` و compileSdk `36` استفاده می‌کرد.

## اصلاح انجام‌شده

- AGP به `9.1.1` ارتقا یافت.
- Gradle به `9.3.1` ارتقا یافت.
- compileSdk به `37` تغییر کرد.
- Build Tools روی `36.0.0` باقی ماند (نسخه پیش‌فرض AGP 9.1.1).
- JDK روی `17` باقی ماند.
- پلاگین `org.jetbrains.kotlin.android` حذف شد تا با Kotlin داخلی AGP 9 تداخل نکند.
- Compose Compiler Gradle Plugin روی `2.2.10` قرار گرفت.
- `kotlinOptions` حذف شد؛ Kotlin داخلی AGP هدف JVM را از `compileOptions.targetCompatibility` می‌گیرد.
- `targetSdk=36` حفظ شد؛ compileSdk و targetSdk وظایف مستقلی دارند.

## دستور GitHub Actions

Workflow اکنون Gradle `9.3.1` و `platforms;android-37` را نصب می‌کند و سپس اجرا می‌کند:

`gradle --no-daemon --stacktrace :app:assembleDebug`

## نکته درباره لاگ

هشدار `jvmTarget: String is deprecated` علت شکست نبود؛ خطای اصلی ناسازگاری زنجیره نسخه Compose / compileSdk / AGP بود.

این اصلاح بر اساس الزامات رسمی AGP 9.1.1 و Compose 1.12 انجام شده است. هنوز Build مجدد در GitHub Actions اجرا نشده، بنابراین موفقیت نهایی باید با اجرای Workflow در مخزن کاربر تأیید شود.
