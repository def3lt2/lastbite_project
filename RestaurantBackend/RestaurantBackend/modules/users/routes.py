from flask import Blueprint, jsonify

from db import get_connection  # noqa: F401  (use it when you add the queries)

users_bp = Blueprint("users", __name__)


@users_bp.route("", methods=["GET"])
def users_home():
    return jsonify({"message": "Users module is ready"})


# TODO: POST /api/users/register -> create an account
# TODO: POST /api/users/login    -> log in
# TODO: GET  /api/users/<id>     -> get user profile
