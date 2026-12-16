from flask import Blueprint, jsonify

from db import get_connection  # noqa: F401  (use it when you add the queries)

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("", methods=["GET"])
def admin_home():
    return jsonify({"message": "Admin module is ready"})


# TODO: GET    /api/admin/users        -> list all users
# TODO: GET    /api/admin/orders       -> list all orders
# TODO: DELETE /api/admin/users/<id>   -> delete a user
# TODO: GET    /api/admin/stats        -> simple numbers (total orders, sales...)
