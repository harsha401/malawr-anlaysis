import sqlite3
import os

DB_PATH = 'database.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists(DB_PATH):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    entropy REAL NOT NULL,
                    top_prediction TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    threat_score INTEGER NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()

def log_scan(filename, file_hash, file_size, entropy, prediction, confidence, threat_score):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO scans (filename, file_hash, file_size, entropy, top_prediction, confidence, threat_score)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (filename, file_hash, file_size, entropy, prediction, confidence, threat_score))
        conn.commit()
        return cursor.lastrowid

def get_recent_scans(limit=10):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM scans ORDER BY timestamp DESC LIMIT ?', (limit,))
        return [dict(row) for row in cursor.fetchall()]

def get_metrics_data():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM scans')
        total = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM scans WHERE threat_score > 40')
        threats = cursor.fetchone()[0]
        
        cursor.execute('SELECT top_prediction, COUNT(*) FROM scans GROUP BY top_prediction')
        families = {row[0]: row[1] for row in cursor.fetchall()}
        
        return {
            'total_scanned': total,
            'threats_detected': threats,
            'families': families
        }
