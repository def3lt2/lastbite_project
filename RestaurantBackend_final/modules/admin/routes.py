import json

from flask import Blueprint, jsonify, request
from mysql.connector import Error

from db import get_connection

admin_bp = Blueprint("admin", __name__)

ORDER_STATUSES = ["pending", "preparing", "delivered", "cancelled"]


@admin_bp.route("", methods=["GET"])
def admin_home():
    return jsonify({"message": "Admin module is ready"})


# GET /api/admin/orders -> list all orders with the customer's name and email
# Optional filters:
#   ?status=pending          only orders with this status
#   ?search=sara             customer name or email contains "sara", or order number is "sara"
@admin_bp.route("/orders", methods=["GET"])
def list_all_orders():
    status = (request.args.get("status") or "").strip().lower()
    search = (request.args.get("search") or "").strip()

    if status and status not in ORDER_STATUSES:
        return jsonify({"success": False, "message": "Invalid order status!"}), 400

    query = """
        SELECT
            o.id, o.user_id, o.items, o.total_price, o.status, o.created_at,
            u.name AS customer_name, u.email AS customer_email
        FROM orders o
        JOIN users u ON u.id = o.user_id
        WHERE 1 = 1
    """
    params = []

    if status:
        query += " AND o.status = %s"
        params.append(status)

    if search:
        like = f"%{search}%"
        query += " AND (u.name LIKE %s OR u.email LIKE %s OR o.id = %s)"
        params += [like, like, search.lstrip("#") if search.lstrip("#").isdigit() else -1]

    query += " ORDER BY o.id DESC"

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()

        # How many orders have each status (for the counters at the top of the page)
        cursor.execute("SELECT status, COUNT(*) AS total FROM orders GROUP BY status")
        counts = {s: 0 for s in ORDER_STATUSES}
        for row in cursor.fetchall():
            counts[row["status"]] = row["total"]

    except Error as err:
        return jsonify({"success": False, "message": f"Database error: {err}"}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    orders = []
    for row in rows:
        items = row["items"]
        if isinstance(items, (str, bytes)):
            items = json.loads(items or "[]")

        orders.append({
            "order_id": row["id"],
            "user_id": row["user_id"],
            "customer_name": row["customer_name"],
            "customer_email": row["customer_email"],
            "total_price": float(row["total_price"]),
            "status": row["status"],
            "created_at": str(row["created_at"]),
            "items": items or [],
        })

    return jsonify({"success": True, "data": orders, "counts": counts}), 200


# TODO: GET    /api/admin/users        -> list all users
# TODO: DELETE /api/admin/users/<id>   -> delete a user
# TODO: GET    /api/admin/stats        -> simple numbers (total orders, sales...)
