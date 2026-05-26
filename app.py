from flask import Flask, render_template, request, redirect, session
import mysql.connector #type:ignore
import qrcode
import os
from datetime import date

app = Flask(__name__)
app.secret_key = "secret123"

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="attendence_db"
    )


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/log')
def login_page():
    return render_template('lp.html')

@app.route('/reg')
def register():
    return render_template('parent_reg.html')

#-----admin----
@app.route('/admin')
def admin():
    return render_template('admin.html')





@app.route('/scan')
def scan():
    return render_template('scan.html')



@app.route('/addteacher')
def addteacher():
    return render_template('addteacher.html')




#-------parent-------
@app.route('/viewparent')
def viewparent():
    return render_template('hparent.html')

@app.route('/pattendance')
def pattendance():
    return render_template('pattendance.html')

@app.route('/parent_login_page')
def parent_login_page():
    return render_template('parent_login.html')

@app.route('/pnotification')
def pnotification():
    return render_template('pnotification.html')


#-----teacher-----


@app.route('/taddstudent')
def taddstudent():
    return render_template('taddstudents.html')

@app.route('/tstudents')
def tstudent():
    return render_template('tstudents.html')


@app.route('/t_login')
def t_login():
    return render_template('teacher_login.html')

@app.route('/treports')
def treports():
    return render_template('treports.html')


@app.route('/parent_register', methods=['GET', 'POST'])
def parent_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        phone = request.form['phone']
        relation = request.form['relation']
        classes = request.form['classes']
        roll_no = request.form['roll_no']

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT student_id FROM student WHERE classes=%s AND roll_no=%s",
            (classes, roll_no)
        )
        student = cursor.fetchone()

        if not student:
            return "Student not found"

        student_id = student[0]

       
        cursor.execute(
            "SELECT COUNT(*) FROM student_parent WHERE student_id=%s",
            (student_id,)
        )
        count = cursor.fetchone()[0]

        if count >= 2:
            return "Only 2 parents allowed"

       
        cursor.execute(
            "SELECT * FROM student_parent WHERE student_id=%s AND relation=%s",
            (student_id, relation)
        )
        if cursor.fetchone():
            return f"{relation} already registered"

       
        cursor.execute(
            "INSERT INTO parents (name, email, password, phone, relation, classes, roll_no) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (name, email, password, phone, relation, classes, roll_no)
        )
        conn.commit()

        parent_id = cursor.lastrowid

     
        cursor.execute(
            "INSERT INTO student_parent (student_id, parent_id, relation) VALUES (%s, %s, %s)",
            (student_id, parent_id, relation)
        )
        conn.commit()

        return redirect("/log")

    return render_template('parent_register.html')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT * FROM admin WHERE email=%s AND password=%s",
            (email, password)
        )
        user = cur.fetchone()

        if user:
            session['admin_id'] = user[0]
            session['role'] = user[4]  

           
            if user[4] == 'admin':
                return redirect('/admin_dashboard')

            elif user[4] == 'principal':
                return redirect('/principle')

        return "Invalid Credentials"

    return render_template('admin_login.html')


@app.route('/aptview')
def parent_view():

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM parents")
    parents = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('aptview.html', parents=parents)

@app.route('/applview')
def principal_view():

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM admin WHERE role='principal'")
    principals = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('applview.html', principals=principals)

@app.route('/notify_parents/<cls>', methods=['POST'])
def notify_parents(cls):

    conn = get_db()
    cur = conn.cursor()

    # ✅ Step 1: total class days
    cur.execute("""
        SELECT COUNT(DISTINCT a.date)
        FROM attendance a
        JOIN student s ON s.student_id = a.student_id
        WHERE s.classes = %s
    """, (cls,))
    total_days = cur.fetchone()[0] or 0

    print("Total class days:", total_days)

    # ❗ If no classes conducted → no notifications
    if total_days == 0:
        return "No attendance data yet ❌"

    # ✅ Step 2: get students
    cur.execute("""
        SELECT 
            s.student_id,
            s.name,
            s.roll_no,
            COUNT(CASE WHEN a.status='present' THEN 1 END) AS present_days
        FROM student s
        LEFT JOIN attendance a ON s.student_id = a.student_id
        WHERE s.classes = %s
        GROUP BY s.student_id
    """, (cls,))

    students = cur.fetchall()

    notified = 0

    for s in students:
        student_id, name, roll_no, present = s

        percentage = (present / total_days) * 100 if total_days > 0 else 0

        print(f"{name} → {percentage}%")

        # ✅ Only low attendance
        if percentage >= 75:
            continue

        # ✅ Step 3: find parents using mapping table
        cur.execute("""
            SELECT p.parent_id
            FROM student_parent sp
            JOIN parents p ON p.parent_id = sp.parent_id
            WHERE sp.student_id = %s
        """, (student_id,))

        parents = cur.fetchall()

        print("Parents:", parents)

        for p in parents:
            parent_id = p[0]

            message = f"{name} has low attendance ({round(percentage,2)}%)"

            # ✅ Insert notification
            cur.execute("""
                INSERT INTO notifications (parent_id, student_id, message)
                VALUES (%s, %s, %s)
            """, (parent_id, student_id, message))

            notified += 1

    conn.commit()
    cur.close()
    conn.close()

    return f"{notified} notifications sent ✅"

@app.route('/parent_notifications')
def parent_notifications():

    if 'parent_id' not in session:
        return redirect('/parent_login')

    parent_id = session['parent_id']

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT message, created_at, is_read
        FROM notifications
        WHERE parent_id=%s
        ORDER BY created_at DESC
    """, (parent_id,))

    data = cur.fetchall()

    # 🔔 mark as read
    cur.execute("UPDATE notifications SET is_read=1 WHERE parent_id=%s", (parent_id,))
    conn.commit()

    cur.close()
    conn.close()

    return render_template("pnotification.html", data=data)


@app.route('/principle')
def principle():
    if 'admin_id' not in session or session.get('role') != 'principal':
        return redirect('/admin_login')

    conn = get_db()
    cur = conn.cursor()

    classes = ['8', '9', '10']
    dashboard = []

    for cls in classes:

        # ✅ total students
        cur.execute("SELECT COUNT(*) FROM student WHERE classes=%s", (cls,))
        total_students = cur.fetchone()[0]

        # ✅ attendance percentage
        cur.execute("""
            SELECT 
                COUNT(CASE WHEN a.status='present' THEN 1 END),
                COUNT(a.student_id)
            FROM student s
            LEFT JOIN attendance a 
            ON s.student_id = a.student_id
            WHERE s.classes=%s
        """, (cls,))

        present, total = cur.fetchone()

        percentage = 0
        if total and total > 0:
            percentage = round((present / total) * 100, 2)

        dashboard.append({
            "class": cls,
            "students": total_students,
            "percentage": percentage
        })

    cur.close()
    conn.close()

    return render_template('principle.html', dashboard=dashboard)
# ---------------- LOGIN ----------------

@app.route('/hattendance_report/<cls>')
def hattendance_report(cls):

    conn = get_db()
    cur = conn.cursor()

    # ✅ Step 1: Get TOTAL CLASS DAYS (same for all students)
    cur.execute("""
        SELECT COUNT(DISTINCT a.date)
        FROM attendance a
        JOIN student s ON s.student_id = a.student_id
        WHERE s.classes = %s
    """, (cls,))
    
    total_days = cur.fetchone()[0] or 0

    # ✅ Step 2: Get PRESENT DAYS per student
    cur.execute("""
        SELECT 
            s.student_id,
            s.name,
            s.roll_no,
            COUNT(CASE WHEN a.status='present' THEN 1 END) AS present_days
        FROM student s
        LEFT JOIN attendance a ON s.student_id = a.student_id
        WHERE s.classes = %s
        GROUP BY s.student_id
        ORDER BY s.roll_no
    """, (cls,))

    data = cur.fetchall()

    report = []

    for row in data:
        student_id, name, roll, present = row

        # ✅ Correct percentage
        percentage = 0
        if total_days > 0:
            percentage = round((present / total_days) * 100, 2)

        # 🎨 color logic
        if percentage >= 75:
            color = "green"
        elif percentage >= 50:
            color = "orange"
        else:
            color = "red"

        report.append({
            "id": student_id,
            "name": name,
            "roll": roll,
            "total": total_days,   # ✅ SAME for all students
            "present": present,
            "percentage": percentage,
            "color": color
        })

    cur.close()
    conn.close()

    return render_template("pattendance_report.html", report=report, cls=cls)

@app.route('/parent_login', methods=['GET', 'POST'])
def parent_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        cur = conn.cursor()

        # 🔍 Check parent table
        cur.execute(
            "SELECT * FROM parents WHERE email=%s AND password=%s",
            (email, password)
        )
        parent = cur.fetchone()

        if parent:
            session['parent_id'] = parent[0]
            session['role'] = 'parent'
            return render_template('parent.html')


        cur.close()
        conn.close()

        return "Invalid email or password"

    return redirect('/parent_dashboard')




@app.route('/class/<cls>')
def class_students(cls):

    conn = get_db()
    cur = conn.cursor()

    # ✅ IMPORTANT: match your DB type
    cur.execute("SELECT * FROM student WHERE classes=%s", (cls,))
    students = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('class_students.html', students=students, cls=cls)


@app.route('/admin_dashboard')
def admin_dashboard():

    if 'admin_id' not in session:
        return redirect('/admin_login')

    conn = get_db()
    cur = conn.cursor()

    # ✅ Counts
    cur.execute("SELECT COUNT(*) FROM teacher")
    teacher_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM parents")
    parent_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM admin WHERE role='principal'")
    principal_count = cur.fetchone()[0]

    cur.close()
    conn.close()

    return render_template(
        'admin.html',
        teacher_count=teacher_count,
        parent_count=parent_count,
        principal_count=principal_count
    )

@app.route('/atview')
def teacher_view():

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM teacher")
    teachers = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('atview.html', teachers=teachers)



@app.route('/view_students')
def view_students():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM student")
    students = cur.fetchall()
    conn.commit()
    cur.close()
    conn.close()
    return render_template('view_students.html', students=students)


@app.route('/addteacher', methods=['GET', 'POST'])
def add_teacher():

    if session.get('role') not in ['admin', 'principal']:
        return redirect('/admin_login')

    conn = get_db()
    cur = conn.cursor()

   
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        phone = request.form['phone']
        class_assigned = request.form['class_assigned']

        # check duplicate
        cur.execute("SELECT * FROM teacher WHERE email=%s", (email,))
        if cur.fetchone():
            return "Teacher already exists"

        # insert
        cur.execute("""
            INSERT INTO teacher (name, email, password, phone, class_assigned)
            VALUES (%s, %s, %s, %s, %s)
        """, (name, email, password, phone, class_assigned))

        conn.commit()

    cur.execute("SELECT * FROM teacher")
    teachers = cur.fetchall()

    print("DEBUG:", teachers)   # 👈 VERY IMPORTANT

    cur.close()
    conn.close()

    return render_template('view_teacher.html', teachers=teachers)


@app.route('/viewteacher')
def view_teachers():
   
    if session.get('role') not in ['admin', 'principal']:
        return redirect('/log')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM teacher")
    teachers = cur.fetchall()
  
    cur.close()
    conn.close()

    return render_template('view_teacher.html', teachers=teachers)


@app.route('/delete_teacher/<int:id>')
def delete_teacher(id):

    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM teacher WHERE teacher_id=%s", (id,))
    conn.commit()

    cur.close()
    conn.close()

    return redirect('/addteacher')




@app.route('/edit_teacher/<int:id>', methods=['GET', 'POST'])
def edit_teacher(id):

    conn = get_db()
    cur = conn.cursor()

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        class_assigned = request.form['class_assigned']

        cur.execute("""
            UPDATE teacher 
            SET name=%s, email=%s, phone=%s, class_assigned=%s
            WHERE teacher_id=%s
        """, (name, email, phone, class_assigned, id))

        conn.commit()
        return redirect('/addteacher')

    # GET → fetch existing data
    cur.execute("SELECT * FROM teacher WHERE teacher_id=%s", (id,))
    teacher = cur.fetchone()

    return render_template('edit_teacher.html', teacher=teacher)



#----teacherlogin---
@app.route('/teacher_login', methods=['GET','POST'])
def teacher_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        cur = conn.cursor()

        cur.execute("SELECT * FROM teacher WHERE email=%s AND password=%s", (email, password))
        teacher = cur.fetchone()

        if teacher:
            session['teacher_id'] = teacher[0]
            session['class'] = teacher[5]   
            return redirect('/teacher_dashboard')

    return render_template('teacher_login.html')


@app.route('/teacher_dashboard')
def teacher_dashboard():

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    class_assigned = session['class']

    conn = get_db()
    cur = conn.cursor()

    # ✅ Fetch only that class students
    cur.execute("SELECT * FROM student WHERE classes=%s", (class_assigned,))
    students = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('teacher.html', students=students, cls=class_assigned)

# ---------------- ADD Student ----------------
@app.route('/addstudent', methods=['POST'])
def student_register():

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    name = request.form['name']
    phone = request.form['phone']
    dob = request.form['dob']
    gender = request.form['gender']
    roll_no = request.form['roll_no']

    classes = session['class']

    conn = get_db()
    cur = conn.cursor()

    # ✅ Insert student FIRST
    cur.execute("""
        INSERT INTO student(name,phone,dob,gender,classes,roll_no)
        VALUES(%s,%s,%s,%s,%s,%s)
    """,(name,phone,dob,gender,classes,roll_no))

    conn.commit()

    # ✅ NOW get student_id
    student_id = cur.lastrowid

    # ✅ Generate QR AFTER insert
  

    os.makedirs("static/qrcodes", exist_ok=True)

    img = qrcode.make(str(student_id))
    img.save(f"static/qrcodes/{student_id}.png")

    cur.close()
    conn.close()

    return redirect('/teacher_dashboard')

@app.route('/delete_student/<int:id>')
def delete_student(id):

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    conn = get_db()
    cur = conn.cursor()

    # ✅ Ensure student belongs to teacher's class
    cur.execute("SELECT classes FROM student WHERE student_id=%s", (id,))
    student = cur.fetchone()

    if not student or str(student[0]) != str(session['class']):
        return "Not allowed ❌"

    # ✅ Delete student
    cur.execute("DELETE FROM student WHERE student_id=%s", (id,))
    conn.commit()

    cur.close()
    conn.close()

    # ❗ Optional: delete QR image also
    import os
    qr_path = f"static/qrcodes/{id}.png"
    if os.path.exists(qr_path):
        os.remove(qr_path)

    return redirect('/teacher_dashboard')


@app.route('/edit_student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    conn = get_db()
    cur = conn.cursor()

    # ✅ Check class ownership
    cur.execute("SELECT * FROM student WHERE student_id=%s", (id,))
    student = cur.fetchone()

    if not student or str(student[5]) != str(session['class']):
        return "Not allowed ❌"

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']
        dob = request.form['dob']
        gender = request.form['gender']
        roll_no = request.form['roll_no']

        cur.execute("""
            UPDATE student
            SET name=%s, phone=%s, dob=%s, gender=%s, roll_no=%s
            WHERE student_id=%s
        """, (name, phone, dob, gender, roll_no, id))

        conn.commit()
        return redirect('/teacher_dashboard')

    return render_template('edit_student.html', student=student)


from datetime import date

@app.route('/scan_qr', methods=['POST'])
def scan_qr():

    if 'teacher_id' not in session:
        return "Unauthorized ❌"

    student_id = request.form['student_id']
    today = date.today().strftime('%Y-%m-%d')

    conn = get_db()
    cur = conn.cursor()

    # ✅ Check student exists
    cur.execute("SELECT * FROM student WHERE student_id=%s", (student_id,))
    student = cur.fetchone()

    if not student:
        return "Invalid QR ❌"

    # ✅ Check teacher class
    cur.execute("SELECT class_assigned FROM teacher WHERE teacher_id=%s", (session['teacher_id'],))
    teacher_class = cur.fetchone()[0]

    if str(student[5]) != str(teacher_class):
        return "Not your class ❌"

    # ✅ Prevent duplicate
    cur.execute(
        "SELECT * FROM attendance WHERE student_id=%s AND date=%s",
        (student_id, today)
    )
    if cur.fetchone():
        return "Already Marked Today ⚠️"

    # ✅ Insert attendance
    cur.execute(
        "INSERT INTO attendance (student_id, date, status, teacher_id) VALUES (%s,%s,%s,%s)",
        (student_id, today, 'present', session['teacher_id'])
    )

    conn.commit()
    cur.close()
    conn.close()

    return "Attendance Marked ✅"


@app.route('/hattendance')
def hattendance():
    return render_template('hattendance.html')


@app.route('/principal_attendance/<cls>')
def principal_attendance(cls):
    if session.get('role') != 'principal':
        return redirect('/admin_login')

    conn = get_db()
    cur = conn.cursor()

    # join student + attendance
    cur.execute("""
        SELECT s.student_id, s.name, s.roll_no, s.classes,
               a.date, a.status
        FROM student s
        LEFT JOIN attendance a ON s.student_id = a.student_id
        WHERE s.classes = %s
        ORDER BY s.roll_no, a.date DESC
    """, (cls,))
    rows = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('principal_attendance.html', rows=rows, cls=cls)

@app.route('/tattendance')
def tattendance():

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    cls = session['class']

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        SELECT 
    s.student_id,
    s.name,
    s.roll_no,
    a.date,
    a.status
FROM student s
LEFT JOIN attendance a 
ON s.student_id = a.student_id 
AND a.date = CURDATE()
WHERE s.classes = %s
ORDER BY s.roll_no
    """, (cls,))
    rows = cur.fetchall()

    cur.close()
    conn.close()

    return render_template('tattendance.html', rows=rows, cls=cls)

@app.route('/attendance_by_date', methods=['GET', 'POST'])
def attendance_by_date():

    if 'teacher_id' not in session:
        return redirect('/teacher_login')

    selected_date = None
    students = []

    conn = get_db()
    cur = conn.cursor()

    if request.method == 'POST':
        selected_date = request.form['date']

        cur.execute("""
            SELECT 
                s.student_id,
                s.name,
                s.roll_no,
                a.date,
                a.status
            FROM student s
            LEFT JOIN attendance a 
            ON s.student_id = a.student_id 
            AND a.date = %s
            WHERE s.classes = %s
            ORDER BY s.roll_no
        """, (selected_date, session['class']))

        students = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'attendance_history.html',
        students=students,
        selected_date=selected_date
    )

@app.route('/parent_attendance')
def parent_attendance():

    if 'parent_id' not in session:
        return redirect('/parent_login')

    conn = get_db()
    cur = conn.cursor()

    # ✅ Get child
    cur.execute("""
        SELECT s.student_id, s.name, s.classes
        FROM student s
        JOIN student_parent sp 
        ON s.student_id = sp.student_id
        WHERE sp.parent_id=%s
    """, (session['parent_id'],))

    child = cur.fetchone()

    if not child:
        return "Child not found"

    student_id = child[0]
    student_name = child[1]
    student_class = child[2]

    # ✅ Get ALL class attendance dates
    cur.execute("""
        SELECT DISTINCT a.date
        FROM attendance a
        JOIN student s ON a.student_id = s.student_id
        WHERE s.classes=%s
        ORDER BY a.date DESC
    """, (student_class,))

    dates = cur.fetchall()

    attendance_rows = []

    # ✅ Check child attendance for every date
    for d in dates:

        att_date = d[0]

        cur.execute("""
            SELECT status
            FROM attendance
            WHERE student_id=%s AND date=%s
        """, (student_id, att_date))

        status = cur.fetchone()

        if status:
            final_status = status[0]
        else:
            final_status = "absent"

        attendance_rows.append((att_date, final_status))

    cur.close()
    conn.close()

    return render_template(
        'pattendance.html',
        rows=attendance_rows,
        name=student_name
    )

@app.route('/parent_dashboard')
def parent_dashboard():

    if 'parent_id' not in session:
        return redirect('/parent_login')

    parent_id = session['parent_id']

    conn = get_db()
    cur = conn.cursor()

    # ✅ Get student using mapping
    cur.execute("""
        SELECT s.student_id, s.name, s.classes
        FROM student s
        JOIN student_parent sp ON s.student_id = sp.student_id
        WHERE sp.parent_id=%s
    """, (parent_id,))

    student = cur.fetchone()

    if not student:
        return "No student linked ❌"

    student_id = student[0]
    student_name = student[1]
    student_class = student[2]

    # ✅ Attendance %
    cur.execute("""
        SELECT 
            COUNT(CASE WHEN status='present' THEN 1 END),
            COUNT(*)
        FROM attendance
        WHERE student_id=%s
    """, (student_id,))

    present, total = cur.fetchone()

    percentage = 0
    if total and total > 0:
        percentage = round((present / total) * 100, 2)

    # ✅ Weekly attendance (last 7 days)
    cur.execute("""
        SELECT date, status 
        FROM attendance
        WHERE student_id=%s
        ORDER BY date DESC
        LIMIT 7
    """, (student_id,))

    attendance_data = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'parent.html',
        name=student_name,
        cls=student_class,
        percentage=percentage,
        attendance=attendance_data
    )






@app.route('/logout')
def logout():
    session.clear()  
    return redirect('/')

    return render_template('student_dashboard.html', data=data)
app.run(debug=True)