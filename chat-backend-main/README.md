# Chat en Tiempo Real - Backend


###  Base de Datos
```sql
USE chat_local;


-- Crear tabla de usuarios
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(100) NOT NULL,
    role ENUM('admin','user') DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insertar cuenta de administrador
INSERT INTO users (username, password, role)
VALUES ('admin', 'admin123', 'admin');

-- Crear tabla de conversaciones
CREATE TABLE IF NOT EXISTS conversations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    type ENUM('private','group') DEFAULT 'private',
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- Crear tabla de miembros de conversación
CREATE TABLE IF NOT EXISTS conversation_members (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    user_id INT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Crear tabla de mensajes
CREATE TABLE IF NOT EXISTS messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id INT NOT NULL,
    sender_id INT NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Crear vista de mensajes recientes (últimos 50)
CREATE OR REPLACE VIEW mensajes_recientes AS
SELECT 
    m.id,
    u.username AS remitente,
    c.name AS conversacion,
    m.content AS mensaje,
    m.created_at AS fecha_envio,
    DATE_FORMAT(m.created_at, '%H:%i:%s') AS hora
FROM messages m
JOIN users u ON m.sender_id = u.id
JOIN conversations c ON m.conversation_id = c.id
ORDER BY m.created_at DESC
LIMIT 50;

-- Crear índices
CREATE INDEX idx_mensajes_timestamp ON messages(created_at DESC);
CREATE INDEX idx_mensajes_conversation ON messages(conversation_id);
CREATE INDEX idx_users_username ON users(username);

-- Crear chat general
INSERT INTO conversations (name, type, created_by)
VALUES ('Chat General', 'group', 1);

-- Agregar el administrador al chat general
INSERT INTO conversation_members (conversation_id, user_id)
VALUES (1, 1);


## 📝 Notas

- El chat funciona con o sin Pusher
- Si Pusher no está disponible, usa polling cada 3 segundos
- La zona horaria está configurada para Lima, Perú
- Los mensajes se almacenan en MySQL con charset utf8mb4
    