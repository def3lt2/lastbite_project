import mysql.connector

from config import DB_CONFIG


def get_connection():
    """Open a new connection to the MySQL database (resturant_db)."""
    return mysql.connector.connect(**DB_CONFIG)


if __name__ == "__main__":
    # Run "python db.py" to check that the connection works
    try:
        conn = get_connection()
        print("Connected to MySQL database:", DB_CONFIG["database"])
        conn.close()
    except mysql.connector.Error as err:
        print("Connection failed:", err)
