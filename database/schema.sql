PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS User (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS User_Settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES User(id) ON DELETE CASCADE,
    ear_threshold REAL NOT NULL DEFAULT 0.25,
    sound_enabled INTEGER NOT NULL DEFAULT 1 CHECK (sound_enabled IN (0, 1)),
    notification_mode TEXT NOT NULL DEFAULT 'Full Screen',
    reminder_interval INTEGER NOT NULL DEFAULT 20
);

CREATE TABLE IF NOT EXISTS Session (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES User(id) ON DELETE CASCADE,
    start_time TEXT NOT NULL DEFAULT (datetime('now')),
    end_time TEXT,
    total_blinks INTEGER NOT NULL DEFAULT 0,
    average_ear REAL,
    average_efi REAL,
    fatigue_level TEXT CHECK (fatigue_level IN ('Low', 'Moderate', 'High')),
    breaks_taken INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Alert_Log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES Session(id) ON DELETE CASCADE,
    alert_type TEXT NOT NULL CHECK (alert_type IN (
        '20-20-20', 'Fatigue', 'Drowsiness', 'Stare',
        'Proximity', 'ProximityPersistent', 'LongSitting', 'Away'
    )),
    timestamp TEXT NOT NULL DEFAULT (datetime('now')),
    user_action TEXT NOT NULL CHECK (user_action IN ('Snooze', 'Skip', 'Completed'))
);

CREATE INDEX IF NOT EXISTS idx_session_user ON Session(user_id);
CREATE INDEX IF NOT EXISTS idx_alert_session ON Alert_Log(session_id);
