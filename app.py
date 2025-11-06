from flask import Flask, jsonify
import redis
import mysql.connector
import json

app = Flask(__name__)

# Redis connection
cache = redis.Redis(host='localhost', port=6379, db=0)

# MySQL connection
def get_db_connection():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="myapp"
    )
    return conn

@app.route('/user/<int:user_id>')
def get_user(user_id):
    cached_user = cache.get(f"user:{user_id}")
    if cached_user:
        return jsonify(json.loads(cached_user))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if not user:
        return jsonify({"error": "User not found"}), 404

    cache.set(f"user:{user_id}", json.dumps(user), ex=60)
    return jsonify(user)

if __name__ == '__main__':
    app.run(debug=True)
