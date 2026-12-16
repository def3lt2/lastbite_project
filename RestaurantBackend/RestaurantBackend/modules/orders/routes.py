from flask import Blueprint, jsonify

from db import get_connection  # noqa: F401  (use it when you add the queries)

orders_bp = Blueprint("orders", __name__)


@orders_bp.route("", methods=["GET"])
def orders_home():
    return jsonify({"message": "Orders module is ready"})


# TODO: POST   /api/orders          -> create an order (with its items)
# TODO: GET    /api/orders/<id>     -> get one order
# TODO: GET    /api/orders/user/<user_id> -> orders of one user
# TODO: PUT    /api/orders/<id>/status    -> change order status
