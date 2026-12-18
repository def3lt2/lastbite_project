
import json
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from flask import Blueprint, jsonify, request
from mysql.connector import Error

from db import get_connection


orders_bp = Blueprint("orders", __name__)


# ==========================================
# Helper Functions
# ==========================================

def close_connection(conn, cursor):
    if cursor:
        cursor.close()

    if conn:
        conn.close()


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

    return time(18, 0)


def get_discounted_price(price, start_time, end_time):
    now = datetime.now().time()

    start_time = convert_to_time(start_time)
    end_time = convert_to_time(end_time)

    original_price = Decimal(str(price))

    if start_time <= now < end_time:
        discounted_price = (
            original_price * Decimal("0.50")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return original_price, discounted_price, 50, True

    return original_price, original_price, 0, False


def parse_items(items):
    if isinstance(items, str):
        return json.loads(items)

    if isinstance(items, list):
        return items

    return []


# ==========================================
# 1. Create Order
# POST /api/orders
# ==========================================

def create_order(user_id, items):

    conn = None
    cursor = None

    try:
        if type(user_id) is not int or user_id <= 0:
            return False, "Invalid user ID!"

        if not isinstance(items, list) or len(items) == 0:
            return False, "Order must contain at least one product!"

        product_ids = []

        for item in items:

            if not isinstance(item, dict):
                return False, "Invalid order item!"

            product_id = item.get("product_id")
            quantity = item.get("quantity")

            if type(product_id) is not int or product_id <= 0:
                return False, "Invalid product ID!"

            if type(quantity) is not int or quantity <= 0:
                return False, "Invalid quantity!"

            if product_id in product_ids:
                return False, "Duplicate products are not allowed!"

            product_ids.append(product_id)

        conn = get_connection()
        cursor = conn.cursor()

        total_price = Decimal("0.00")
        order_products = []

        # Check user
        cursor.execute(
            "SELECT id FROM users WHERE id = %s",
            (user_id,)
        )

        if cursor.fetchone() is None:
            conn.rollback()
            return False, "User not found!"

        # Get products and lock their rows
        for item in items:

            product_id = item["product_id"]
            quantity = item["quantity"]

            cursor.execute("""
                SELECT
                    id,
                    name,
                    price,
                    is_available,
                    available_quantity,
                    discount_start_time,
                    discount_end_time
                FROM products
                WHERE id = %s
                FOR UPDATE
            """, (product_id,))

            product = cursor.fetchone()

            if product is None:
                conn.rollback()
                return False, f"Product {product_id} not found!"

            product_name = product[1]
            price = product[2]
            is_available = product[3]
            available_quantity = product[4]

            if not is_available:
                conn.rollback()
                return False, f"Product {product_id} is unavailable!"

            if available_quantity < quantity:
                conn.rollback()
                return False, (
                    f"Not enough quantity for product {product_id}!"
                )

            # Apply 50% discount when active
            original_price, final_price, discount_percentage, discount_active = (
                get_discounted_price(
                    price,
                    product[5],
                    product[6]
                )
            )

            subtotal = final_price * quantity
            total_price += subtotal

            order_products.append({
                "product_id": product_id,
                "product_name": product_name,
                "quantity": quantity,
                "price": float(final_price),
                "original_price": float(original_price),
                "discount_percentage": discount_percentage,
                "discount_active": discount_active,
                "subtotal": float(subtotal)
            })

            # Reduce available stock
            cursor.execute("""
                UPDATE products
                SET available_quantity = available_quantity - %s
                WHERE id = %s
            """, (quantity, product_id))

        # Save complete order items inside orders table
        items_json = json.dumps(order_products)

        cursor.execute("""
            INSERT INTO orders
                (user_id, items, total_price, status)
            VALUES (%s, %s, %s, 'pending')
        """, (user_id, items_json, total_price))

        order_id = cursor.lastrowid

        conn.commit()

        return True, {
            "message": "Order created successfully!",
            "order_id": order_id,
            "total_price": float(total_price),
            "items": order_products
        }

    except Exception as e:

        if conn:
            conn.rollback()

        return False, str(e)

    finally:
        close_connection(conn, cursor)


# ==========================================
# 2. Get User Orders
# GET /api/orders/user/<user_id>
# ==========================================

def get_user_orders(user_id):

    conn = None
    cursor = None

    try:
        if type(user_id) is not int or user_id <= 0:
            return False, "Invalid user ID!"

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id,
                user_id,
                items,
                total_price,
                status,
                created_at
            FROM orders
            WHERE user_id = %s
            ORDER BY id DESC
        """, (user_id,))

        orders = cursor.fetchall()

        result = []

        for order in orders:

            order_items = parse_items(order[2])

            result.append({
                "order_id": order[0],
                "user_id": order[1],
                "total_price": float(order[3]),
                "status": order[4],
                "created_at": str(order[5]),
                "items": order_items
            })

        return True, result

    except Exception as e:
        return False, str(e)

    finally:
        close_connection(conn, cursor)


# ==========================================
# 3. Cancel Order
# DELETE /api/orders/<order_id>
# ==========================================

def cancel_order(user_id, order_id):

    conn = None
    cursor = None

    try:
        if type(user_id) is not int or user_id <= 0:
            return False, "Invalid user ID!"

        if type(order_id) is not int or order_id <= 0:
            return False, "Invalid order ID!"

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT status, items
            FROM orders
            WHERE id = %s AND user_id = %s
            FOR UPDATE
        """, (order_id, user_id))

        order = cursor.fetchone()

        if order is None:
            conn.rollback()
            return False, "Order not found!"

        status = order[0]

        if status != "pending":
            conn.rollback()
            return False, "This order cannot be cancelled!"

        order_items = parse_items(order[1])

        # Restore quantities to stock
        for item in order_items:

            cursor.execute("""
                UPDATE products
                SET available_quantity = available_quantity + %s
                WHERE id = %s
            """, (
                item["quantity"],
                item["product_id"]
            ))

        cursor.execute("""
            UPDATE orders
            SET status = 'cancelled'
            WHERE id = %s AND user_id = %s
        """, (order_id, user_id))

        conn.commit()

        return True, "Order cancelled successfully!"

    except Exception as e:

        if conn:
            conn.rollback()

        return False, str(e)

    finally:
        close_connection(conn, cursor)


# ==========================================
# 4. Edit Order Item
# PUT /api/orders/items/<order_id>
# Body: user_id, product_id, new_quantity
# ==========================================

def edit_order(user_id, order_id, product_id, new_quantity):

    conn = None
    cursor = None

    try:
        if type(user_id) is not int or user_id <= 0:
            return False, "Invalid user ID!"

        if type(order_id) is not int or order_id <= 0:
            return False, "Invalid order ID!"

        if type(product_id) is not int or product_id <= 0:
            return False, "Invalid product ID!"

        if type(new_quantity) is not int or new_quantity <= 0:
            return False, "Invalid quantity!"

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT status, items
            FROM orders
            WHERE id = %s AND user_id = %s
            FOR UPDATE
        """, (order_id, user_id))

        order = cursor.fetchone()

        if order is None:
            conn.rollback()
            return False, "Order not found!"

        if order[0] != "pending":
            conn.rollback()
            return False, "This order cannot be edited!"

        order_items = parse_items(order[1])

        selected_item = None

        for item in order_items:
            if item["product_id"] == product_id:
                selected_item = item
                break

        if selected_item is None:
            conn.rollback()
            return False, "Product not found in this order!"

        old_quantity = selected_item["quantity"]
        difference = new_quantity - old_quantity

        if difference > 0:

            # Check available stock before increasing quantity
            cursor.execute("""
                SELECT available_quantity
                FROM products
                WHERE id = %s
                FOR UPDATE
            """, (product_id,))

            product = cursor.fetchone()

            if product is None:
                conn.rollback()
                return False, "Product not found!"

            if product[0] < difference:
                conn.rollback()
                return False, "Not enough quantity available!"

            cursor.execute("""
                UPDATE products
                SET available_quantity = available_quantity - %s
                WHERE id = %s
            """, (difference, product_id))

        elif difference < 0:

            # Return unused quantity to stock
            cursor.execute("""
                UPDATE products
                SET available_quantity = available_quantity + %s
                WHERE id = %s
            """, (-difference, product_id))

        # Update item quantity
        selected_item["quantity"] = new_quantity

        # Keep the original booking price
        selected_item["subtotal"] = float(
            Decimal(str(selected_item["price"])) * new_quantity
        )

        # Recalculate total order price
        new_total = sum(
            Decimal(str(item["price"])) * item["quantity"]
            for item in order_items
        )

        cursor.execute("""
            UPDATE orders
            SET items = %s, total_price = %s
            WHERE id = %s
        """, (
            json.dumps(order_items),
            new_total,
            order_id
        ))

        conn.commit()

        return True, "Order updated successfully!"

    except Exception as e:

        if conn:
            conn.rollback()

        return False, str(e)

    finally:
        close_connection(conn, cursor)


# ==========================================
# 5. Update Order Status (Admin)
# PUT /api/orders/<order_id>/status
# ==========================================

def update_order_status(order_id, new_status):

    conn = None
    cursor = None

    try:
        if type(order_id) is not int or order_id <= 0:
            return False, "Invalid order ID!"

        allowed_statuses = [
            "pending",
            "preparing",
            "delivered",
            "cancelled"
        ]

        if new_status not in allowed_statuses:
            return False, "Invalid order status!"

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT status, items
            FROM orders
            WHERE id = %s
            FOR UPDATE
        """, (order_id,))

        order = cursor.fetchone()

        if order is None:
            conn.rollback()
            return False, "Order not found!"

        old_status = order[0]

        if old_status == "cancelled" and new_status != "cancelled":
            conn.rollback()
            return False, "Cancelled orders cannot be reactivated!"

        # Restore stock only once when order becomes cancelled
        if new_status == "cancelled" and old_status != "cancelled":

            order_items = parse_items(order[1])

            for item in order_items:

                cursor.execute("""
                    UPDATE products
                    SET available_quantity = available_quantity + %s
                    WHERE id = %s
                """, (
                    item["quantity"],
                    item["product_id"]
                ))

        cursor.execute("""
            UPDATE orders
            SET status = %s
            WHERE id = %s
        """, (new_status, order_id))

        conn.commit()

        return True, "Order status updated successfully!"

    except Exception as e:

        if conn:
            conn.rollback()

        return False, str(e)

    finally:
        close_connection(conn, cursor)


# ==========================================
# API ROUTES
# ==========================================

@orders_bp.route("", methods=["GET"])
def orders_home():
    return jsonify({
        "message": "Orders module is ready"
    }), 200


# ==========================================
# 1. Create Order
# POST /api/orders
# ==========================================

@orders_bp.route("", methods=["POST"])
def create_order_route():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON data!"
        }), 400

    user_id = data.get("user_id")
    items = data.get("items")

    success, result = create_order(user_id, items)

    if not success:
        return jsonify({
            "success": False,
            "message": result
        }), 400

    return jsonify({
        "success": True,
        "data": result
    }), 201


# ==========================================
# 2. Get User Orders
# GET /api/orders/user/<user_id>
# ==========================================

@orders_bp.route("/user/<int:user_id>", methods=["GET"])
def get_user_orders_route(user_id):

    success, result = get_user_orders(user_id)

    if not success:
        return jsonify({
            "success": False,
            "message": result
        }), 400

    return jsonify({
        "success": True,
        "data": result
    }), 200


# ==========================================
# 3. Cancel Order
# DELETE /api/orders/<order_id>
# ==========================================

@orders_bp.route("/<int:order_id>", methods=["DELETE"])
def cancel_order_route(order_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON data!"
        }), 400

    user_id = data.get("user_id")

    success, result = cancel_order(user_id, order_id)

    if not success:
        return jsonify({
            "success": False,
            "message": result
        }), 400

    return jsonify({
        "success": True,
        "message": result
    }), 200


# ==========================================
# 4. Edit Order Item
# PUT /api/orders/items/<order_id>
# ==========================================

@orders_bp.route("/items/<int:order_id>", methods=["PUT"])
def edit_order_route(order_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON data!"
        }), 400

    user_id = data.get("user_id")
    product_id = data.get("product_id")
    new_quantity = data.get("new_quantity")

    success, result = edit_order(
        user_id,
        order_id,
        product_id,
        new_quantity
    )

    if not success:
        return jsonify({
            "success": False,
            "message": result
        }), 400

    return jsonify({
        "success": True,
        "message": result
    }), 200


# ==========================================
# 5. Update Order Status (Admin)
# PUT /api/orders/<order_id>/status
# ==========================================

@orders_bp.route("/<int:order_id>/status", methods=["PUT"])
def update_order_status_route(order_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON data!"
        }), 400

    new_status = data.get("status")

    success, result = update_order_status(
        order_id,
        new_status
    )

    if not success:
        return jsonify({
            "success": False,
            "message": result
        }), 400

    return jsonify({
        "success": True,
        "message": result
    }), 200
