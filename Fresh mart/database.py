
import sqlite3

DATABASE = "freshmart.db"


def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    # 1. Admin table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Admin (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    # 2. Products table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            image TEXT
        )
    """)

    # 3. Customers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Customers (
            customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL
        )
    """)

    # 4. Orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (customer_id)
                REFERENCES Customers(customer_id)
        )
    """)

    # 5. Order details table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Order_Details (
            detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES Orders(order_id),
            FOREIGN KEY (product_id) REFERENCES Products(product_id)
        )
    """)

    # Create default shopkeeper account
    cursor.execute("""
        INSERT OR IGNORE INTO Admin (username, password)
        VALUES (?, ?)
    """, ("admin", "freshmart123"))

    # Add sample grocery products if the table is empty
    cursor.execute("SELECT COUNT(*) FROM Products")
    product_count = cursor.fetchone()[0]

    if product_count == 0:
        products = [
            ("Fresh Apples", "Fruits", 120, 30, "apples.jpg"),
            ("Bananas", "Fruits", 60, 40, "bananas.jpg"),
            ("Fresh Tomatoes", "Vegetables", 40, 35, "tomatoes.jpg"),
            ("Potatoes", "Vegetables", 30, 50, "potatoes.jpg"),
            ("Fresh Milk", "Dairy", 30, 25, "milk.jpg"),
            ("Brown Bread", "Bakery", 45, 20, "bread.jpg"),
            ("Eggs", "Dairy", 70, 30, "eggs.jpg"),
            ("Orange Juice", "Beverages", 90, 15, "juice.jpg")
        ]

        cursor.executemany("""
            INSERT INTO Products (name, category, price, stock, image)
            VALUES (?, ?, ?, ?, ?)
        """, products)

    connection.commit()
    connection.close()


if __name__ == "__main__":
    initialize_database()
    print("FreshMart database created successfully!")
    print("All five tables are ready.")
    print("Sample grocery products added.")
