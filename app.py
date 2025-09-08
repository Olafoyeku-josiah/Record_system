from flask import Flask, render_template, request, redirect, url_for,session, jsonify 
from flask_sqlalchemy import SQLAlchemy 
from werkzeug.security import generate_password_hash, check_password_hash
from flask_migrate import Migrate
import os
from math import ceil
from datetime import datetime
from dotenv import load_dotenv



app =Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] ='postgresql://postgres:josiah@localhost:5432/school_database'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db= SQLAlchemy(app)
migrate =Migrate(app, db)
app.config['SECRET_KEY'] = 'c5424e4220a0a7d78bf2fe9c7a4212b3a08110db9c2cc37d586572c9058258b8'

class User(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    username=db.Column(db.String(50), unique=True, nullable=False)
    password_hash=db.Column(db.String(255), nullable=False)
    role=db.Column(db.String(10), nullable=False)
    student = db.relationship('Student', backref='user', uselist=False)
    

    def set_password(self,password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password ):
        return check_password_hash(self.password_hash, password)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    grade = db.Column(db.String(20), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    
    library_access = db.relationship('LibraryAccess', backref='student', uselist=False)

class LibraryAccess(db.Model):
    __tablename__ = 'library_access'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    library_key = db.Column(db.String(100), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False, unique=True)
    student = db.relationship("Student", backref="library_access")


class Course(db.Model):
    __tablename__ = 'courses'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    pdf_path = db.Column(db.String(300), nullable=False)


@app.route('/')
def welcome_page():
    return render_template('welcome_page.html')

@app.route('/lecturer_login', methods=['GET', 'POST'])
def lecturer_login():

    if request.method=='POST':
        username=request.form['username']
        password=request.form['password']

        user= User.query.filter_by(username=username, role='lecturer').first()

        if not user and username == "lecturer1":
            lecturer = User(username="lecturer1", role="lecturer")
            lecturer.set_password("secure123")
            db.session.add(user)
            db.session.commit()

        if user and user.check_password(password):
            session['user_id']=user.id
            session['role']='lecturer'
            return redirect(url_for('add_student'))
        return "Invalid lecturer credentials", 401
    return render_template('lecturer_login.html')

@app.route('/students_login',methods=['GET','POST'])
def students_login():
    if request.method=="POST":
        username=request.form['username']
        password=request.form['password']
        user=User.query.filter_by(username=username, role='student').first()
        if user and user.check_password(password):
            session['user_id']=user.id
            session['role']='student'
            return redirect(url_for('student_dashboard'))
        return "Invalid lecturer credentials", 401
    return render_template('students_login.html')

@app.route('/student_dashboard',methods=['GET','POST'])
def student_dashboard():
    if session.get('role')!= 'student':
        return redirect(url_for('students_login'))
    student = Student.query.filter_by(user_id=session['user_id']).first()
    if not student:
        return "no student record found"
    return render_template('student_dashboard.html', student=student)

@app.route('/add_student', methods=['GET', 'POST'])
def add_student():
    if session.get('role') != 'lecturer':
        return redirect(url_for('lecturer_login'))

    if request.method == 'POST':
        # Create user account
        username = request.form['username']
        password = request.form['password']
        user = User(username=username, role='student')
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # Create student record
        full_name = request.form['full_name']
        age = request.form['age']
        grade = request.form['grade']
        student = Student(full_name=full_name, age=age, grade=grade, user_id=user.id)
        db.session.add(student)
        db.session.commit()
        return redirect(url_for('list_students'))

    return render_template('add_student.html')

@app.route('/library', methods=['GET', 'POST'])
def library_login():
    if request.method == 'POST':
        username = request.form.get('username')
        library_key = request.form.get('library_key')

        # Find student
        student = Student.query.filter_by(full_name=username).first()

        # Verify library access
        access = None
        if student:
            access = LibraryAccess.query.filter_by(student_id=student.id, library_key=library_key).first()

        if access:
            session['student_id'] = student.id
            session['library_access'] = True
            return redirect(url_for('library_dashboard'))

        return render_template('library.html', error="Invalid username or library key")

    return render_template('library.html')


@app.route('/library_dashboard')
def library_dashboard():
    if not session.get('library_access'):
        return redirect(url_for('library_login'))

    # Get all global courses
    courses = Course.query.order_by(Course.title).all()

    # Fetch student for personalization
    student = Student.query.get(session['student_id'])

    return render_template('library_dashboard.html', student=student, courses=courses)


@app.route('/api/v1/students', methods=['GET'])
def list_students_api():
    # Optional: restrict access to lecturers
    """if session.get('role') != 'lecturer':
        return jsonify({"message": "Unauthorized"}), 401"""

    # Get query parameters for pagination
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 5, type=int)

    # Query students with pagination
    students_query = Student.query.order_by(Student.date_created.desc())
    total_students = students_query.count()
    total_pages = ceil(total_students / per_page)

    students = students_query.offset((page - 1) * per_page).limit(per_page).all()

    # Return JSON response
    students_list = []
    for idx, s in enumerate(students, start=(page - 1) * per_page + 1):
        students_list.append({
            "number": idx,  # sequential number
            "id": s.id,
            "full_name": s.full_name,
            "age": s.age,
            "grade": s.grade,
            "date_created": s.date_created.strftime("%Y-%m-%d %H:%M:%S")
        })

    return jsonify({
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "total_students": total_students,
        "students": students_list
    })


@app.route('/log_out')
def log_out():
    session.clear()
    return redirect(url_for('lecturer_login'))

@app.route('/student_log_out')
def student_log_out():
    session.clear()
    return redirect(url_for('students_login'))

@app.route('/api/v1/login', methods=['POST'])
def login():
    data = request.get_json()  # ✅ get JSON body
    username = data.get('username')
    password = data.get('password')

    # Look up user
    user = User.query.filter_by(username=username, role='lecturer').first()

    # If default lecturer doesn’t exist, create it
    if not user and username == "lecturer1":
        lecturer = User(username="lecturer1", role="lecturer")
        lecturer.set_password("secure123")
        db.session.add(lecturer)   # ✅ add correct object
        db.session.commit()
        user = lecturer  # so login works immediately

    # Validate login
    if user and user.check_password(password):
        # Normally APIs return a token/session info instead of redirect
        return jsonify({
            "message": "Login successful",
            "user_id": user.id,
            "role": user.role
        }), 200

    return jsonify({"message": "Invalid lecturer credentials"}), 401

@app.route('/api/v1/students/login', methods=['POST'])
def students_login_api():
    data = request.get_json()  # Get JSON body
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"message": "Username and password are required"}), 400

    # Look up the student user
    user = User.query.filter_by(username=username, role='student').first()

    if user and user.check_password(password):
        # Normally you’d return a token instead of using session in APIs
        session['user_id'] = user.id
        session['role'] = 'student'
        return jsonify({
            "message": "Login successful",
            "user_id": user.id,
            "role": user.role
        }), 200

    return jsonify({"message": "Invalid student credentials"}), 401


if __name__=="__main__":
    app.run(debug=True)
