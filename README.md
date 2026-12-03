# Smart Eye Fatigue GP2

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
- A weekly summary is attempted on Monday from 09:00 local time for the currently signed-in account. It requires valid SMTP values in `.env`; the app must be running and the user must be signed in at the time. This is not an operating-system startup service and cannot run while the computer is off.
- Password reset is not implemented in this desktop version. SMTP configuration alone does not enable it; a secure reset-token workflow is still required.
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
