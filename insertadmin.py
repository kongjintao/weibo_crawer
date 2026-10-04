from werkzeug.security import generate_password_hash
import pymysql

conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
cursor = conn.cursor()
username = 'admin'
password = generate_password_hash('admin123')
cursor.execute("INSERT INTO admin_users (username, password) VALUES (%s, %s)", (username, password))
conn.commit()
conn.close()
