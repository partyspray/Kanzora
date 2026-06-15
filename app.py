import os
import sqlite3
import uuid
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename

# تحديد المسار الأساسي للمشروع على السيرفر لضمان دقة مسارات الملفات
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'kanzora.db')

# السيرفر مبرمج لقرأة كافة الملفات من المجلد الرئيسي للمشروع مباشرة
app = Flask(__name__, template_folder=BASE_DIR)
app.secret_key = os.environ.get('SECRET_KEY', 'kanzora_ultra_secure_secret_key_global_2026')

# متغير تطبيق قياسي لأغلب الاستضافات السحابية (WSGI)
application = app

# إعدادات رفع وتخزين الصور محلياً بالسيرفر بشكل مطلق
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# تهيئة قاعدة البيانات المحصنة في السيرفر
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. جدول المستخدمين (أدمن، دعم، تاجر، مسوق)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            balance REAL DEFAULT 0.0
        )
    ''')
    
    # 2. جدول المنتجات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            merchant_id INTEGER,
            title TEXT NOT NULL,
            image_url TEXT,
            original_price REAL NOT NULL,
            commission REAL NOT NULL,
            total_price REAL NOT NULL,
            FOREIGN KEY(merchant_id) REFERENCES users(id)
        )
    ''')
    
    # 3. جدول الطلبات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER,
            marketer_id INTEGER,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            status_note TEXT DEFAULT '⏳ جاري تجهيز الشحنة في المخازن',
            tracking_number TEXT UNIQUE,
            FOREIGN KEY(product_id) REFERENCES products(id),
            FOREIGN KEY(marketer_id) REFERENCES users(id)
        )
    ''')
    
    # 4. جدول تذاكر الدعم الفني
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            marketer_id INTEGER,
            subject TEXT,
            message TEXT,
            reply TEXT DEFAULT '',
            status TEXT DEFAULT 'Open',
            FOREIGN KEY(marketer_id) REFERENCES users(id)
        )
    ''')
    
    # 5. جدول سحب الأرباح
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS withdrawals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            marketer_id INTEGER,
            amount REAL NOT NULL,
            method TEXT NOT NULL,
            details TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(marketer_id) REFERENCES users(id)
        )
    ''')
    
    # 6. الصندوق الأسود (سجل العمليات الإدارية)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            user_name TEXT,
            role TEXT,
            action TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # إنشاء حساب أدمن افتراضي للمنصة إذا لم يكن موجوداً
    try:
        cursor.execute("INSERT INTO users (name, email, password, role) VALUES ('Diaaa Abdoun', 'admin@kanzora.com', 'kanzora2026', 'admin')")
    except sqlite3.IntegrityError:
        pass
        
    conn.commit()
    conn.close()

# تنفيذ التهيئة عند إقلاع السيرفر على الاستضافة
init_db()

def log_activity(user_id, user_name, role, action_text):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO activity_logs (user_id, user_name, role, action) VALUES (?, ?, ?, ?)", (user_id, user_name, role, action_text))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Audit log error: {e}")

# --- مسارات التوجيه المباشرة لملفات الـ HTML ---
@app.route('/')
def index(): 
    return render_template('index.html')

@app.route('/login')
def login_page(): 
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin-dashboard')
def admin_dashboard():
    if session.get('role') != 'admin': return redirect(url_for('login_page'))
    return render_template('admin.html', user_name=session.get('user_name'))

@app.route('/support-dashboard')
def support_dashboard():
    if session.get('role') != 'support': return redirect(url_for('login_page'))
    return render_template('support_dash.html', user_name=session.get('user_name'))

@app.route('/merchant-dashboard')
def merchant_dashboard():
    if session.get('role') != 'merchant': return redirect(url_for('login_page'))
    return render_template('merchant.html', user_name=session.get('user_name'))

@app.route('/marketer-dashboard')
def marketer_dashboard():
    if session.get('role') != 'marketer': return redirect(url_for('login_page'))
    return render_template('marketer.html', user_name=session.get('user_name'))

@app.route('/track')
def track_page(): 
    return render_template('public_track.html')

@app.route('/buy/<int:product_id>/<int:marketer_id>')
def quick_order_page(product_id, marketer_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    cursor.execute("SELECT name FROM users WHERE id = ?", (marketer_id,))
    mark = cursor.fetchone()
    conn.close()
    if prod and mark:
        return render_template('quick_buy.html', product=dict(prod), marketer_name=mark[0], marketer_id=marketer_id)
    return "الرابط غير صحيح أو المنتج غير متاح!", 404

# --- بوابات الـ API والمصادقة والمحاسبة المحصنة ---

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, role FROM users WHERE email = ? AND password = ?", (data['email'], data['password']))
    user = cursor.fetchone()
    conn.close()
    if user:
        session['user_id'] = user[0]
        session['user_name'] = user[1]
        session['role'] = user[2]
        return jsonify({"status": "success", "role": user[2]})
    return jsonify({"status": "error", "message": "بيانات الدخول غير صحيحة"})

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)", (data['name'], data['email'], data['password'], data['role']))
        conn.commit()
        return jsonify({"status": "success", "message": "تم إنشاء الحساب بنجاح!"})
    except sqlite3.IntegrityError:
        return jsonify({"status": "error", "message": "البريد الإلكتروني مسجل بالفعل!"})
    finally:
        conn.close()

@app.route('/api/admin/create-support', methods=['POST'])
def api_create_support():
    if session.get('role') != 'admin': return jsonify({"status": "error"})
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name, email, password, role, balance) VALUES (?, ?, ?, 'support', 0.0)", (data['name'], data['email'], data['password']))
        conn.commit()
        log_activity(session['user_id'], session['user_name'], 'admin', f"أصدر تصريح عمل لموظف دعم جديد: {data['name']}")
        return jsonify({"status": "success", "message": "تم تعيين موظف الدعم بنجاح"})
    except:
        return jsonify({"status": "error", "message": "الإيميل محجوز مسبقاً"})
    finally: conn.close()

@app.route('/api/admin/create-merchant', methods=['POST'])
def api_create_merchant():
    if session.get('role') != 'admin': return jsonify({"status": "error", "message": "صلاحية مرفوضة"})
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (name, email, password, role, balance) VALUES (?, ?, ?, 'merchant', 0.0)", 
                       (data['name'], data['email'], data['password']))
        conn.commit()
        log_activity(session['user_id'], session['user_name'], 'admin', f"تم تعيين تاجر جديد بالمنصة: {data['name']}")
        return jsonify({"status": "success", "message": "تم تسجيل التاجر بنجاح في النظام!"})
    except sqlite3.IntegrityError:
        return jsonify({"status": "error", "message": "البريد الإلكتروني للتاجر مسجل مسبقاً!"})
    finally:
        conn.close()

@app.route('/api/admin/delete-support/<int:user_id>', methods=['DELETE'])
def api_delete_support(user_id):
    if session.get('role') != 'admin': return jsonify({"status": "error", "message": "صلاحية مرفوضة"})
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM users WHERE id = ? AND role = 'support'", (user_id,))
    user = cursor.fetchone()
    if user:
        employee_name = user[0]
        cursor.execute("DELETE FROM users WHERE id = ? AND role = 'support'", (user_id,))
        conn.commit()
        log_activity(session['user_id'], session['user_name'], 'admin', f"🔴 سحب صلاحيات وحذف حساب موظف الدعم: {employee_name}")
        conn.close()
        return jsonify({"status": "success", "message": f"تم طرد الموظف {employee_name} وحذف حسابه نهائياً."})
    conn.close()
    return jsonify({"status": "error", "message": "الموظف غير موجود أو ليس موظف دعم!"})

@app.route('/api/admin/delete-merchant/<int:user_id>', methods=['DELETE'])
def api_delete_merchant(user_id):
    if session.get('role') != 'admin': return jsonify({"status": "error", "message": "صلاحية مرفوضة"})
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM users WHERE id = ? AND role = 'merchant'", (user_id,))
    user = cursor.fetchone()
    if user:
        merchant_name = user[0]
        cursor.execute("DELETE FROM users WHERE id = ? AND role = 'merchant'", (user_id,))
        conn.commit()
        log_activity(session['user_id'], session['user_name'], 'admin', f"🔴 إزالة حساب التاجر من المنصة: {merchant_name}")
        conn.close()
        return jsonify({"status": "success", "message": f"تم إنهاء التعاقد وحذف حساب التاجر {merchant_name}."})
    conn.close()
    return jsonify({"status": "error", "message": "التاجر غير موجود!"})

@app.route('/api/admin/users-list/<string:role>', methods=['GET'])
def api_get_users_by_role(role):
    if session.get('role') != 'admin': return jsonify([])
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, balance FROM users WHERE role = ?", (role,))
    users = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(users)

@app.route('/api/products', methods=['GET', 'POST'])
def handle_products():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    if request.method == 'POST':
        if session.get('role') != 'merchant': return jsonify({"status": "error"})
        title = request.form.get('title')
        orig_p = float(request.form.get('original_price'))
        comm = float(request.form.get('commission'))
        file = request.files.get('image')
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            uniq_name = f"m_{session['user_id']}_{uuid.uuid4().hex[:6]}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], uniq_name))
            img_url = f"/static/uploads/{uniq_name}"
            
            cursor.execute("INSERT INTO products (merchant_id, title, image_url, original_price, commission, total_price) VALUES (?, ?, ?, ?, ?, ?)",
                           (session['user_id'], title, img_url, orig_p, comm, orig_p + comm))
            conn.commit()
            log_activity(session['user_id'], session['user_name'], 'merchant', f"رفع منتج جديد محلياً: {title}")
            conn.close()
            return jsonify({"status": "success", "message": "تم رفع المنتج"})
        return jsonify({"status": "error", "message": "ملف الصورة غير صالح"})
        
    cursor.execute("SELECT * FROM products")
    prods = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(prods)

@app.route('/api/orders', methods=['GET', 'POST'])
def handle_orders():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    if request.method == 'POST':
        if session.get('role') != 'marketer': return jsonify({"status": "error"})
        data = request.json
        track_num = f"KNZ-{uuid.uuid4().hex[:8].upper()}"
        cursor.execute("INSERT INTO orders (product_id, marketer_id, customer_name, customer_phone, tracking_number) VALUES (?, ?, ?, ?, ?)",
                       (data['product_id'], session['user_id'], data['customer_name'], data['customer_phone'], track_num))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "تم تسجيل الطلب يدوياً"})
        
    if session.get('role') in ['admin', 'support']:
        cursor.execute("SELECT orders.*, products.title FROM orders JOIN products ON orders.product_id = products.id ORDER BY orders.id DESC")
    else:
        cursor.execute("SELECT orders.*, products.title FROM orders JOIN products ON orders.product_id = products.id WHERE orders.marketer_id = ? ORDER BY orders.id DESC", (session.get('user_id'),))
        
    orders = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(orders)

@app.route('/api/public/quick-order', methods=['POST'])
def public_quick_order():
    data = request.json
    track_num = f"KNZ-{uuid.uuid4().hex[:8].upper()}"
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO orders (product_id, marketer_id, customer_name, customer_phone, tracking_number) VALUES (?, ?, ?, ?, ?)",
                   (data['product_id'], data['marketer_id'], data['customer_name'], data['customer_phone'], track_num))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "تم استلام طلبك بنجاح وسيتم الشحن", "tracking_number": track_num})

@app.route('/api/public/track/<string:tracking_number>', methods=['GET'])
def public_track_api(tracking_number):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT products.title, orders.status, orders.status_note FROM orders JOIN products ON orders.product_id = orders.id WHERE orders.tracking_number = ?", (tracking_number.strip().upper(),))
    order = cursor.fetchone()
    conn.close()
    if order: return jsonify({"status": "success", "data": dict(order)})
    return jsonify({"status": "error", "message": "رقم التتبع غير صحيح"})

@app.route('/api/admin/orders/deliver/<int:order_id>', methods=['POST'])
def deliver_order(order_id):
    if session.get('role') not in ['admin', 'support']: return jsonify({"status": "error"})
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT marketer_id, product_id, status FROM orders WHERE id = ?", (order_id,))
    o = cursor.fetchone()
    if o and o[2] == 'Pending':
        m_id, p_id = o[0], o[1]
        cursor.execute("SELECT original_price, commission, merchant_id FROM products WHERE id = ?", (p_id,))
        p = cursor.fetchone()
        orig_p, comm, merch_id = p[0], p[1], p[2]
        
        try:
            cursor.execute("UPDATE orders SET status = 'Delivered', status_note = '✅ تم التوصيل وصرف الأرباح والمستحقات للجميع' WHERE id = ?", (order_id,))
            cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (comm, m_id))
            cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (orig_p, merch_id))
            conn.commit()
            log_activity(session['user_id'], session['user_name'], session['role'], f"أكد استلام الشحنة #{order_id} وضخ الحسابات المالية.")
            return jsonify({"status": "success", "message": "تم تأكيد التوصيل ونقل الأموال بنجاح"})
        except Exception as e:
            conn.rollback()
            return jsonify({"status": "error", "message": "خطأ في المعاملة"})
    conn.close()
    return jsonify({"status": "error", "message": "الطلب مغلق مسبقاً"})

@app.route('/api/orders/return/<int:order_id>', methods=['POST'])
def return_order(order_id):
    if session.get('role') not in ['admin', 'support']: return jsonify({"status": "error"})
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT status, marketer_id FROM orders WHERE id = ?", (order_id,))
    o = cursor.fetchone()
    if o and o[0] == 'Pending':
        m_id = o[1]
        shipping_penalty = 50.0
        try:
            cursor.execute("UPDATE orders SET status = 'Returned', status_note = '❌ رفض العميل الاستلام - تم تحميل المسوق غرامة الشحن' WHERE id = ?", (order_id,))
            cursor.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (shipping_penalty, m_id))
            conn.commit()
            log_activity(session['user_id'], session['user_name'], session['role'], f"أثبت مرتجع الطلب #{order_id} وغرّم المسوق قيمة الشحن.")
            return jsonify({"status": "success", "message": "تم تقييد الشحنة كمرتجع وضبط الخزنة"})
        except:
            conn.rollback()
    conn.close()
    return jsonify({"status": "error"})

@app.route('/api/admin/orders/update-status/<int:order_id>', methods=['POST'])
def update_status_note(order_id):
    if session.get('role') not in ['admin', 'support']: return jsonify({"status": "error"})
    note = request.json.get('note')
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status_note = ? WHERE id = ?", (note, order_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "تم تحديث خط سير الشحنة"})

@app.route('/api/marketer/withdraw', methods=['POST'])
def marketer_withdraw():
    if session.get('role') != 'marketer': return jsonify({"status": "error"})
    data = request.json
    u_id = session['user_id']
    try:
        amt = float(data['amount'])
        if amt <= 0: raise ValueError
    except: return jsonify({"status": "error", "message": "رقم غير صحيح"})
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT balance, name FROM users WHERE id = ?", (u_id,))
    usr = cursor.fetchone()
    if usr and usr[0] >= amt:
        try:
            cursor.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (amt, u_id))
            cursor.execute("INSERT INTO withdrawals (marketer_id, amount, method, details) VALUES (?, ?, ?, ?)", (u_id, amt, data['method'], data['details']))
            conn.commit()
            log_activity(u_id, usr[1], 'marketer', f"طلب سحب نقدي لعمولاته بمبلغ {amt} ج.م")
            return jsonify({"status": "success", "message": "تم قيد طلب السحب وحجز رصيدك"})
        except: conn.rollback()
    conn.close()
    return jsonify({"status": "error", "message": "الرصيد غير كافٍ"})

@app.route('/api/admin/withdrawals', methods=['GET'])
def admin_get_withdrawals():
    if session.get('role') != 'admin': return jsonify([])
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT withdrawals.*, users.name as marketer_name FROM withdrawals JOIN users ON withdrawals.marketer_id = users.id ORDER BY withdrawals.id DESC")
    w = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(w)

@app.route('/api/admin/withdrawals/action/<int:w_id>', methods=['POST'])
def admin_withdraw_action(w_id):
    if session.get('role') != 'admin': return jsonify({"status": "error"})
    action = request.json.get('action')
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT marketer_id, amount, status FROM withdrawals WHERE id = ?", (w_id,))
    w = cursor.fetchone()
    if w and w[2] == 'Pending':
        m_id, amt = w[0], w[1]
        if action == 'Approved':
            cursor.execute("UPDATE withdrawals SET status = 'Approved' WHERE id = ?", (w_id,))
        elif action == 'Rejected':
            cursor.execute("UPDATE withdrawals SET status = 'Rejected' WHERE id = ?", (w_id,))
            cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amt, m_id))
        conn.commit()
        log_activity(session['user_id'], session['user_name'], 'admin', f"معالجة الحركة المالية لسحب #{w_id} بالوضعية: {action}")
        conn.close()
        return jsonify({"status": "success", "message": "تم تحديث الخزنة المعاملة بنجاح"})
    conn.close()
    return jsonify({"status": "error"})

@app.route('/api/marketer/stats')
def marketer_stats():
    u_id = session.get('user_id')
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE id = ?", (u_id,))
    bal = cursor.fetchone()[0] or 0.0
    cursor.execute("SELECT id, amount, method, details, status FROM withdrawals WHERE marketer_id = ? ORDER BY id DESC", (u_id,))
    w_hist = [{"id": r[0], "amount": r[1], "method": r[2], "details": r[3], "status": r[4]} for r in cursor.fetchall()]
    conn.close()
    return jsonify({"available_balance": bal, "withdrawals_history": w_hist})

@app.route('/api/admin/audit-logs')
def get_audit_logs():
    if session.get('role') != 'admin': return jsonify([])
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 100")
    logs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(logs)

@app.route('/api/admin/tickets', methods=['GET'])
def get_tickets():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT tickets.*, users.name as marketer_name FROM tickets JOIN users ON tickets.marketer_id = users.id")
    t = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(t)

@app.route('/api/admin/tickets/reply/<int:t_id>', methods=['POST'])
def reply_ticket(t_id):
    rep = request.json.get('reply')
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE tickets SET reply = ?, status = 'Replied' WHERE id = ?", (rep, t_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "تم إرسال رد الدعم"})

if __name__ == '__main__':
    # تهيئة قراءة المنافذ ديناميكياً لتتوافق مع خوادم الاستضافات العالمية
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
