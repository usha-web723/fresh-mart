import sqlite3

connection = sqlite3.connect("freshmart.db")
cursor = connection.cursor()

image_updates = {
    "Fresh Apples": "apples.png",
    "Bananas": "bananas.png",
    "Fresh Tomatoes": "tomatoes.png",
    "Potatoes": "potatoes.png",
    "Fresh Milk": "milk.png",
    "Brown Bread": "bread.png",
    "Eggs": "eggs.png",
    "Orange Juice": "orange_juice.png",
}

for product_name, image_filename in image_updates.items():
    cursor.execute(
        "UPDATE Products SET image = ? WHERE name = ?",
        (image_filename, product_name)
    )

connection.commit()
connection.close()

print("Product image filenames updated successfully!")