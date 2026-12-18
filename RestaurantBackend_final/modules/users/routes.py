
from flask import Blueprint, jsonify, request
import re
from mysql.connector import Error, IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_connection


users_bp = Blueprint("users", __name__)


# GET /api/users -> Users home
@users_bp.route("", methods=["GET"])
def users_home():
    return jsonify({
        "message": "Users module is ready"
    }), 200


# GET /api/users/test-db -> Test database connection
@users_bp.route("/test-db", methods=["GET"])
def test_db():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) AS total FROM users")
        result = cursor.fetchone()

        return jsonify({
            "message": "Database connected successfully",
            "users_count": result["total"]
        }), 200

    except Error:
        return jsonify({
            "error": "Database connection failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# POST /api/users/register -> Register a new user
@users_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    # Validate required fields
    if not all(
        isinstance(x, str) and x.strip()
        for x in [name, email, password]
    ):
        return jsonify({
            "error": "Name, email and password are required"
        }), 400

    name = name.strip()
    email = email.strip().lower()

    # Validate email
    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if not re.match(email_pattern, email):
        return jsonify({
            "error": "Invalid email format"
        }), 400

    # Validate password length
    if len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters"
        }), 400

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Hash password
        hashed_password = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password)
            VALUES (%s, %s, %s)
            """,
            (
                name,
                email,
                hashed_password
            )
        )

        conn.commit()

        return jsonify({
            "message": "User registered successfully"
        }), 201

    except IntegrityError:
        if conn:
            conn.rollback()

        return jsonify({
            "error": "Email already exists"
        }), 409

    except Error:
        if conn:
            conn.rollback()

        return jsonify({
            "error": "Registration failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# POST /api/users/login -> Login user
@users_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email")
    password = data.get("password")

    # Validate required fields
    if not isinstance(email, str) or not email.strip():
        return jsonify({
            "error": "Email and password are required"
        }), 400

    if not isinstance(password, str) or not password:
        return jsonify({
            "error": "Email and password are required"
        }), 400

    email = email.strip().lower()

    # Validate email
    email_pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if not re.match(email_pattern, email):
        return jsonify({
            "error": "Invalid email format"
        }), 400

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        # Check email and password
        if not user or not check_password_hash(
            user["password"], password
        ):
            return jsonify({
                "error": "Invalid email or password"
            }), 401

        return jsonify({
            "message": "Login successful",
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user.get("role") or "customer"
            }
        }), 200

    except Error:
        return jsonify({
            "error": "Login failed"
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
