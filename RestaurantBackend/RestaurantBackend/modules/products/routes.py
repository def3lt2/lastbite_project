from flask import Blueprint, jsonify, request
from mysql.connector import Error

from db import get_connection

products_bp = Blueprint("products", __name__)


# POST /api/products  -> create a new product
@products_bp.route("", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    price = data.get("price")
    description = data.get("description", "")
    category = data.get("category", "")

    # 1) Validate the input
    if not name or price is None:
        return jsonify({"error": "name and price are required"}), 400
    try:
        price = float(price)
    except (TypeError, ValueError):
        return jsonify({"error": "price must be a number"}), 400
    if price < 0:
        return jsonify({"error": "price cannot be negative"}), 400

    # 2) Save it in the database
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO products (name, description, price, category) "
            "VALUES (%s, %s, %s, %s)",
            (name, description, price, category),
        )
        conn.commit()
        new_id = cursor.lastrowid
        cursor.close()
        conn.close()
    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    # 3) Send the result back to the frontend
    return jsonify({
        "message": "Product created successfully",
        "product": {
            "id": new_id,
            "name": name,
            "description": description,
            "price": price,
            "category": category,
        },
    }), 201


# TODO: GET    /api/products        -> list all products
# TODO: GET    /api/products/<id>   -> get one product
# TODO: PUT    /api/products/<id>   -> update a product
# TODO: DELETE /api/products/<id>   -> delete a product
