# نتیجه تشخیص دو سیم‌کارت Galaxy A54

تاریخ گزارش کاربر: 1405-09-04، ساعت 10:18:46، منطقه زمانی +03:30

## مشخصات دستگاه

- مدل: `SM-A546E/DS`
- کد محصول: `a54x`
- Android: `17`
- API: `37`
- Build: `CP2A.260605.016.A546EXXUNGZJ5`
- وصله امنیتی: `2026-10-05`
- CSC: `FWD`

## اطلاعات دو سیم‌کارت

- `persist.radio.multisim.config=dsds`
- `gsm.sim.state=LOADED,LOADED`
- `gsm.sim.operator.alpha=Irancell,Irancell`

## نتیجه

هر دو سیم‌کارت در سطح مودم/Radio HAL شناسایی شده‌اند. این نتیجه مشکل فیزیکی خشاب یا نبودن سیم دوم را در زمان گزارش رد می‌کند.

این خروجی اثبات نمی‌کند که برنامه SIMBridge هر دو Subscription ID را می‌بیند یا SMS را از/به هر دو سیم‌کارت درست دریافت/ارسال می‌کند. این موارد باید با `SubscriptionManager.getActiveSubscriptionInfoList()` و سپس تست SMS روی گوشی بررسی شوند.

## گام بعدی

1. سورس `SIMBridge 0.1.2-dev` را در Android Studio باز و Debug APK بسازید.
2. روی A54 نصب کنید و مجوزهای لازم را در محیط تست تأیید کنید.
3. صفحه «تشخیص سیم‌کارت‌ها» باید دو ردیف با Slot 1 و Slot 2 نشان دهد.
4. هر دو ردیف باید Subscription ID مستقل داشته باشند.
5. سپس دریافت و ارسال SMS از هر Subscription جداگانه آزمایش شود.

در این گزارش هیچ شماره تلفن، IMEI یا ICCID ثبت نشده است.
