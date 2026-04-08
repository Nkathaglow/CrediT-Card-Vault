-- Create Database
CREATE DATABASE IF NOT EXISTS CreditCardVault;
USE CreditCardVault;

-- Table for User Authentication (Roles: admin, merchant, support)
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash CHAR(64) NOT NULL, -- SHA-256 results in 64 hex characters
    role ENUM('admin', 'merchant', 'support') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table for Public Customer Information
CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- card_number and cvv are stored as BLOB/VARBINARY for AES encryption
CREATE TABLE card_vault (
    vault_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    card_type VARCHAR(20),
    encrypted_card_number VARBINARY(255) NOT NULL,
    encrypted_cvv VARBINARY(255) NOT NULL,
    expiry_date DATE NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

-- Setting a session-level encryption key (In a real app, this would be handled via backend variables)
SET @vault_key = 'my_super_secret_encryption_key';

-- Insert Users with SHA-2 Hashing
INSERT INTO users (username, password_hash, role) VALUES 
('admin_user', SHA2('AdminPass123!', 256), 'admin'),
('clerk_bob', SHA2('MerchantPass456!', 256), 'merchant'),
('support_alice', SHA2('SupportPass789!', 256), 'support');

-- Insert Customer and Encrypted Card Data
INSERT INTO customers (full_name, email, phone) 
VALUES ('John Doe', 'john.doe@example.com', '+254712345678');

INSERT INTO card_vault (customer_id, card_type, encrypted_card_number, encrypted_cvv, expiry_date)
VALUES (
    1, 
    'Visa', 
    AES_ENCRYPT('4111222233334444', @vault_key), 
    AES_ENCRYPT('123', @vault_key), 
    '2028-12-31'
);

-- View 1: Public Information (Accessible by Support)
CREATE VIEW view_public_customer_info AS
SELECT customer_id, full_name, email, phone 
FROM customers;

-- View 2: Billing Summary (Accessible by Merchant - Masked Card Number)
CREATE VIEW view_billing_summary AS
SELECT 
    c.full_name, 
    cv.card_type, 
    CONCAT('****-****-****-', RIGHT(CAST(AES_DECRYPT(cv.encrypted_card_number, 'my_super_secret_encryption_key') AS CHAR), 4)) AS masked_card,
    cv.expiry_date
FROM customers c
JOIN card_vault cv ON c.customer_id = cv.customer_id;

-- View 3: Admin Audit View (Full access to metadata)
CREATE VIEW view_admin_vault_audit AS
SELECT 
    v.vault_id,
    c.full_name,
    v.card_type,
    v.expiry_date,
    c.created_at AS customer_since
FROM card_vault v
JOIN customers c ON v.customer_id = c.customer_id;

SELECT 
    c.full_name,
    CAST(AES_DECRYPT(cv.encrypted_card_number, @vault_key) AS CHAR) as decrypted_card,
    CAST(AES_DECRYPT(cv.encrypted_cvv, @vault_key) AS CHAR) as decrypted_cvv
FROM customers c
JOIN card_vault cv ON c.customer_id = cv.customer_id
WHERE c.email = 'john.doe@example.com';