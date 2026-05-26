import qrcode
import mysql.connector
import os

# create folder
os.makedirs("static/qrcodes", exist_ok=True)

# connect DB
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="attendence_db"
)

cursor = conn.cursor()

# get students
cursor.execute("SELECT student_id FROM student")
students = cursor.fetchall()

for s in students:
    student_id = str(s[0])
   

    img = qrcode.make(student_id)
    img.save(f"static/qrcodes/{student_id}.png")

print("QR Codes Generated!")