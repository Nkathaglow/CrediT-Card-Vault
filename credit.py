import mysql.connector as mysql # Required: pip install mysql-connector-python
import hashlib
import os
from flask import Flask, render_template, request, redirect, session, flash
from jinja2 import DictLoader

# --- CONFIGURATION ---
app = Flask(__name__)
app.secret_key = 'super-secret-session-key' 

# Determine if we are running on PythonAnywhere
IS_PYTHONANYWHERE = 'PYTHONANYWHERE_DOMAIN' in os.environ

if IS_PYTHONANYWHERE:
    # PythonAnywhere MySQL Settings (Update these after creating your DB on PA)
    # Replace 'yourusername' with your actual PythonAnywhere username
    DB_CONFIG = {
        "host": "yourusername.mysql.pythonanywhere-services.com",
        "user": "yourusername",
        "password": "your_db_password", # The password you set in the PA Database tab
        "database": "yourusername$creditcardvault"
    }
else:
    # Local XAMPP MySQL Settings
    DB_CONFIG = {
        "host": "localhost",
        "user": "root",
        "password": "", 
        "database": "creditcardvault"
    }

# --- DATABASE HELPER FUNCTIONS ---
def get_db_connection():
    try:
        conn = mysql.connect(**DB_CONFIG)
        return conn
    except mysql.Error as err:
        print(f"Connection Error: {err}")
        return None

def init_db():
    """Initializes the MySQL database with 3NF tables and Required Views."""
    print("Attempting to initialize database tables and views...")
    conn = get_db_connection()
    if not conn:
        print("Could not connect to MySQL. Is the server running?")
        return
    
    cursor = conn.cursor()
    
    # 1. 3NF Table Schema
    tables = [
        '''
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(64) NOT NULL,
            role ENUM('admin', 'merchant', 'support', 'customer') NOT NULL
        )
        ''',
        '''
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            phone VARCHAR(20)
        )
        ''',
        '''
        CREATE TABLE IF NOT EXISTS card_vault (
            vault_id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            card_type VARCHAR(20),
            encrypted_card_number VARBINARY(255) NOT NULL,
            expiry_date DATE NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
        )
        '''
    ]
    
    # 2. Mandatory SQL Views (Phase 2 - Requirement d)
    views = [
        "DROP VIEW IF EXISTS view_public_info",
        "CREATE VIEW view_public_info AS SELECT customer_id, full_name, phone FROM customers",
        
        "DROP VIEW IF EXISTS view_merchant_billing",
        "CREATE VIEW view_merchant_billing AS SELECT c.full_name, cv.card_type, RIGHT(CAST(AES_DECRYPT(cv.encrypted_card_number, 'my_secret_key') AS CHAR), 4) as masked_card FROM customers c JOIN card_vault cv ON c.customer_id = cv.customer_id",
        
        "DROP VIEW IF EXISTS view_admin_audit",
        "CREATE VIEW view_admin_audit AS SELECT c.full_name, c.email, cv.card_type, cv.expiry_date FROM customers c JOIN card_vault cv ON c.customer_id = cv.customer_id"
    ]
    
    try:
        for table in tables:
            cursor.execute(table)
        for view in views:
            cursor.execute(view)
        
        # Add default users (Password: Admin123)
        hashed_pw = hashlib.sha256("Admin123".encode()).hexdigest()
        cursor.execute('INSERT IGNORE INTO users (username, password_hash, role) VALUES (%s, %s, %s)', 
                     ('admin', hashed_pw, 'admin'))
        cursor.execute('INSERT IGNORE INTO users (username, password_hash, role) VALUES (%s, %s, %s)', 
                     ('merchant_bob', hashed_pw, 'merchant'))
        conn.commit()
        print("Database tables and views verified/created successfully!")
    except Exception as e:
        print(f"Setup error: {e}")
    finally:
        cursor.close()
        conn.close()

# --- HTML TEMPLATES ---
LAYOUT = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Credit Card Vault</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-100 min-h-screen">
    <nav class="bg-blue-900 text-white p-4 shadow-xl">
        <div class="container mx-auto flex justify-between items-center">
            <h1 class="text-xl font-bold flex items-center gap-2">
                <a href="/">🛡️ SecureVault Pro</a>
            </h1>
            <div class="flex items-center gap-4">
                {% if session.user_id %}
                    <span class="text-sm bg-blue-800 px-3 py-1 rounded-full">
                        {{ session.username }} ({{ session.role|upper }})
                    </span>
                    <a href="/logout" class="text-sm hover:underline text-red-300">Logout</a>
                {% else %}
                    <a href="/login" class="text-sm hover:underline">Login</a>
                    <a href="/register" class="text-sm bg-blue-700 px-3 py-1 rounded hover:bg-blue-600">Register</a>
                {% endif %}
            </div>
        </div>
    </nav>
    <main class="container mx-auto mt-8 p-4">
        {% with messages = get_flashed_messages() %}
          {% if messages %}
            {% for message in messages %}
              <div class="bg-blue-100 border-l-4 border-blue-500 text-blue-700 p-4 mb-6 shadow-sm" role="alert">
                {{ message }}
              </div>
            {% endfor %}
          {% endif %}
        {% endwith %}
        {% block content %}{% endblock %}
    </main>
</body>
</html>
"""

LOGIN_PAGE = """
{% extends "layout" %}
{% block content %}
<div class="max-w-md mx-auto mt-12 bg-white p-10 rounded-xl shadow-2xl">
    <div class="text-center mb-8">
        <h2 class="text-3xl font-extrabold text-gray-800">Welcome Back</h2>
        <p class="text-gray-500 mt-2">Sign in to access the vault</p>
    </div>
    <form method="POST">
        <div class="mb-5">
            <label class="block text-gray-700 font-semibold mb-2">Username</label>
            <input type="text" name="username" class="w-full p-3 border border-gray-300 rounded-lg outline-none" required>
        </div>
        <div class="mb-8">
            <label class="block text-gray-700 font-semibold mb-2">Password</label>
            <input type="password" name="password" class="w-full p-3 border border-gray-300 rounded-lg outline-none" required>
        </div>
        <button type="submit" class="w-full bg-blue-700 text-white font-bold py-3 rounded-lg hover:bg-blue-800 transition shadow-lg">
            Unlock Vault
        </button>
    </form>
    <p class="mt-6 text-center text-sm text-gray-600">
        Don't have an account? <a href="/register" class="text-blue-600 font-bold hover:underline">Register here</a>
    </p>
</div>
{% endblock %}
"""

REGISTER_PAGE = """
{% extends "layout" %}
{% block content %}
<div class="max-w-md mx-auto mt-12 bg-white p-10 rounded-xl shadow-2xl">
    <div class="text-center mb-8">
        <h2 class="text-3xl font-extrabold text-gray-800">Create Account</h2>
        <p class="text-gray-500 mt-2">Join the SecureVault network</p>
    </div>
    <form method="POST">
        <div class="mb-4">
            <label class="block text-gray-700 font-semibold mb-2">Username (Email for customers)</label>
            <input type="text" name="username" class="w-full p-3 border border-gray-300 rounded-lg outline-none" placeholder="e.g. john@doe.com" required>
        </div>
        <div class="mb-4">
            <label class="block text-gray-700 font-semibold mb-2">Password</label>
            <input type="password" name="password" class="w-full p-3 border border-gray-300 rounded-lg outline-none" required>
        </div>
        <div class="mb-8">
            <label class="block text-gray-700 font-semibold mb-2">Assign Role</label>
            <select name="role" class="w-full p-3 border border-gray-300 rounded-lg outline-none bg-white" required>
                <option value="customer">Customer (Add/View My Cards)</option>
                <option value="merchant">Merchant (Store & Masked View)</option>
                <option value="support">Support (Public Info Only)</option>
                <option value="admin">Administrator (Full Access)</option>
            </select>
        </div>
        <button type="submit" class="w-full bg-green-600 text-white font-bold py-3 rounded-lg hover:bg-green-700 transition shadow-lg">
            Complete Registration
        </button>
    </form>
    <p class="mt-6 text-center text-sm text-gray-600">
        Already have an account? <a href="/login" class="text-blue-600 font-bold hover:underline">Login</a>
    </p>
</div>
{% endblock %}
"""

DASHBOARD = """
{% extends "layout" %}
{% block content %}
<div class="flex flex-col lg:flex-row gap-8">
    <!-- Action Sidebar -->
    {% if session.role in ['admin', 'merchant', 'customer'] %}
    <div class="lg:w-1/3 bg-white p-6 rounded-xl shadow-md h-fit">
        <h3 class="text-xl font-bold mb-6 text-gray-800 flex items-center gap-2">
            <span class="text-green-500">➕</span> Vault New Card
        </h3>
        <form action="/add_card" method="POST" class="space-y-4">
            <div>
                <label class="block text-sm font-medium text-gray-600">Customer Full Name</label>
                <input type="text" name="name" class="w-full p-2 border rounded-md" required>
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-600">Email Address</label>
                {% if session.role == 'customer' %}
                    <input type="email" name="email" value="{{ session.username }}" class="w-full p-2 border rounded-md bg-gray-100 cursor-not-allowed" readonly>
                {% else %}
                    <input type="email" name="email" class="w-full p-2 border rounded-md" required>
                {% endif %}
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-600">Card Number</label>
                <input type="text" name="card" class="w-full p-2 border rounded-md" placeholder="16-digit number" required>
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-600">Expiry Date</label>
                <input type="date" name="expiry" class="w-full p-2 border rounded-md" required>
            </div>
            <button class="w-full bg-green-600 text-white font-bold py-2 rounded-md hover:bg-green-700 transition">
                Securely Store (AES Encrypt)
            </button>
        </form>
    </div>
    {% endif %}

    <div class="flex-1 bg-white p-6 rounded-xl shadow-md">
        <h3 class="text-xl font-bold mb-6 text-gray-800">
            {% if session.role == 'customer' %} My Vaulted Cards {% else %} System Records {% endif %}
        </h3>
        <div class="overflow-x-auto">
            <table class="w-full text-left">
                <thead class="bg-gray-50">
                    <tr class="text-gray-500 uppercase text-xs font-bold border-b">
                        <th class="px-4 py-3">User/Email</th>
                        <th class="px-4 py-3">Financial Data Status</th>
                        <th class="px-4 py-3 text-right">Actions</th>
                    </tr>
                </thead>
                <tbody class="divide-y">
                    {% if not data %}
                    <tr><td colspan="3" class="text-center py-10 text-gray-400">No records found.</td></tr>
                    {% endif %}
                    {% for row in data %}
                    <tr class="hover:bg-gray-50 transition">
                        <td class="px-4 py-4">
                            <div class="font-semibold text-gray-800">{{ row.full_name }}</div>
                            <div class="text-xs text-gray-400">{{ row.email }}</div>
                        </td>
                        <td class="px-4 py-4">
                            {% if session.role == 'support' %}
                                <span class="px-2 py-1 bg-gray-100 text-gray-500 rounded text-xs uppercase">Encrypted</span>
                            {% elif session.role == 'merchant' %}
                                <div class="flex items-center gap-2">
                                    <span class="font-mono text-gray-700">•••• •••• •••• {{ row.card_last4 }}</span>
                                    <span class="text-[10px] bg-blue-100 text-blue-700 px-1 rounded">MASKED</span>
                                </div>
                            {% else %}
                                <div class="flex flex-col">
                                    <span class="font-mono text-red-600 font-bold tracking-widest">{{ row.decrypted_card }}</span>
                                    <span class="text-[10px] text-red-400 uppercase">AES_DECRYPTED</span>
                                </div>
                            {% endif %}
                        </td>
                        <td class="px-4 py-4 text-right">
                             {% if session.role in ['admin', 'merchant'] %}
                                <form action="/invoice" method="POST" class="inline">
                                    <input type="hidden" name="email" value="{{ row.email }}">
                                    <button class="text-xs font-bold text-blue-600 border border-blue-600 px-2 py-1 rounded hover:bg-blue-600 hover:text-white transition">Invoice</button>
                                </form>
                             {% else %}
                                <span class="text-xs text-gray-400 italic">No Actions</span>
                             {% endif %}
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>
{% endblock %}
"""

app.jinja_loader = DictLoader({
    'layout': LAYOUT,
    'login': LOGIN_PAGE,
    'register': REGISTER_PAGE,
    'dashboard': DASHBOARD
})

# --- ROUTES ---
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect('/login')
    
    conn = get_db_connection()
    if not conn: return "Database connection lost."
    
    cursor = conn.cursor(dictionary=True)
    
    base_query = '''
        SELECT c.full_name, c.email, cv.card_type, 
               CAST(AES_DECRYPT(cv.encrypted_card_number, 'my_secret_key') AS CHAR) as decrypted_card,
               RIGHT(CAST(AES_DECRYPT(cv.encrypted_card_number, 'my_secret_key') AS CHAR), 4) as card_last4 
        FROM customers c 
        JOIN card_vault cv ON c.customer_id = cv.customer_id
    '''
    
    if session['role'] == 'customer':
        cursor.execute(base_query + " WHERE c.email = %s", (session['username'],))
    else:
        cursor.execute(base_query)
        
    data = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('dashboard', data=data)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        hashed_input = hashlib.sha256(password.encode()).hexdigest()
        
        conn = get_db_connection()
        if not conn: return "Database connection error."
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM users WHERE username = %s AND password_hash = %s', 
                     (username, hashed_input))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user:
            session['user_id'] = user['user_id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f"Welcome, {username}!")
            return redirect('/')
        else:
            flash("Authentication failed.")
            
    return render_template('login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')
        hashed_pw = hashlib.sha256(password.encode()).hexdigest()
        
        conn = get_db_connection()
        if not conn: return "Database connection error."
        
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)', 
                         (username, hashed_pw, role))
            conn.commit()
            flash("Registration successful! You can now log in.")
            return redirect('/login')
        except Exception:
            flash("Username already taken.")
        finally:
            cursor.close()
            conn.close()
            
    return render_template('register')

@app.route('/add_card', methods=['POST'])
def add_card():
    if 'user_id' not in session or session['role'] not in ['admin', 'merchant', 'customer']:
        flash("Unauthorized access.")
        return redirect('/')
    
    name = request.form.get('name')
    email = session['username'] if session['role'] == 'customer' else request.form.get('email')
    card = request.form.get('card')
    expiry = request.form.get('expiry')
    
    conn = get_db_connection()
    if not conn: return "Database connection error."
    
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT customer_id FROM customers WHERE email = %s', (email,))
        result = cursor.fetchone()
        
        if result:
            customer_id = result[0]
        else:
            cursor.execute('INSERT INTO customers (full_name, email) VALUES (%s, %s)', (name, email))
            customer_id = cursor.lastrowid
        
        query = '''
            INSERT INTO card_vault (customer_id, card_type, encrypted_card_number, expiry_date) 
            VALUES (%s, %s, AES_ENCRYPT(%s, 'my_secret_key'), %s)
        '''
        cursor.execute(query, (customer_id, 'Credit Card', card, expiry))
        conn.commit()
        flash("Card successfully vaulted using AES encryption.")
    except Exception as e:
        flash(f"Error vaulting card: {e}")
    finally:
        cursor.close()
        conn.close()
    return redirect('/')

@app.route('/invoice', methods=['POST'])
def invoice():
    if 'user_id' not in session or session['role'] not in ['admin', 'merchant']:
        flash("Unauthorized.")
        return redirect('/')
    
    email = request.form.get('email')
    flash(f"Invoice generated! Stored card for {email} was used for processing.")
    return redirect('/')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)