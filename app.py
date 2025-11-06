from flask import Flask, jsonify, request, render_template
import redis
import mysql.connector
import json
import os

app = Flask(__name__, static_folder="static", template_folder="templates")

# Redis connection (garde si Redis est installé)
cache = redis.Redis(host='localhost', port=6379, db=0)

def get_db_connection():
    conn = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "root"),
        database=os.getenv("MYSQL_DB", "myapp")
    )
    return conn

# page du formulaire
@app.route('/add_user', methods=['GET'])
def add_user_form():
    return render_template('add_user.html')

# route pour créer un utilisateur - accepte form-data et JSON
@app.route('/user', methods=['POST'])
def create_user():
    # 1) si formulaire classique (Content-Type: application/x-www-form-urlencoded)
    if request.form:
        name = request.form.get('name')
        email = request.form.get('email')
    else:
        # 2) sinon on essaie JSON (utile si tu changes plus tard)
        data = request.get_json(silent=True) or {}
        name = data.get('name')
        email = data.get('email')

    if not name or not email:
        return jsonify({"error": "Name and email are required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (name, email) VALUES (%s, %s)", (name, email))
        conn.commit()
        user_id = cursor.lastrowid
        cursor.close()
        conn.close()

        user = {"id": user_id, "name": name, "email": email}

        # stocker dans Redis (optionnel — si Redis présent)
        try:
            cache.set(f"user:{user_id}", json.dumps(user), ex=60)
        except Exception:
            # si Redis n'est pas lancé, on ignore l'erreur pour ne pas casser l'insertion
            pass

        # si on vient du formulaire, on peut afficher un message simple
        if request.form:
            return f"Utilisateur ajouté avec succès ! ID = {user_id}", 201

        return jsonify(user), 201

    except mysql.connector.IntegrityError as e:
        # par ex: email déjà présent (contrainte UNIQUE)
        return jsonify({"error": "Integrity error", "details": str(e)}), 400
    except Exception as e:
        return jsonify({"error": "Server error", "details": str(e)}), 500


# route pour récupérer (existant déjà)
@app.route('/user/<int:user_id>', methods=['GET'])
def get_user(user_id):
    try:
        cached_user = cache.get(f"user:{user_id}")
        if cached_user:
            return jsonify(json.loads(cached_user))

    except Exception:
        # si Redis non disponible -> on continue vers MySQL
        pass

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if not user:
        return jsonify({"error": "User not found"}), 404

    try:
        cache.set(f"user:{user_id}", json.dumps(user), ex=60)
    except Exception:
        pass

    return jsonify(user)


if __name__ == '__main__':
    app.run(debug=True)
