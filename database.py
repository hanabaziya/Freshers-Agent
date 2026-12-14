import sqlite3

DB_NAME = "jobs.db"


def create_database():

    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            job_link TEXT PRIMARY KEY,
            posted_date TEXT,
            company TEXT,
            job_role TEXT,
            email TEXT,
            experience TEXT,
            deadline TEXT,
            phone TEXT
        )
    """)

    connection.commit()
    connection.close()


def save_job(job):

    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        INSERT OR REPLACE INTO jobs
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job["Job Link"],
        job["Posted Date"],
        job["Company Name"],
        job["Job Role"],
        job["Email ID"],
        job["Experience"],
        job["Deadline"],
        job["Phone Number"]
    ))

    connection.commit()
    connection.close()
