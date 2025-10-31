from flask import Flask, request, jsonify, session, render_template
from flask_cors import CORS
import mysql.connector
import os
import json
import jwt
import datetime
import pytz
import pusher
from dotenv import load_dotenv
from functools import wraps

load_dotenv()

app = Flask(__name__, 
            static_folder='static',
            template_folder='templates',
            static_url_path='')

app.secret_key = os.environ.get('SECRET_KEY', 'clave_secreta_por_defecto')
CORS(app, supports_credentials=True)

# Configurar cabeceras para evitar caché en desarrollo
@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

# Ruta principal que sirve el archivo index.html
@app.route('/')
def index():
    return render_template('index.html')

peru_tz = pytz.timezone('America/Lima')

# Configuración de Pusher para tiempo real
pusher_client = None
pusher_enabled = False

pusher_app_id = os.environ.get('PUSHER_APP_ID')
pusher_key = os.environ.get('PUSHER_KEY')
pusher_secret = os.environ.get('PUSHER_SECRET')
pusher_cluster = os.environ.get('PUSHER_CLUSTER', 'us2')

if pusher_app_id and pusher_key and pusher_secret and pusher_app_id != 'your_app_id':
    pusher_client = pusher.Pusher(
        app_id=pusher_app_id,
        key=pusher_key,
        secret=pusher_secret,
        cluster=pusher_cluster,
        ssl=True
    )
    pusher_enabled = True

def get_db_connection():
    try:
        # Configuración para XAMPP (sin contraseña por defecto)
        db_config = {
            'host': '127.0.0.1',  # Usar 127.0.0.1 en lugar de localhost
            'database': 'chat_local',  # Nombre exacto de la base de datos
            'user': 'root',           # Usuario por defecto de XAMPP
            'password': '',           # Sin contraseña por defecto en XAMPP
            'port': 3306,             # Puerto por defecto de MySQL
            'auth_plugin': 'mysql_native_password'  # Método de autenticación de XAMPP
        }
        
        print("Intentando conectar con la configuración:", {k: v if k != 'password' else '***' for k, v in db_config.items()})
        
        connection = mysql.connector.connect(**db_config)
        print("¡Conexión exitosa a la base de datos!")
        return connection
        
    except mysql.connector.Error as err:
        print("\n¡Error de conexión a la base de datos!")
        print(f"Código de error: {err.errno}")
        print(f"Mensaje de error: {err.msg}")
        print(f"SQL State: {err.sqlstate}")
        print("\nSolución de problemas:")
        print("1. Verifica que el servicio MySQL esté en ejecución en XAMPP")
        print("2. Verifica que el usuario y contraseña sean correctos")
        print("3. Verifica que la base de datos 'chat_local' exista")
        print("4. Verifica que el puerto sea correcto (por defecto 3306)")
        print("5. Si usas XAMPP, asegúrate de que MySQL esté marcado como 'Start' en el panel de control")
        return None

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
            
        try:
            # Eliminar 'Bearer ' del token si está presente
            if token.startswith('Bearer '):
                token = token[7:]
                
            data = jwt.decode(token, app.secret_key, algorithms=['HS256'])
            
            # Verificar que el usuario existe en la base de datos
            conn = get_db_connection()
            if not conn:
                return jsonify({'message': 'Error de conexión a la base de datos'}), 500
                
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT id, username, role FROM users WHERE id = %s', (data['user_id'],))
            current_user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if not current_user:
                return jsonify({'message': 'Usuario no encontrado'}), 404
                
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token expirado'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token inválido'}), 401
        except Exception as e:
            print(f"Error en token_required: {str(e)}")
            return jsonify({'message': 'Error al verificar el token'}), 500
            
        return f(current_user, *args, **kwargs)
        
    return decorated

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        print("Datos recibidos:", data)  # Debug
        
        if not data:
            print("Error: No se recibieron datos JSON")  # Debug
            return jsonify({'message': 'Datos de inicio de sesión no proporcionados'}), 400
            
        username = data.get('username')
        password = data.get('password')
        
        print(f"Intento de login para usuario: {username}")  # Debug
        
        if not username or not password:
            print("Error: Usuario o contraseña faltantes")  # Debug
            return jsonify({'message': 'Usuario y contraseña son requeridos'}), 400
        
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            if not conn:
                print("Error: No se pudo conectar a la base de datos")  # Debug
                return jsonify({'message': 'Error de conexión a la base de datos'}), 500
                
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()
            print("Usuario encontrado:", user)  # Debug
            
            if not user:
                print(f"Usuario no encontrado: {username}")  # Debug
                return jsonify({'message': 'Usuario o contraseña incorrectos'}), 401
                
            # En un entorno real, deberías usar hashes de contraseña
            if user['password'] != password:
                print("Contraseña incorrecta")  # Debug
                return jsonify({'message': 'Usuario o contraseña incorrectos'}), 401
                
            # Crear token JWT
            token = jwt.encode({
                'user_id': user['id'],
                'username': user['username'],
                'role': user['role'],
                'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
            }, app.secret_key, algorithm='HS256')
            
            print("Login exitoso para:", username)  # Debug
            
            return jsonify({
                'message': 'Inicio de sesión exitoso',
                'token': token,
                'user': {
                    'id': user['id'],
                    'username': user['username'],
                    'role': user['role']
                }
            }), 200
            
        except Exception as e:
            print(f"Error en el login: {str(e)}")  # Debug
            import traceback
            traceback.print_exc()
            return jsonify({'message': 'Error en el servidor'}), 500
            
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
                
    except Exception as e:
        print(f"Error general en la función login: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Error en el servidor'}), 500

@app.route('/api/user', methods=['GET'])
@token_required
def get_user(current_user):
    return jsonify({
        'id': current_user['id'],
        'username': current_user['username'],
        'role': current_user['role']
    }), 200

@app.route('/api/conversations', methods=['GET'])
@token_required
def get_conversations(current_user):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'message': 'Error de conexión a la base de datos'}), 500
            
        cursor = conn.cursor(dictionary=True)
        
        # Si es admin, obtener todas las conversaciones
        if current_user['role'] == 'admin':
            cursor.execute('''
                SELECT c.*, u.username as created_by_username 
                FROM conversations c
                LEFT JOIN users u ON c.created_by = u.id
                ORDER BY c.created_at DESC
            ''')
        else:
            # Si es usuario normal, solo obtener sus conversaciones
            cursor.execute('''
                SELECT DISTINCT c.*, u.username as created_by_username
                FROM conversations c
                JOIN conversation_members cm ON c.id = cm.conversation_id
                LEFT JOIN users u ON c.created_by = u.id
                WHERE cm.user_id = %s
                ORDER BY c.created_at DESC
            ''', (current_user['id'],))
            
        conversations = cursor.fetchall()
        
        # Asegurar que existe el chat General y que el usuario es miembro
        cursor.execute('''
            SELECT * FROM conversations 
            WHERE name = 'General' AND type = 'group' 
            LIMIT 1
        ''')
        general_chat = cursor.fetchone()
        
        if not general_chat:
            # Crear el chat General si no existe
            cursor.execute('''
                INSERT INTO conversations (name, type, created_by)
                VALUES ('General', 'group', %s)
            ''', (current_user['id'],))
            conn.commit()
            general_chat_id = cursor.lastrowid
        else:
            general_chat_id = general_chat['id']
        
        # Verificar si el usuario ya es miembro del chat General
        cursor.execute('''
            SELECT 1 FROM conversation_members 
            WHERE conversation_id = %s AND user_id = %s
        ''', (general_chat_id, current_user['id']))
        
        is_member = cursor.fetchone()
        
        if not is_member:
            # Agregar al usuario al chat General
            cursor.execute('''
                INSERT INTO conversation_members (conversation_id, user_id)
                VALUES (%s, %s)
            ''', (general_chat_id, current_user['id']))
            conn.commit()
        
        # Si no había conversaciones, recargarlas después de agregar al usuario
        if not conversations:
            if current_user['role'] == 'admin':
                cursor.execute('''
                    SELECT c.*, u.username as created_by_username 
                    FROM conversations c
                    LEFT JOIN users u ON c.created_by = u.id
                    ORDER BY c.created_at DESC
                ''')
            else:
                cursor.execute('''
                    SELECT DISTINCT c.*, u.username as created_by_username
                    FROM conversations c
                    JOIN conversation_members cm ON c.id = cm.conversation_id
                    LEFT JOIN users u ON c.created_by = u.id
                    WHERE cm.user_id = %s
                    ORDER BY c.created_at DESC
                ''', (current_user['id'],))
            
            conversations = cursor.fetchall()
        
        # Obtener lista de usuarios disponibles para chatear
        available_users = []
        if current_user['role'] == 'admin':
            # Admin puede ver todos los usuarios excepto él mismo
            cursor.execute('''
                SELECT id, username, role 
                FROM users 
                WHERE id != %s
                ORDER BY username ASC
            ''', (current_user['id'],))
            available_users = cursor.fetchall()
        else:
            # Usuarios normales solo pueden ver al admin
            cursor.execute('''
                SELECT id, username, role 
                FROM users 
                WHERE role = 'admin'
                ORDER BY username ASC
            ''')
            available_users = cursor.fetchall()
            
        return jsonify({
            'conversations': conversations,
            'available_users': available_users
        }), 200
        
    except Exception as e:
        print(f"Error al obtener conversaciones: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Error al cargar conversaciones'}), 500
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route('/api/messages/<int:conversation_id>', methods=['GET'])
@token_required
def get_messages(current_user, conversation_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'message': 'Error de conexión a la base de datos'}), 500
        
        cursor = conn.cursor(dictionary=True)
        
        # Verificar que el usuario pertenece a la conversación
        cursor.execute('''
            SELECT 1 FROM conversation_members 
            WHERE conversation_id = %s AND user_id = %s
        ''', (conversation_id, current_user['id']))
        
        if not cursor.fetchone():
            return jsonify({'message': 'No tienes permiso para ver esta conversación'}), 403
        
        # Obtener mensajes de la conversación
        cursor.execute('''
            SELECT m.id, m.conversation_id, m.sender_id, m.content, m.created_at, u.username as sender_name 
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.conversation_id = %s
            ORDER BY m.created_at ASC
        ''', (conversation_id,))
        
        messages = cursor.fetchall()
        
        # Convertir datetime a string para JSON
        for message in messages:
            if message.get('created_at'):
                message['created_at'] = message['created_at'].isoformat()
        
        return jsonify(messages), 200
        
    except Exception as e:
        print(f"Error al obtener mensajes: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Error al cargar mensajes'}), 500
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route('/api/messages', methods=['POST'])
@token_required
def send_message(current_user):
    conn = None
    cursor = None
    try:
        data = request.get_json()
        conversation_id = data.get('conversation_id')
        content = data.get('content')
        
        if not conversation_id or not content:
            return jsonify({'message': 'ID de conversación y contenido son requeridos'}), 400
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'message': 'Error de conexión a la base de datos'}), 500
        
        cursor = conn.cursor(dictionary=True)
        
        # Verificar que el usuario pertenece a la conversación
        cursor.execute('''
            SELECT 1 FROM conversation_members 
            WHERE conversation_id = %s AND user_id = %s
        ''', (conversation_id, current_user['id']))
        
        if not cursor.fetchone():
            return jsonify({'message': 'No tienes permiso para enviar mensajes a esta conversación'}), 403
        
        # Insertar mensaje
        cursor.execute('''
            INSERT INTO messages (conversation_id, sender_id, content)
            VALUES (%s, %s, %s)
        ''', (conversation_id, current_user['id'], content))
        
        conn.commit()
        message_id = cursor.lastrowid
        
        # Obtener detalles del mensaje para enviar por Pusher
        cursor.execute('''
            SELECT m.id, m.conversation_id, m.sender_id, m.content, m.created_at, u.username as sender_name 
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.id = %s
        ''', (message_id,))
        
        message = cursor.fetchone()
        
        # Convertir datetime a string para JSON
        if message and message.get('created_at'):
            message['created_at'] = message['created_at'].isoformat()
        
        # Enviar mensaje por Pusher (no bloquear si falla)
        if pusher_enabled and pusher_client:
            try:
                pusher_client.trigger(f'conversation-{conversation_id}', 'new-message', message)
            except Exception as pusher_error:
                print(f"Error al enviar por Pusher (no crítico): {str(pusher_error)}")
        
        return jsonify(message), 201
        
    except Exception as e:
        print(f"Error al enviar mensaje: {str(e)}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return jsonify({'message': 'Error al enviar el mensaje'}), 500
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# Ruta para obtener todos los usuarios (solo admin)
@app.route('/api/users', methods=['GET'])
@token_required
def get_users(current_user):
    if current_user['role'] != 'admin':
        return jsonify({'message': 'No autorizado'}), 403
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Error de conexión a la base de datos'}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, username, role, created_at FROM users')
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return jsonify(users), 200

# Ruta para crear o obtener una conversación privada
@app.route('/api/conversations/private', methods=['POST'])
@token_required
def create_or_get_private_conversation(current_user):
    conn = None
    cursor = None
    try:
        data = request.get_json()
        other_user_id = data.get('user_id')
        
        if not other_user_id:
            return jsonify({'message': 'ID de usuario es requerido'}), 400
        
        # Validar permisos: usuarios normales solo pueden chatear con admin
        if current_user['role'] != 'admin':
            cursor_temp = get_db_connection().cursor(dictionary=True)
            cursor_temp.execute('SELECT role FROM users WHERE id = %s', (other_user_id,))
            other_user = cursor_temp.fetchone()
            cursor_temp.close()
            
            if not other_user or other_user['role'] != 'admin':
                return jsonify({'message': 'Solo puedes chatear con el administrador'}), 403
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'message': 'Error de conexión a la base de datos'}), 500
        
        cursor = conn.cursor(dictionary=True)
        
        # Verificar si ya existe una conversación privada entre estos usuarios
        cursor.execute('''
            SELECT c.id, c.name, c.type
            FROM conversations c
            JOIN conversation_members cm1 ON c.id = cm1.conversation_id
            JOIN conversation_members cm2 ON c.id = cm2.conversation_id
            WHERE c.type = 'private' 
            AND cm1.user_id = %s 
            AND cm2.user_id = %s
        ''', (current_user['id'], other_user_id))
        
        existing_conversation = cursor.fetchone()
        
        if existing_conversation:
            # Retornar la conversación existente
            return jsonify({
                'conversation': existing_conversation,
                'is_new': False
            }), 200
        
        # Obtener el nombre del otro usuario para el nombre de la conversación
        cursor.execute('SELECT username FROM users WHERE id = %s', (other_user_id,))
        other_user = cursor.fetchone()
        conversation_name = f"Chat con {other_user['username']}" if other_user else "Chat privado"
        
        # Crear nueva conversación privada
        cursor.execute('''
            INSERT INTO conversations (name, type, created_by)
            VALUES (%s, 'private', %s)
        ''', (conversation_name, current_user['id']))
        
        conversation_id = cursor.lastrowid
        
        # Agregar usuarios a la conversación
        cursor.execute('''
            INSERT INTO conversation_members (conversation_id, user_id)
            VALUES (%s, %s), (%s, %s)
        ''', (conversation_id, current_user['id'], conversation_id, other_user_id))
        
        conn.commit()
        
        # Obtener la conversación creada
        cursor.execute('''
            SELECT id, name, type, created_by, created_at
            FROM conversations
            WHERE id = %s
        ''', (conversation_id,))
        new_conversation = cursor.fetchone()
        
        if new_conversation and new_conversation.get('created_at'):
            new_conversation['created_at'] = new_conversation['created_at'].isoformat()
        
        return jsonify({
            'conversation': new_conversation,
            'is_new': True
        }), 201
        
    except Exception as e:
        print(f"Error al crear conversación: {str(e)}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return jsonify({'message': f'Error al crear la conversación: {str(e)}'}), 500
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# Endpoint para autenticación de Pusher
@app.route('/pusher/auth', methods=['POST'])
@token_required
def pusher_auth(current_user):
    try:
        if not pusher_enabled or not pusher_client:
            return jsonify({'message': 'Pusher no está habilitado'}), 503
            
        socket_id = request.form.get('socket_id')
        channel_name = request.form.get('channel_name')
        
        if not socket_id or not channel_name:
            return jsonify({'message': 'socket_id y channel_name son requeridos'}), 400
        
        # Autenticar el canal privado
        auth = pusher_client.authenticate(
            channel=channel_name,
            socket_id=socket_id,
            custom_data={
                'user_id': str(current_user['id']),
                'user_info': {
                    'name': current_user['username'],
                    'role': current_user['role']
                }
            }
        )
        
        return jsonify(auth)
        
    except Exception as e:
        print(f"Error en autenticación de Pusher: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Error en la autenticación de Pusher'}), 500

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'OK', 'message': 'Server running'}), 200

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
