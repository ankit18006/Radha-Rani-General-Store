from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'radha-rani-store-secret-2024')

DATABASE = 'store.db'

# ─── DB HELPERS ───────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        stock INTEGER NOT NULL DEFAULT 0,
        unit TEXT DEFAULT 'piece',
        description TEXT,
        added_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (added_by) REFERENCES users(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        customer_phone TEXT NOT NULL,
        customer_address TEXT NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        user_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )''')

    # Admin user
    existing = c.execute("SELECT id FROM users WHERE username='RadhaRani_Admin'").fetchone()
    if not existing:
        c.execute("INSERT INTO users (username, email, password, role) VALUES (?,?,?,?)",
                  ('RadhaRani_Admin', 'owner@radharanistore.com',
                   generate_password_hash('RR@Store#2024'), 'admin'))

    # Sample products
    count = c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        samples = [
            ('Basmati Rice', 'Grains', 80.0, 100, 'kg', 'Premium quality basmati rice'),
            ('Wheat Flour (Atta)', 'Grains', 45.0, 80, 'kg', 'Fresh chakki atta'),
            ('Mustard Oil', 'Oils', 180.0, 50, 'litre', 'Pure mustard oil'),
            ('Sunflower Oil', 'Oils', 160.0, 40, 'litre', 'Refined sunflower oil'),
            ('Toor Dal', 'Pulses', 130.0, 60, 'kg', 'Yellow toor dal'),
            ('Moong Dal', 'Pulses', 110.0, 50, 'kg', 'Green moong dal'),
            ('Sugar', 'Grocery', 45.0, 120, 'kg', 'White refined sugar'),
            ('Salt', 'Grocery', 20.0, 200, 'kg', 'Iodized salt'),
            ('Tea Leaves', 'Beverages', 250.0, 30, '500g', 'Premium CTC tea'),
            ('Tomato', 'Vegetables', 40.0, 50, 'kg', 'Fresh tomatoes'),
            ('Potato', 'Vegetables', 30.0, 80, 'kg', 'Fresh potatoes'),
            ('Onion', 'Vegetables', 35.0, 70, 'kg', 'Red onions'),
            ('Wheat Seeds', 'Crops', 55.0, 200, 'kg', 'HYV wheat seeds'),
            ('Paddy Seeds', 'Crops', 65.0, 150, 'kg', 'Improved paddy seeds'),
            ('Fertilizer (Urea)', 'Crops', 270.0, 100, 'bag', 'IFFCO urea bag 45kg'),
        ]
        c.executemany(
            "INSERT INTO products (name, category, price, stock, unit, description, added_by) VALUES (?,?,?,?,?,?,1)",
            samples)

    # Sample orders
    ocount = c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    if ocount == 0:
        orders = [
            ('Ramesh Kumar', '9876543210', 'Village Rampur, UP', 310.0, 'delivered'),
            ('Sunita Devi', '9123456789', 'Mohalla Shivaji, Agra', 540.0, 'shipped'),
            ('Mohan Lal', '9012345678', 'Near Temple, Mathura', 225.0, 'pending'),
            ('Priya Singh', '8901234567', 'Sector 5, Vrindavan', 780.0, 'delivered'),
            ('Dinesh Yadav', '7890123456', 'Gram Govardhan, UP', 430.0, 'pending'),
        ]
        for o in orders:
            c.execute("INSERT INTO orders (customer_name, customer_phone, customer_address, total_amount, status, user_id) VALUES (?,?,?,?,?,1)", o)

    conn.commit()
    conn.close()

# ─── DECORATORS ───────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

# ─── AUTH ROUTES ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        errors = []
        if not username or len(username) < 3:
            errors.append('Username must be at least 3 characters.')
        if not email or '@' not in email:
            errors.append('Valid email required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('register.html')

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, email, password) VALUES (?,?,?)",
                (username, email, generate_password_hash(password)))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists.', 'danger')
        finally:
            conn.close()

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f'Welcome back, {user["username"]}!', 'success')
            return redirect(url_for('admin_panel') if user['role'] == 'admin' else url_for('dashboard'))

        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ─── DASHBOARD ────────────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    search = request.args.get('search', '')
    category = request.args.get('category', '')

    query = "SELECT * FROM products WHERE 1=1"
    params = []
    if search:
        query += " AND (name LIKE ? OR description LIKE ?)"
        params += [f'%{search}%', f'%{search}%']
    if category:
        query += " AND category=?"
        params.append(category)
    query += " ORDER BY created_at DESC"

    products = conn.execute(query, params).fetchall()
    categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM products").fetchall()]

    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    total_orders   = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    pending_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE status='pending'").fetchone()[0]
    revenue = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE status='delivered'").fetchone()[0]

    # Chart data
    cat_data = conn.execute("SELECT category, COUNT(*) as cnt FROM products GROUP BY category").fetchall()
    monthly_data = conn.execute(
        "SELECT strftime('%m',created_at) as m, COALESCE(SUM(total_amount),0) as total FROM orders GROUP BY m ORDER BY m"
    ).fetchall()

    conn.close()

    month_labels = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    monthly_map  = {r['m']: r['total'] for r in monthly_data}
    monthly_vals = [monthly_map.get(f'{i:02d}', 0) for i in range(1, 13)]

    return render_template('dashboard.html',
        products=products, categories=categories,
        total_products=total_products, total_orders=total_orders,
        pending_orders=pending_orders, revenue=revenue,
        cat_labels=[r['category'] for r in cat_data],
        cat_values=[r['cnt'] for r in cat_data],
        month_labels=month_labels, monthly_values=monthly_vals,
        search=search, selected_category=category)

# ─── PRODUCT CRUD ─────────────────────────────────────────────────────────────

@app.route('/product/add', methods=['GET', 'POST'])
@login_required
def add_product():
    if request.method == 'POST':
        name     = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        price    = request.form.get('price', 0)
        stock    = request.form.get('stock', 0)
        unit     = request.form.get('unit', 'piece')
        desc     = request.form.get('description', '').strip()

        if not name or not category:
            flash('Name and category are required.', 'danger')
            return redirect(url_for('dashboard'))

        try:
            price = float(price)
            stock = int(stock)
        except ValueError:
            flash('Invalid price or stock value.', 'danger')
            return redirect(url_for('dashboard'))

        conn = get_db()
        conn.execute(
            "INSERT INTO products (name, category, price, stock, unit, description, added_by) VALUES (?,?,?,?,?,?,?)",
            (name, category, price, stock, unit, desc, session['user_id']))
        conn.commit()
        conn.close()
        flash(f'Product "{name}" added successfully!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/product/edit/<int:pid>', methods=['POST'])
@login_required
def edit_product(pid):
    name     = request.form.get('name', '').strip()
    category = request.form.get('category', '').strip()
    price    = request.form.get('price', 0)
    stock    = request.form.get('stock', 0)
    unit     = request.form.get('unit', 'piece')
    desc     = request.form.get('description', '').strip()

    try:
        price = float(price)
        stock = int(stock)
    except ValueError:
        flash('Invalid price or stock.', 'danger')
        return redirect(url_for('dashboard'))

    conn = get_db()
    conn.execute(
        "UPDATE products SET name=?, category=?, price=?, stock=?, unit=?, description=? WHERE id=?",
        (name, category, price, stock, unit, desc, pid))
    conn.commit()
    conn.close()
    flash('Product updated successfully!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/product/delete/<int:pid>', methods=['POST'])
@login_required
def delete_product(pid):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    flash('Product deleted.', 'info')
    return redirect(url_for('dashboard'))

# ─── ORDERS ───────────────────────────────────────────────────────────────────

@app.route('/orders')
@login_required
def orders():
    conn = get_db()
    search = request.args.get('search', '')
    status = request.args.get('status', '')

    query = "SELECT * FROM orders WHERE 1=1"
    params = []
    if search:
        query += " AND (customer_name LIKE ? OR customer_phone LIKE ?)"
        params += [f'%{search}%', f'%{search}%']
    if status:
        query += " AND status=?"
        params.append(status)
    query += " ORDER BY created_at DESC"

    all_orders = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('orders.html', orders=all_orders, search=search, selected_status=status)

@app.route('/order/add', methods=['POST'])
@login_required
def add_order():
    name    = request.form.get('customer_name', '').strip()
    phone   = request.form.get('customer_phone', '').strip()
    address = request.form.get('customer_address', '').strip()
    amount  = request.form.get('total_amount', 0)
    status  = request.form.get('status', 'pending')

    if not name or not phone or not address:
        flash('All customer fields are required.', 'danger')
        return redirect(url_for('orders'))

    try:
        amount = float(amount)
    except ValueError:
        flash('Invalid amount.', 'danger')
        return redirect(url_for('orders'))

    conn = get_db()
    conn.execute(
        "INSERT INTO orders (customer_name, customer_phone, customer_address, total_amount, status, user_id) VALUES (?,?,?,?,?,?)",
        (name, phone, address, amount, status, session['user_id']))
    conn.commit()
    conn.close()
    flash(f'Order for {name} placed!', 'success')
    return redirect(url_for('orders'))

@app.route('/order/edit/<int:oid>', methods=['POST'])
@login_required
def edit_order(oid):
    name    = request.form.get('customer_name', '').strip()
    phone   = request.form.get('customer_phone', '').strip()
    address = request.form.get('customer_address', '').strip()
    amount  = request.form.get('total_amount', 0)
    status  = request.form.get('status', 'pending')

    try:
        amount = float(amount)
    except ValueError:
        flash('Invalid amount.', 'danger')
        return redirect(url_for('orders'))

    conn = get_db()
    conn.execute(
        "UPDATE orders SET customer_name=?, customer_phone=?, customer_address=?, total_amount=?, status=? WHERE id=?",
        (name, phone, address, amount, status, oid))
    conn.commit()
    conn.close()
    flash('Order updated!', 'success')
    return redirect(url_for('orders'))

@app.route('/order/delete/<int:oid>', methods=['POST'])
@login_required
def delete_order(oid):
    conn = get_db()
    conn.execute("DELETE FROM orders WHERE id=?", (oid,))
    conn.commit()
    conn.close()
    flash('Order deleted.', 'info')
    return redirect(url_for('orders'))

# ─── ADMIN ────────────────────────────────────────────────────────────────────

@app.route('/admin')
@admin_required
def admin_panel():
    conn = get_db()

    users         = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    total_users   = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_products= conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    total_orders  = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    revenue       = conn.execute("SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE status='delivered'").fetchone()[0]
    low_stock     = conn.execute("SELECT * FROM products WHERE stock < 10 ORDER BY stock").fetchall()
    recent_orders = conn.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 10").fetchall()

    status_data = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM orders GROUP BY status").fetchall()
    cat_revenue = conn.execute(
        "SELECT p.category, COALESCE(SUM(o.total_amount),0) as rev FROM orders o "
        "JOIN order_items oi ON o.id=oi.order_id JOIN products p ON oi.product_id=p.id "
        "GROUP BY p.category").fetchall()

    conn.close()

    return render_template('admin.html',
        users=users, total_users=total_users,
        total_products=total_products, total_orders=total_orders,
        revenue=revenue, low_stock=low_stock, recent_orders=recent_orders,
        status_labels=[r['status'] for r in status_data],
        status_values=[r['cnt'] for r in status_data],
        cat_rev_labels=[r['category'] for r in cat_revenue],
        cat_rev_values=[r['rev'] for r in cat_revenue])

@app.route('/admin/user/delete/<int:uid>', methods=['POST'])
@admin_required
def delete_user(uid):
    if uid == session['user_id']:
        flash('Cannot delete your own account.', 'danger')
        return redirect(url_for('admin_panel'))
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    flash('User deleted.', 'info')
    return redirect(url_for('admin_panel'))

@app.route('/admin/user/toggle-role/<int:uid>', methods=['POST'])
@admin_required
def toggle_role(uid):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if user:
        new_role = 'user' if user['role'] == 'admin' else 'admin'
        conn.execute("UPDATE users SET role=? WHERE id=?", (new_role, uid))
        conn.commit()
        flash(f'Role changed to {new_role}.', 'success')
    conn.close()
    return redirect(url_for('admin_panel'))

# ─── API ──────────────────────────────────────────────────────────────────────

@app.route('/api/product/<int:pid>')
@login_required
def get_product(pid):
    conn = get_db()
    p = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if p:
        return jsonify(dict(p))
    return jsonify({'error': 'Not found'}), 404

@app.route('/api/order/<int:oid>')
@login_required
def get_order(oid):
    conn = get_db()
    o = conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    conn.close()
    if o:
        return jsonify(dict(o))
    return jsonify({'error': 'Not found'}), 404

# ─── MAIN ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    app.run(debug=True)

init_db()
