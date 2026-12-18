"""
Brings an older resturant_db up to date with database.sql.

Run once:  python migrate_db.py   (safe to run again - it only adds what is missing)

- products: adds discount_start_time / discount_end_time and image
- orders:   adds the items JSON column and fills it from the old order_items table
Nothing is dropped.
"""
import json

from db import get_connection


def column_exists(cursor, table, column):
    cursor.execute(f"SHOW COLUMNS FROM {table} LIKE %s", (column,))
    return cursor.fetchone() is not None


def table_exists(cursor, table):
    cursor.execute("SHOW TABLES LIKE %s", (table,))
    return cursor.fetchone() is not None


def migrate():
    conn = get_connection()
    cursor = conn.cursor()

    if not column_exists(cursor, "products", "discount_start_time"):
        cursor.execute("ALTER TABLE products ADD COLUMN discount_start_time TIME DEFAULT '18:00:00'")
        print("Added products.discount_start_time")

    if not column_exists(cursor, "products", "discount_end_time"):
        cursor.execute("ALTER TABLE products ADD COLUMN discount_end_time TIME DEFAULT '23:00:00'")
        print("Added products.discount_end_time")

    if not column_exists(cursor, "products", "image"):
        cursor.execute("ALTER TABLE products ADD COLUMN image VARCHAR(255) NULL AFTER available_quantity")
        print("Added products.image")

    if not column_exists(cursor, "orders", "items"):
        cursor.execute("ALTER TABLE orders ADD COLUMN items JSON NULL AFTER user_id")
        print("Added orders.items")

    # Fill items for orders that don't have them yet, using the old order_items table
    if table_exists(cursor, "order_items"):
        cursor.execute("SELECT id FROM orders WHERE items IS NULL")
        order_ids = [row[0] for row in cursor.fetchall()]

        for order_id in order_ids:
            cursor.execute("""
                SELECT oi.product_id, p.name, oi.quantity, oi.price
                FROM order_items oi
                LEFT JOIN products p ON p.id = oi.product_id
                WHERE oi.order_id = %s
            """, (order_id,))

            items = []
            for product_id, name, quantity, price in cursor.fetchall():
                items.append({
                    "product_id": product_id,
                    "product_name": name or f"Product #{product_id}",
                    "quantity": quantity,
                    "price": float(price),
                    "original_price": float(price),
                    "discount_percentage": 0,
                    "discount_active": False,
                    "subtotal": float(price) * quantity,
                })

            cursor.execute("UPDATE orders SET items = %s WHERE id = %s", (json.dumps(items), order_id))
            print(f"Filled items for order #{order_id} ({len(items)} item(s))")

    # Any order still without items gets an empty list
    cursor.execute("UPDATE orders SET items = '[]' WHERE items IS NULL")

    conn.commit()
    cursor.close()
    conn.close()
    print("Database is up to date.")


if __name__ == "__main__":
    migrate()
