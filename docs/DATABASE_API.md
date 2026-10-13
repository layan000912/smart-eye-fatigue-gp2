# واجهة قاعدة البيانات (Database API)

هذا الملف مرجع لكل عضو بالفريق يحتاج يخزّن أو يقرأ بيانات. **ما أحد يكتب SQL مباشرة** — كل شي يصير عن طريق الدوال هذي فقط، موجودة بملف `database/crud.py`.

طريقة الاستيراد بأي ملف بايثون:
```python
from database import crud
```

---

## 1. المستخدمين (User) — لشاشات تسجيل الدخول / إنشاء حساب

### `crud.create_user(username, password, email)`
ينشئ مستخدم جديد + إعدادات افتراضية له تلقائيًا. يرجّع `user_id` (رقم صحيح).

```python
user_id = crud.create_user("sara_ahmad", "MyPassword123", "sara@example.com")
```
⚠️ لو الـ username أو الـ email مكرر، بيطلع خطأ (`sqlite3.IntegrityError`) — لازم الشاشة تتعامل معه وتعرض رسالة "الحساب موجود".

### `crud.verify_login(username, password)`
يتأكد من صحة بيانات الدخول. يرجّع بيانات المستخدم لو صح، أو `None` لو غلط.

```python
user = crud.verify_login("sara_ahmad", "MyPassword123")
if user is None:
    # اسم مستخدم أو كلمة مرور غلط
else:
    user_id = user["id"]
```

---

## 2. الإعدادات (User_Settings) — لشاشة الإعدادات

### `crud.get_settings(user_id)`
يرجّع صف فيه: `ear_threshold` (افتراضي 0.25), `sound_enabled` (0 أو 1), `notification_mode` (نص), `reminder_interval` (دقائق، افتراضي 20).

### `crud.update_settings(user_id, **fields)`
يحدّث حقل واحد أو أكثر. الحقول المسموحة فقط: `ear_threshold`, `sound_enabled`, `notification_mode`, `reminder_interval`.

```python
crud.update_settings(user_id, ear_threshold=0.28, sound_enabled=0)
```
⚠️ أي اسم حقل غير هذي الأربعة يطلع `ValueError`.

---

## 3. الجلسات (Session) — لعضو #4 (EFI Engine)

### `crud.start_session(user_id)`
يستدعى عند بداية جلسة مراقبة (فتح الكاميرا). يرجّع `session_id` — احتفظ فيه طول الجلسة.

```python
session_id = crud.start_session(user_id)
```

### `crud.end_session(session_id, total_blinks, average_ear, average_efi, fatigue_level, breaks_taken)`
يستدعى عند إغلاق الجلسة، بعد ما EFI Engine يحسب القيم النهائية.

| المعامل | النوع | ملاحظة |
|---|---|---|
| `total_blinks` | int | عدد الرمشات الكلي بالجلسة |
| `average_ear` | float | متوسط EAR |
| `average_efi` | float | متوسط Eye Fatigue Index |
| `fatigue_level` | str | **لازم تكون بالضبط**: `'Low'` أو `'Moderate'` أو `'High'` |
| `breaks_taken` | int | عدد الاستراحات اللي فعلًا أُخذت |

```python
crud.end_session(
    session_id,
    total_blinks=134,
    average_ear=0.27,
    average_efi=0.42,
    fatigue_level="Moderate",
    breaks_taken=2,
)
```
⚠️ أي قيمة لـ `fatigue_level` غير الثلاث المذكورة تُرفض من قاعدة البيانات.

### `crud.get_session_history(user_id)`
يرجّع كل الجلسات السابقة للمستخدم، الأحدث أولًا — لشاشة عرض التاريخ.

### `crud.get_session(session_id)`
يرجّع تفاصيل جلسة واحدة بالـ id.

---

## 4. سجل التنبيهات (Alert_Log) — لعضو #4 وعضو #6 معًا

### `crud.log_alert(session_id, alert_type, user_action)`

| المعامل | القيم المسموحة (بالضبط، حساس لحالة الأحرف) |
|---|---|
| `alert_type` | `'20-20-20'`, `'Fatigue'`, `'Drowsiness'`, `'Stare'`, `'Proximity'`, `'ProximityPersistent'`, `'LongSitting'`, أو `'Away'` |
| `user_action` | `'Snooze'` أو `'Skip'` أو `'Completed'` |

```python
crud.log_alert(session_id, alert_type="Fatigue", user_action="Snooze")
```

**مين يستدعيها؟**
- `alert_type` يحدده عضو #4 (هو اللي يعرف السبب: تايمر عادي ولا كشف إرهاق فعلي)
- `user_action` يحدده عضو #6 (وش زر ضغط عليه المستخدم بشاشة التنبيه) — لازم يترجم اسم أي زر يصممه لواحدة من الثلاث قيم هذي بالضبط قبل ما يستدعي الدالة

⚠️ أي قيمة غير المذكورة (مثل `'Dismiss'` أو `'ignored'`) تُرفض من قاعدة البيانات.

### `crud.get_alerts_for_session(session_id)`
يرجّع كل التنبيهات لجلسة معينة، بترتيب الوقت.

---

## أمثلة أخطاء شائعة يوصل لها

| الخطأ | السبب المحتمل |
|---|---|
| `sqlite3.IntegrityError: UNIQUE constraint failed` | username أو email مستخدم من قبل |
| `sqlite3.IntegrityError: CHECK constraint failed` | قيمة `fatigue_level` / `alert_type` / `user_action` غير مطابقة للقيم المسموحة بالضبط |
| `ValueError: Unknown settings field(s)` | استُخدم اسم حقل غلط بـ `update_settings` |
