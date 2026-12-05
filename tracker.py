import sqlite3

DB = "applications.db"
STATUSES = ["Applied", "Interview", "Offer", "Rejected"]


with sqlite3.connect(DB) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT,
            role TEXT NOT NULL,
            status TEXT NOT NULL,
            match_score INTEGER,
            date_added TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
def fix_status(status):
    for s in STATUSES:
        if status.lower() == status.strip().lower():
            return s
    return None

def save_application(company, role, status="Applied", match_score=None):
    status = fix_status(status)
    if not status:
        return f"Unknown status. Use one of: {', '.join(STATUSES)}"
    with sqlite3.connect(DB) as conn:
        conn.execute("""
            INSERT INTO applications (company, role, status, match_score)
            VALUES (?, ?, ?, ?)
        """, (company, role, status, match_score))
    return f"Application for {role} at {company} saved with status '{status}' and match score '{match_score}'."

def update_status(company,status):
    status = fix_status(status)
    if not status:
        return f"Unknown status. Use one of: {', '.join(STATUSES)}"
    with sqlite3.connect(DB) as conn:
        cursor = conn.execute("""
            UPDATE applications SET status = ? WHERE lower(company) = lower(?)
        """, (status, company))
    if cursor.rowcount == 0:
        return f"No application found for {company}."
    return f"Status for {company} updated to '{status}'."

def get_rows():
    with sqlite3.connect(DB) as conn:
        return conn.execute("SELECT company, role, status, match_score, date_added FROM applications ORDER BY id DESC"
                            ).fetchall()
        
def list_applications():
    rows = get_rows()
    if not rows:
        return "No applications saved yet."
    return "\n".join(f"- {c} | {r} | {s} | score: {m} | {d}" for c, r, s, m, d in rows)