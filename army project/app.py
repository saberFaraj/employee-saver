from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_from_directory, send_file, flash
import json
import os
import shutil
from werkzeug.utils import secure_filename
from collections import defaultdict
import unicodedata

app = Flask(__name__)
app.secret_key = 'secret_key'

USERS = {"admin": "1234"}  # بيانات تسجيل الدخول

EMPLOYEE_FILE = "employees.json"
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {'doc', 'docx', 'xls', 'xlsx'}

ARCHIVE_FOLDER = "archive"
os.makedirs(ARCHIVE_FOLDER, exist_ok=True)
ALLOWED_ARCHIVE_EXTENSIONS = {'doc', 'docx', 'xls', 'xlsx', 'pdf'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# دالة لتنظيف اسم الملف مع الاحتفاظ بالأحرف العربية
def safe_arabic_filename(filename):
    allowed_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.() "
    arabic_chars = "ءآأؤإئابةتثجحخدذرزسشصضطظعغفقكلمنهوىيـ"
    
    cleaned = ''.join(
        c if c in allowed_chars or c in arabic_chars 
        else '_' 
        for c in filename
    )
    
    cleaned = ''.join(
        c for c in unicodedata.normalize('NFKD', cleaned)
        if not unicodedata.combining(c)
    )
    
    return cleaned.strip()

def load_employees():
    if not os.path.exists(EMPLOYEE_FILE):
        return []
    with open(EMPLOYEE_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_employees(data):
    with open(EMPLOYEE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_archive_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_ARCHIVE_EXTENSIONS

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if USERS.get(username) == password:
            session['user'] = username
            return redirect(url_for('home'))
        return render_template('login.html', error='اسم المستخدم أو كلمة المرور غير صحيحة')
    return render_template('login.html')

@app.route('/home')
def home():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template("home.html")

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

@app.route('/get_employees')
def get_employees():
    return jsonify(load_employees())

@app.route('/add_employee', methods=['POST'])
def add_employee():
    data = request.json
    name = data.get("name")
    department = data.get("department")
    if name and department:
        employees = load_employees()
        employees.append({"name": name, "department": department})
        save_employees(employees)
        return jsonify({"status": "ok"}), 200
    return jsonify({"error": "Missing data"}), 400

@app.route('/delete_employee', methods=['POST'])
def delete_employee():
    data = request.json
    index = data.get("index")
    employees = load_employees()
    if 0 <= index < len(employees):
        emp_name = employees[index]["name"]
        emp_folder = os.path.join(app.config['UPLOAD_FOLDER'], emp_name)
        if os.path.exists(emp_folder):
            shutil.rmtree(emp_folder)
        del employees[index]
        save_employees(employees)
        return jsonify({"status": "deleted"}), 200
    return jsonify({"error": "Invalid index"}), 400

@app.route('/delete_all_employees', methods=['POST'])
def delete_all_employees():
    try:
        employees = load_employees()
        for emp in employees:
            emp_folder = os.path.join(app.config['UPLOAD_FOLDER'], emp["name"])
            if os.path.exists(emp_folder):
                shutil.rmtree(emp_folder)
        save_employees([])
        return jsonify({"status": "all employees deleted"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/edit_employee', methods=['POST'])
def edit_employee():
    data = request.json
    index = data.get("index")
    new_name = data.get("name")
    new_department = data.get("department")
    employees = load_employees()
    if 0 <= index < len(employees) and new_name and new_department:
        old_name = employees[index]["name"]
        employees[index]["name"] = new_name
        employees[index]["department"] = new_department
        save_employees(employees)
        old_folder = os.path.join(app.config['UPLOAD_FOLDER'], old_name)
        new_folder = os.path.join(app.config['UPLOAD_FOLDER'], new_name)
        if os.path.exists(old_folder):
            os.rename(old_folder, new_folder)
        return jsonify({"status": "updated"}), 200
    return jsonify({"error": "Invalid data"}), 400

@app.route('/archive')
def archive():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('archive.html')

@app.route('/employee/<name>', methods=['GET', 'POST'])
def employee(name):
    if 'user' not in session:
        return redirect(url_for('login'))

    emp_folder = os.path.join(app.config['UPLOAD_FOLDER'], name)
    os.makedirs(emp_folder, exist_ok=True)

    if request.method == 'POST':
        files_saved = 0
        if 'file' in request.files:
            file_list = request.files.getlist('file')
            if len(file_list) == 0 or (len(file_list) == 1 and file_list[0].filename == ''):
                flash('لم يتم اختيار ملف')
                return redirect(request.url)

            for file in file_list:
                if file and allowed_file(file.filename):
                    filename = safe_arabic_filename(file.filename)
                    file.save(os.path.join(emp_folder, filename))
                    files_saved += 1
                else:
                    flash('صيغة الملف غير مدعومة')
            if files_saved > 0:
                flash('تم رفع الملف بنجاح')
            return redirect(url_for('employee', name=name))
        else:
            flash('لم يتم اختيار ملف')
            return redirect(request.url)

    file_list = []
    for f in os.listdir(emp_folder):
        if os.path.isfile(os.path.join(emp_folder, f)):
            file_list.append({
                "original_name": f,
                "display_name": f
            })

    files_count = len(file_list)
    department = next((emp.get("department", "") for emp in load_employees() if emp.get("name") == name))

    return render_template('employee.html', employee_name=name, files=file_list, files_count=files_count, department=department)

@app.route('/uploads/<employee_name>/<filename>')
def download_file(employee_name, filename):
    path = os.path.join(app.config['UPLOAD_FOLDER'], employee_name)
    return send_from_directory(path, filename, as_attachment=True)

@app.route('/delete_file', methods=['POST'])
def delete_file():
    data = request.json
    emp_name = data.get("employee")
    filename = data.get("filename")
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], emp_name, filename)
    if os.path.exists(file_path):
        os.remove(file_path)
        return jsonify({"status": "deleted"}), 200
    return jsonify({"error": "File not found"}), 404

@app.route('/rename_file', methods=['POST'])
def rename_file():
    data = request.json
    emp_name = data.get("employee")
    old_name = data.get("old_name")
    new_name = data.get("new_name")

    folder = os.path.join(app.config['UPLOAD_FOLDER'], emp_name)
    old_path = os.path.join(folder, old_name)
    new_path = os.path.join(folder, new_name)

    if os.path.exists(old_path):
        os.rename(old_path, new_path)
        return jsonify({"status": "renamed"}), 200
    return jsonify({"error": "File not found"}), 404

@app.route('/view/<employee_name>/<filename>')
def view_file(employee_name, filename):
    employee_folder = os.path.join(app.config['UPLOAD_FOLDER'], employee_name)
    file_path = os.path.join(employee_folder, filename)
    if os.path.exists(file_path):
        ext = filename.lower().split('.')[-1]
        if ext in ['doc', 'docx']:
            mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif ext in ['xls', 'xlsx']:
            mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            mimetype = None
        return send_file(file_path, mimetype=mimetype, as_attachment=True, download_name=filename)
    return "الملف غير موجود", 404

@app.route('/delete_all_files', methods=['POST'])
def delete_all_files():
    data = request.json
    emp_name = data.get("employee")
    emp_folder = os.path.join(app.config['UPLOAD_FOLDER'], emp_name)
    if os.path.exists(emp_folder):
        for file_name in os.listdir(emp_folder):
            file_path = os.path.join(emp_folder, file_name)
            if os.path.isfile(file_path):
                os.remove(file_path)
        return jsonify({"status": "deleted_all"}), 200
    return jsonify({"error": "Folder not found"}), 404

@app.route('/dashboard_data')
def dashboard_data():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    employees = load_employees()
    departments = defaultdict(int)
    
    for emp in employees:
        departments[emp.get('department', 'غير محدد')] += 1
    
    departments_list = [{"name": name, "count": count} for name, count in departments.items()]
    total_employees = len(employees)
    
    return jsonify({
        "total_employees": total_employees,
        "departments": departments_list,
        "employees": employees
    })

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template("dashboard.html")

@app.route('/get_archive_files')
def get_archive_files():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    files = []
    counters = {
        'total': 0,
        'word': 0,
        'excel': 0,
        'pdf': 0,
        'other': 0
    }
    
    for filename in os.listdir(ARCHIVE_FOLDER):
        filepath = os.path.join(ARCHIVE_FOLDER, filename)
        if os.path.isfile(filepath):
            file_ext = filename.split('.')[-1].lower()
            file_stat = os.stat(filepath)
            
            file_info = {
                'name': filename,
                'size': file_stat.st_size,
                'upload_date': os.path.getmtime(filepath)
            }
            files.append(file_info)
            
            counters['total'] += 1
            if file_ext in ['doc', 'docx']:
                counters['word'] += 1
            elif file_ext in ['xls', 'xlsx']:
                counters['excel'] += 1
            elif file_ext == 'pdf':
                counters['pdf'] += 1
            else:
                counters['other'] += 1
    
    files.sort(key=lambda x: x['upload_date'], reverse=True)
    
    for file in files:
        file['upload_date'] = datetime.fromtimestamp(file['upload_date']).isoformat()
    
    return jsonify({
        "files": files,
        "counters": counters
    })

@app.route('/upload_archive', methods=['POST'])
def upload_archive():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    if 'files' not in request.files:
        return jsonify({"error": "No files uploaded"}), 400
    
    uploaded_files = request.files.getlist('files')
    uploaded_count = 0
    
    for file in uploaded_files:
        if file.filename == '':
            continue
            
        if file and allowed_archive_file(file.filename):
            filename = safe_arabic_filename(file.filename)
            file.save(os.path.join(ARCHIVE_FOLDER, filename))
            uploaded_count += 1
    
    return jsonify({
        "status": "success",
        "uploaded_count": uploaded_count,
        "message": f"تم رفع {uploaded_count} ملف(ات) بنجاح"
    })

@app.route('/view_archive_file/<filename>')
def view_archive_file(filename):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    filepath = os.path.join(ARCHIVE_FOLDER, filename)
    if not os.path.exists(filepath):
        return "الملف غير موجود", 404
    
    ext = filename.split('.')[-1].lower()
    mimetype = None
    
    if ext in ['doc', 'docx']:
        mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif ext in ['xls', 'xlsx']:
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif ext == 'pdf':
        mimetype = "application/pdf"
    
    return send_file(filepath, mimetype=mimetype)

@app.route('/download_archive_file/<filename>')
def download_archive_file(filename):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    filepath = os.path.join(ARCHIVE_FOLDER, filename)
    if not os.path.exists(filepath):
        return "الملف غير موجود", 404
    
    return send_from_directory(ARCHIVE_FOLDER, filename, as_attachment=True)

@app.route('/delete_archive_file', methods=['POST'])
def delete_archive_file():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    filename = data.get('filename')
    
    if not filename:
        return jsonify({"error": "اسم الملف مطلوب"}), 400
    
    filepath = os.path.join(ARCHIVE_FOLDER, filename)
    if not os.path.exists(filepath):
        return jsonify({"error": "الملف غير موجود"}), 404
    
    try:
        os.remove(filepath)
        return jsonify({
            "status": "success",
            "message": "تم حذف الملف بنجاح"
        })
    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500

@app.route('/delete_all_archive_files', methods=['POST'])
def delete_all_archive_files():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        for filename in os.listdir(ARCHIVE_FOLDER):
            filepath = os.path.join(ARCHIVE_FOLDER, filename)
            if os.path.isfile(filepath):
                os.remove(filepath)
        
        return jsonify({
            "status": "success",
            "message": "تم حذف جميع الملفات بنجاح"
        })
    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500
    
if __name__ == '__main__':
    app.run(debug=True)