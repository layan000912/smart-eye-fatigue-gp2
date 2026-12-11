# Smart Eye Fatigue

A Windows desktop app that watches your eyes through the webcam, detects eye fatigue in real time and reminds you to rest with the 20-20-20 rule.
Graduation project, University of Hail, College of Computer Science and Engineering (CSCE-470 / CSCE-480).

برنامج سطح مكتب لويندوز يراقب عينيك عبر الكاميرا، ويكشف إجهاد العين لحظيًا، ويذكّرك بالاستراحة حسب قاعدة 20-20-20.
مشروع تخرج، جامعة حائل، كلية علوم وهندسة الحاسب الآلي.

## ⬇️ Download / التحميل

**[Download SmartEye_Setup.exe](https://github.com/layan000912/smart-eye-fatigue-gp2/releases/latest/download/SmartEye_Setup.exe)** (Windows 10/11, 64-bit)

All versions: [Releases page](https://github.com/layan000912/smart-eye-fatigue-gp2/releases)

### Install / طريقة التثبيت

1. Download `SmartEye_Setup.exe` and open it. / نزّل الملف وافتحه.
2. If Windows shows "Windows protected your PC", click **More info** then **Run anyway** (the installer is not code-signed). / إذا ظهرت رسالة حماية ويندوز اضغط **More info** ثم **Run anyway**، لأن الملف غير موقّع رقميًا.
3. Follow the steps. No administrator rights are needed. / أكمل الخطوات، ولا يحتاج صلاحيات مدير.
4. Open **Smart Eye Fatigue** from the Desktop, create an account and press **Start monitoring**. Allow camera access if Windows asks. / افتح البرنامج من سطح المكتب، أنشئ حسابًا واضغط **Start monitoring**، واسمح باستخدام الكاميرا إذا طلب ويندوز ذلك.

Everything runs on your own computer: no internet connection is needed for monitoring, and no video is saved or sent anywhere. / كل المعالجة على جهازك، ولا يُحفظ أي فيديو ولا يُرسل لأي مكان.

## Features / المزايا

- Real-time blink detection with the Eye Aspect Ratio (EAR) from MediaPipe face landmarks, calibrated to each user's eyes.
- Eye Fatigue Index from blink rate, staring time and distance from the screen.
- 20-20-20 reminders and fatigue alerts shown as a card on top of any program you are using.
- Break timer, session reports with charts, PDF export and an optional weekly email report.
- Arabic and English interface, light and dark themes, runs in the system tray.

## Screenshots / صور من البرنامج

| Sign in | Dashboard |
|---|---|
| ![Sign in](docs/screenshots/login.png) | ![Dashboard](docs/screenshots/dashboard.png) |
| **Break** | **Settings** |
| ![Break](docs/screenshots/break.png) | ![Settings](docs/screenshots/settings.png) |

Break alert on top of other programs / تنبيه الاستراحة فوق البرامج الأخرى:

![Break alert card](docs/screenshots/break_card.png)

## Team / فريق العمل

Supervisor / المشرفة: **Dr. Lamyaa Alharbi**

- Wejdan Obaid Alsalimi
- Kadi Safah Alshalaqi
- Alanoud Muhammad
- Layan Ayad
- Rimas Saud Al-Anzi
- Jana Ateeq

---

## For developers / للمطورين


نظام لكشف إرهاق وتعب العين (Eye Fatigue Detection) باستخدام الرؤية الحاسوبية، كمشروع تخرج (Graduation Project).

## وصف المشروع

يهدف المشروع إلى رصد علامات إرهاق العين لدى المستخدم في الوقت الفعلي عبر الكاميرا، وتحليلها، وعرض النتائج والتنبيهات المناسبة من خلال واجهة مستخدم رسومية.

## هيكل المجلدات

| المجلد | الوصف |
|---|---|
| `camera/` | كود التقاط الفيديو والتعامل مع الكاميرا (video capture, frame acquisition) |
| `processing/` | معالجة الإطارات وكشف الوجه/العين (face & eye detection, preprocessing) باستخدام OpenCV و MediaPipe |
| `analysis/` | خوارزميات تحليل الإرهاق (حساب معدل الرمش، إغلاق العين، إلخ) |
| `output/` | نتائج التشغيل والتقارير الناتجة (logs, generated reports) |
| `database/` | تخزين واسترجاع البيانات (سجلات الجلسات، الإحصائيات) |
| `models/` | تمثيل البيانات المشتركة بين الواجهة والخدمات (المستخدم، الجلسة، حالة المراقبة) |
| `services/` | منطق التطبيق بين الواجهة وقاعدة البيانات (تسجيل الدخول، الإعدادات، الجلسات، البريد، السطوع) |
| `ui/` | واجهة المستخدم الرسومية المبنية على PyQt5 |
| `assets/` | شعار التطبيق وخط Inter المرخّص (SIL Open Font License) |
| `tests/` | اختبارات الوحدة والتكامل باستخدام pytest |
| `docs/` | التوثيق التقني وتقارير المشروع |

## خطوات تشغيل المشروع

**على Windows استخدمي Python 3.12 (64-bit)** لأن نسخة MediaPipe المحددة في المتطلبات مهيأة لهذا الإصدار.

1. شغّلي `run.bat` من مجلد `project`؛ سينشئ بيئة `venv` ويثبت المتطلبات المحددة ثم يفتح التطبيق.
2. لتشغيل الاختبارات من البيئة نفسها:
   ```bat
   venv\Scripts\python.exe -m pytest -q
   ```
3. من صفحة الإعدادات > الإشعارات يمكنك إدخال SMTP وبريد صندوق المشروع ثم حفظ الإعدادات وإرسال رسالة تجريبية. في Gmail استخدمي `smtp.gmail.com` والمنفذ `587` مع STARTTLS وكلمة مرور تطبيق Google.
4. لفحص الكاميرا وMediaPipe على جهاز Windows:
   ```bat
   diagnostics\camera_diagnostic.py
   ```
5. لتجميع نسخة Windows لاحقًا، استخدمي `build_exe.bat` بعد نجاح الاختبارات والفحص الفعلي.

على Linux/macOS يمكن إنشاء بيئة افتراضية وتثبيت المتطلبات يدويًا، لكن فحص الكاميرا وتجميع EXE موضحان لبيئة Windows.

## تفعيل إرسال البريد الإلكتروني (اختياري)

تقرير الجلسة وتنبيهات الإرهاق/السطوع يمكن إرسالها بالبريد، لكن هذا معطّل افتراضيًا حتى تضبط بيانات SMTP الخاصة بك:

1. انسخ `.env.example` إلى `.env` في جذر المشروع.
2. من الإعدادات > الإشعارات أدخلي بيانات SMTP وبريد المشروع المستقبِل، أو عدّلي `.env` يدويًا (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_ALERT_TO`). لحساب Gmail استخدمي `smtp.gmail.com` والمنفذ `587` مع STARTTLS وكلمة مرور تطبيق Google، وليس كلمة المرور العادية.
3. ملف `.env` مستثنى من git تلقائيًا (`.gitignore`)، فلا تُرفع كلمة المرور لأي مكان.

بدون هذا الملف، يعمل التطبيق بشكل طبيعي وزر "إرسال بالبريد" يوضح فقط أن الإعداد غير متوفر بعد.

## ملاحظة حول وضع العرض التجريبي (Demo)

الوضع التجريبي أصبح اختياريًا فقط. افتراضيًا، إذا تعذّر فتح الكاميرا أو تهيئة MediaPipe، تتوقف بداية المراقبة برسالة خطأ واضحة بدل عرض قراءات اصطناعية على أنها قراءات حقيقية. لتفعيل وضع العرض التجريبي يدويًا، انسخ `.env.example` إلى `.env` ثم اضبط `SMART_EYE_DEMO_MODE=true`. لا تستخدم بيانات Demo لتقييم حالة العين الفعلية.


## Desktop behavior and weekly email

- The window starts at a proportion of the available desktop area, scales typography conservatively on smaller displays, and switches the sidebar to compact mode earlier. Page content remains scrollable instead of being forced into the visible area.
- When a system tray is available, closing the window hides it to the tray so the process can keep running. Desktop alert tests and native tray notifications use Windows notification settings; Windows may suppress them if notifications are disabled. Use the tray menu's **Exit** command to quit completely. Monitoring can continue only while the computer is awake and the app process is running.
- A weekly summary is attempted on Sunday from 09:00 local time for the currently signed-in account. It requires valid SMTP values in `.env`; the app must be running and the user must be signed in at the time. This is not an operating-system startup service and cannot run while the computer is off.
- Forgot password: when email sending is set up, a one-time code is emailed to the account address; otherwise the password can be reset on this computer only.
- User accounts are stored in the local SQLite database at `database/app.db` when running from source. Packaged builds store it under `%LOCALAPPDATA%\\SmartEyeFatigue\\app.db`. Passwords are stored as hashes.

## Diagnostics: camera and visual layout

Use **Python 3.12 (64-bit) on Windows** and install the project dependencies first. From the `project` folder run:

```bat
diagnostics\run_diagnostics.bat
```

- `diagnostics/camera_diagnostic.py` opens the first available webcam (indices 0-3), shows a live preview, and checks that MediaPipe detects a face/eye landmarks. Press `q` or Esc to exit.
- `diagnostics/ui_visual_smoke.py` captures login, register, dashboard, reports, break, and settings screenshots to `output/ui_visual_check/`. This is an automated smoke test; inspect the PNGs and repeat on the actual Windows laptop to validate scaling and appearance.
- `python -m pytest -q` runs the project's automated tests. If MediaPipe/PyQt5 is missing, install requirements with Python 3.12 before interpreting the run as complete.

## مراجعة القياسات والربط

راجعنا مسار الكاميرا وEAR والرمش وEFI وقاعدة البيانات. تفاصيل التغييرات ونتائج الاختبارات وحدود الفحص الفعلي موجودة في `docs/VALIDATION_AR.md`. المسافة من الكاميرا تقديرية وتحتاج معايرة خاصة بكل كاميرا؛ ولا تُعرض كقراءة مقاسة عند غياب البيانات.
