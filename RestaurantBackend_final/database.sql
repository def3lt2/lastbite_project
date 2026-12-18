
-- Create Database
CREATE DATABASE IF NOT EXISTS resturant_db;
USE resturant_db;


-- Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role ENUM('customer', 'admin') DEFAULT 'customer',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- Products Table
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    price DECIMAL(10, 2) NOT NULL,
    category VARCHAR(50),
    is_available BOOLEAN DEFAULT TRUE,

    available_quantity INT NOT NULL DEFAULT 0,

    image VARCHAR(255) NULL,  -- file name inside uploads/products

    discount_start_time TIME DEFAULT '18:00:00',
    discount_end_time TIME DEFAULT '23:00:00',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- Orders Table
CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,

    items JSON NOT NULL,

    total_price DECIMAL(10, 2) NOT NULL DEFAULT 0,

    status ENUM(
        'pending',
        'preparing',
        'delivered',
        'cancelled'
    ) DEFAULT 'pending',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(id)
);
