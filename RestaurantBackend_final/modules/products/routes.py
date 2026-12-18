
import os
import uuid

from flask import Blueprint, jsonify, request
from mysql.connector import Error
from db import get_connection
from datetime import datetime, time, timedelta


products_bp = Blueprint("products", __name__)

# Product images are saved here and served at /uploads/products/<file>
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                             "uploads", "products")
ALLOWED_IMAGE_TYPES = {"png", "jpg", "jpeg", "gif", "webp"}


# Add the full image address so the frontend can show it
def add_image_url(product):
    image = product.get("image")
    product["image_url"] = f"/uploads/products/{image}" if image else None
    return product


# Delete an image file from the uploads folder (if it exists)
def remove_image_file(filename):
    if not filename:
        return
    path = os.path.join(UPLOAD_FOLDER, os.path.basename(filename))
    if os.path.isfile(path):
        os.remove(path)


# Convert database TIME value to Python time
def convert_to_time(value):
    if isinstance(value, time):
        return value

    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % 86400
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return time(hours, minutes, secs)

    if isinstance(value, str):
        return datetime.strptime(value, "%H:%M:%S").time()

    raise ValueError("Invalid discount time")


# Apply 50% discount based on product discount times
def apply_discount(product):
    now = datetime.now().time()

    start_time = convert_to_time(
        product.get("discount_start_time") or "18:00:00"
    )

    end_time = convert_to_time(
        product.get("discount_end_time") or "23:00:00"
    )

    # Convert times to strings for JSON response
    product["discount_start_time"] = start_time.strftime("%H:%M:%S")
    product["discount_end_time"] = end_time.strftime("%H:%M:%S")

    original_price = float(product["price"])

    product["original_price"] = original_price

    if start_time <= now < end_time:
        product["discount_percentage"] = 50
        product["discounted_price"] = original_price * 0.5
        product["discount_active"] = True
    else:
        product["discount_percentage"] = 0
        product["discounted_price"] = original_price
        product["discount_active"] = False

    return product


# POST /api/products -> Create a new product

@products_bp.route("", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    price = data.get("price")
    description = data.get("description", "")
    category = data.get("category", "")
    available_quantity = data.get("available_quantity")

    # Validate name
    if not name or not isinstance(name, str) or not name.strip():
        return jsonify({"error": "name is required"}), 400

    # Validate price
    if price is None:
        return jsonify({"error": "price is required"}), 400

    try:
        price = float(price)
    except (TypeError, ValueError):
        return jsonify({"error": "price must be a number"}), 400

    if price < 0:
        return jsonify({"error": "price cannot be negative"}), 400

    # Validate available quantity
    if available_quantity is None:
        return jsonify({"error": "available_quantity is required"}), 400

    try:
        if isinstance(available_quantity, bool):
            raise ValueError

        quantity = int(available_quantity)

        if quantity < 0 or float(available_quantity) != quantity:
            raise ValueError

        available_quantity = quantity

    except (TypeError, ValueError):
        return jsonify({
            "error": "available_quantity must be a non-negative integer"
        }), 400

    # Set discount times automatically
    discount_start_time = "18:00:00"
    discount_end_time = "23:00:00"

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO products
            (
                name,
                description,
                price,
                category,
                available_quantity,
                discount_start_time,
                discount_end_time
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                name.strip(),
                description,
                price,
                category,
                available_quantity,
                discount_start_time,
                discount_end_time
            )
        )

        conn.commit()
        new_id = cursor.lastrowid

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    return jsonify({
        "message": "Product created successfully",
        "product": {
            "id": new_id,
            "name": name.strip(),
            "description": description,
            "price": price,
            "category": category,
            "available_quantity": available_quantity,
            "discount_start_time": discount_start_time,
            "discount_end_time": discount_end_time,
            "image": None,
            "image_url": None
        }
    }), 201


# GET /api/products -> Get all available products

@products_bp.route("", methods=["GET"])
def get_all_products():
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM products WHERE is_available = TRUE"
        )

        products = cursor.fetchall()

        for product in products:
            apply_discount(product)
            add_image_url(product)

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    return jsonify({"products": products}), 200


# GET /api/products/<id> -> Get one product

@products_bp.route("/<int:product_id>", methods=["GET"])
def get_product(product_id):
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM products WHERE id = %s",
            (product_id,)
        )

        product = cursor.fetchone()

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    if product is None:
        return jsonify({"error": "product not found"}), 404

    apply_discount(product)
    add_image_url(product)

    return jsonify({"product": product}), 200


# PUT /api/products/<id> -> Update a product

@products_bp.route("/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    data = request.get_json(silent=True) or {}

    allowed_fields = [
        "name",
        "description",
        "price",
        "category",
        "is_available",
        "available_quantity"
    ]

    updates = {}

    for field in allowed_fields:
        if field in data:
            updates[field] = data[field]

    if not updates:
        return jsonify({"error": "No data provided to update"}), 400

    # Validate name
    if "name" in updates:
        if not isinstance(updates["name"], str) or not updates["name"].strip():
            return jsonify({"error": "Name cannot be empty"}), 400

        updates["name"] = updates["name"].strip()

    # Validate price
    if "price" in updates:
        try:
            updates["price"] = float(updates["price"])
        except (TypeError, ValueError):
            return jsonify({"error": "price must be a number"}), 400

        if updates["price"] < 0:
            return jsonify({"error": "price cannot be negative"}), 400

    # Validate is_available
    if "is_available" in updates:
        if not isinstance(updates["is_available"], bool):
            return jsonify({
                "error": "is_available must be true or false"
            }), 400

    # Validate available_quantity
    if "available_quantity" in updates:
        try:
            quantity = updates["available_quantity"]

            if isinstance(quantity, bool):
                raise ValueError

            new_quantity = int(quantity)

            if new_quantity < 0 or float(quantity) != new_quantity:
                raise ValueError

            updates["available_quantity"] = new_quantity

        except (TypeError, ValueError):
            return jsonify({
                "error": "available_quantity must be a non-negative integer"
            }), 400

    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT id FROM products WHERE id = %s",
            (product_id,)
        )

        product = cursor.fetchone()

        if product is None:
            cursor.close()
            conn.close()
            return jsonify({"error": "product not found"}), 404

        set_clause = ", ".join(
            [f"{field} = %s" for field in updates]
        )

        values = list(updates.values())
        values.append(product_id)

        cursor.execute(
            f"UPDATE products SET {set_clause} WHERE id = %s",
            tuple(values)
        )

        conn.commit()

        cursor.execute(
            "SELECT * FROM products WHERE id = %s",
            (product_id,)
        )

        updated_product = cursor.fetchone()

        apply_discount(updated_product)
        add_image_url(updated_product)

        cursor.close()
        conn.close()

        return jsonify({
            "message": "Product updated successfully",
            "product": updated_product
        }), 200

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500


# DELETE /api/products/<id> -> Delete a product

@products_bp.route("/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT image FROM products WHERE id = %s",
            (product_id,)
        )

        row = cursor.fetchone()

        if row is None:
            cursor.close()
            conn.close()
            return jsonify({"error": "product not found"}), 404

        cursor.execute(
            "DELETE FROM products WHERE id = %s",
            (product_id,)
        )

        conn.commit()

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    # The product is gone, so its picture is not needed anymore
    remove_image_file(row[0])

    return jsonify({
        "message": "Product deleted successfully"
    }), 200


# POST /api/products/<id>/image -> Upload or replace a product's image
# Send it as form-data with the file in a field called "image"

@products_bp.route("/<int:product_id>/image", methods=["POST"])
def upload_product_image(product_id):
    file = request.files.get("image")

    if file is None or not file.filename:
        return jsonify({"error": "Choose an image file to upload"}), 400

    extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""

    if extension not in ALLOWED_IMAGE_TYPES:
        return jsonify({
            "error": "Image must be one of: " + ", ".join(sorted(ALLOWED_IMAGE_TYPES))
        }), 400

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT image FROM products WHERE id = %s",
            (product_id,)
        )

        row = cursor.fetchone()

        if row is None:
            cursor.close()
            conn.close()
            return jsonify({"error": "product not found"}), 404

        old_image = row[0]

        # Random file name, so two uploads never overwrite each other
        filename = f"{uuid.uuid4().hex}.{extension}"
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        file.save(os.path.join(UPLOAD_FOLDER, filename))

        cursor.execute(
            "UPDATE products SET image = %s WHERE id = %s",
            (filename, product_id)
        )

        conn.commit()

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    remove_image_file(old_image)

    return jsonify({
        "message": "Image uploaded successfully",
        "image": filename,
        "image_url": f"/uploads/products/{filename}"
    }), 200


# DELETE /api/products/<id>/image -> Remove a product's image

@products_bp.route("/<int:product_id>/image", methods=["DELETE"])
def delete_product_image(product_id):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT image FROM products WHERE id = %s",
            (product_id,)
        )

        row = cursor.fetchone()

        if row is None:
            cursor.close()
            conn.close()
            return jsonify({"error": "product not found"}), 404

        cursor.execute(
            "UPDATE products SET image = NULL WHERE id = %s",
            (product_id,)
        )

        conn.commit()

        cursor.close()
        conn.close()

    except Error as err:
        return jsonify({"error": f"Database error: {err}"}), 500

    remove_image_file(row[0])

    return jsonify({"message": "Image removed"}), 200
