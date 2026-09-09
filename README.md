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
| `ui/` | واجهة المستخدم الرسومية المبنية على PyQt5 |
| `tests/` | اختبارات الوحدة والتكامل باستخدام pytest |
| `docs/` | التوثيق التقني وتقارير المشروع |

## خطوات تشغيل المشروع

1. إنشاء بيئة افتراضية:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # على Windows: venv\Scripts\activate
   ```

2. تثبيت المتطلبات:
   ```bash
   pip install -r requirements.txt
   ```

3. تشغيل التطبيق:
   ```bash
   python ui/main.py
   ```

4. تشغيل الاختبارات:
   ```bash
   pytest tests/
   ```
