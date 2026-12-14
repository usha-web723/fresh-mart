
from flask import Flask, render_template, request, redirect, url_for, session
from database import get_connection, initialize_database

app = Flask(__name__)
app.secret_key = "freshmart-development-key"

initialize_database()


@app.route("/")
def home():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    connection = get_connection()

    query = "SELECT * FROM Products WHERE stock > 0"
    params = []

    if search:
        query += " AND name LIKE ?"
        params.append(f"%{search}%")

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY product_id DESC"

    products = connection.execute(query, params).fetchall()

    categories = connection.execute(
        "SELECT DISTINCT category FROM Products ORDER BY category"
    ).fetchall()

    connection.close()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        selected_category=category,
        search=search
    )



@app.route("/add-to-cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    connection = get_connection()

    product = connection.execute(
        "SELECT * FROM Products WHERE product_id = ?",
        (product_id,)
    ).fetchone()

    connection.close()

    if product is None:
        return "Product not found in database.", 404

    if product["stock"] <= 0:
        return "This product is out of stock.", 400

    cart = session.get("cart", {})
    product_key = str(product_id)

    current_quantity = int(cart.get(product_key, 0))

    if current_quantity < product["stock"]:
        cart[product_key] = current_quantity + 1
        session["cart"] = cart
        session.modified = True

    print("CURRENT CART:", session.get("cart"))

    return redirect(url_for("cart"))



@app.route("/cart")
def cart():
    cart_items = []
    total = 0

    cart_data = session.get("cart", {})
    connection = get_connection()

    for product_id, quantity in cart_data.items():
        product = connection.execute(
            "SELECT * FROM Products WHERE product_id = ?",
            (int(product_id),)
        ).fetchone()

        if product:
            quantity = int(quantity)
            subtotal = product["price"] * quantity

            cart_items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal
            })

            total += subtotal

    connection.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )


@app.route("/update-cart/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    quantity = request.form.get("quantity", type=int)
    cart = session.get("cart", {})
    key = str(product_id)

    connection = get_connection()
    product = connection.execute(
        "SELECT stock FROM Products WHERE product_id = ?",
        (product_id,)
    ).fetchone()
    connection.close()

    if product and quantity is not None:
        if quantity <= 0:
            cart.pop(key, None)
        else:
            cart[key] = min(quantity, product["stock"])

    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/remove-from-cart/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart

    return redirect(url_for("cart"))
@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart_data = session.get("cart", {})

    if not cart_data:
        return redirect(url_for("cart"))

    connection = get_connection()
    cart_items = []
    total = 0

    for product_id, quantity in cart_data.items():
        product = connection.execute(
            "SELECT * FROM Products WHERE product_id = ?",
            (int(product_id),)
        ).fetchone()

        if product:
            quantity = int(quantity)

            if quantity > product["stock"]:
                connection.close()
                return "Not enough stock available. Please update your cart.", 400

            subtotal = product["price"] * quantity
            cart_items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()

        if not name or not phone or not address:
            connection.close()
            return "Please fill in all customer details.", 400

        if not phone.isdigit() or not 10 <= len(phone) <= 15:
            connection.close()
            return "Please enter a valid phone number.", 400

        try:
            cursor = connection.cursor()

            # Recheck stock before placing the order.
            for item in cart_items:
                current = cursor.execute(
                    "SELECT stock FROM Products WHERE product_id = ?",
                    (item["product"]["product_id"],)
                ).fetchone()

                if not current or current["stock"] < item["quantity"]:
                    raise ValueError("Insufficient stock. Please update your cart.")

            cursor.execute("""
                INSERT INTO Customers (name, phone, address)
                VALUES (?, ?, ?)
            """, (name, phone, address))

            customer_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO Orders (customer_id, total_amount, status)
                VALUES (?, ?, 'Pending')
            """, (customer_id, total))

            order_id = cursor.lastrowid

            for item in cart_items:
                product_id = item["product"]["product_id"]
                quantity = item["quantity"]
                price = item["product"]["price"]

                cursor.execute("""
                    INSERT INTO Order_Details
                    (order_id, product_id, quantity, price)
                    VALUES (?, ?, ?, ?)
                """, (order_id, product_id, quantity, price))

                cursor.execute("""
                    UPDATE Products
                    SET stock = stock - ?
                    WHERE product_id = ? AND stock >= ?
                """, (quantity, product_id, quantity))

                if cursor.rowcount != 1:
                    raise ValueError("Stock changed. Please try again.")

            connection.commit()
            session["cart"] = {}
            connection.close()

            return redirect(url_for("bill", order_id=order_id))

        except ValueError as error:
            connection.rollback()
            connection.close()
            return str(error), 400

        except Exception:
            connection.rollback()
            connection.close()
            app.logger.exception("Checkout failed")
            return "Unable to place order. Please try again.", 500

    connection.close()

    return render_template(
        "checkout.html",
        cart_items=cart_items,
        total=total
    )


@app.route("/bill/<int:order_id>")
def bill(order_id):
    connection = get_connection()

    order = connection.execute("""
        SELECT Orders.*, Customers.name, Customers.phone, Customers.address
        FROM Orders
        JOIN Customers ON Orders.customer_id = Customers.customer_id
        WHERE Orders.order_id = ?
    """, (order_id,)).fetchone()

    if not order:
        connection.close()
        return "Order not found.", 404

    items = connection.execute("""
        SELECT Products.name, Order_Details.quantity,
               Order_Details.price,
               (Order_Details.quantity * Order_Details.price) AS subtotal
        FROM Order_Details
        JOIN Products ON Order_Details.product_id = Products.product_id
        WHERE Order_Details.order_id = ?
    """, (order_id,)).fetchall()

    connection.close()

    return render_template("bill.html", order=order, items=items)


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        connection = get_connection()

        admin = connection.execute(
            "SELECT * FROM Admin WHERE username = ? AND password = ?",
            (username, password)
        ).fetchone()

        connection.close()

        if admin:
            session["admin_logged_in"] = True
            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password!"
        )

    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard")
def dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    connection = get_connection()

    total_products = connection.execute(
        "SELECT COUNT(*) FROM Products"
    ).fetchone()[0]

    total_orders = connection.execute(
        "SELECT COUNT(*) FROM Orders"
    ).fetchone()[0]

    total_sales = connection.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM Orders"
    ).fetchone()[0]

    low_stock = connection.execute(
        "SELECT COUNT(*) FROM Products WHERE stock < 10"
    ).fetchone()[0]

    orders = connection.execute("""
        SELECT Orders.order_id, Customers.name,
               Orders.order_date, Orders.total_amount, Orders.status
        FROM Orders
        JOIN Customers ON Orders.customer_id = Customers.customer_id
        ORDER BY Orders.order_id DESC
    """).fetchall()

    products = connection.execute(
        "SELECT * FROM Products ORDER BY product_id DESC"
    ).fetchall()

    connection.close()

    return render_template(
        "dashboard.html",
        total_products=total_products,
        total_orders=total_orders,
        total_sales=total_sales,
        low_stock=low_stock,
        orders=orders,
        products=products
    )
@app.route("/admin/add-product", methods=["POST"])
def add_product():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    try:
        price = float(request.form.get("price", ""))
        stock = int(request.form.get("stock", ""))

        if not name or not category or price <= 0 or stock < 0:
            raise ValueError

        connection = get_connection()
        connection.execute("""
            INSERT INTO Products (name, category, price, stock, image)
            VALUES (?, ?, ?, ?, '')
        """, (name, category, price, stock))

        connection.commit()
        connection.close()

    except ValueError:
        return "Please enter a valid name, category, price, and stock.", 400

    return redirect(url_for("dashboard") + "#products")


@app.route("/admin/delete-product/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    connection = get_connection()

    # Preserve products already used in orders.
    used = connection.execute(
        "SELECT COUNT(*) FROM Order_Details WHERE product_id = ?",
        (product_id,)
    ).fetchone()[0]

    if used:
        connection.close()
        return "This product belongs to an existing order. Update its stock instead of deleting it.", 400

    connection.execute(
        "DELETE FROM Products WHERE product_id = ?",
        (product_id,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("dashboard") + "#products")


@app.route("/admin/update-order/<int:order_id>", methods=["POST"])
def update_order_status(order_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    status = request.form.get("status", "")

    allowed_statuses = {
        "Pending", "Processing", "Completed", "Cancelled"
    }

    if status not in allowed_statuses:
        return "Invalid order status.", 400

    connection = get_connection()

    connection.execute(
        "UPDATE Orders SET status = ? WHERE order_id = ?",
        (status, order_id)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("dashboard") + "#orders")

if __name__ == "__main__":
    app.run(debug=True)