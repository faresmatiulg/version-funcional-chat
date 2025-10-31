// ⚙️ CONFIGURACIÓN DE LA API
// Cambia esta URL por la de tu backend en Render cuando despliegues
const API_BASE_URL = window.location.hostname === 'localhost' 
    ? 'http://localhost:5000'
    : 'https://chat-backend-6odp.onrender.com'; // 👈 Reemplaza con tu URL de Render

// Variables globales
let currentUser = null;
let currentConversationId = null;
let pusher = null;
let channel = null;

// Elementos del DOM
const loginModal = document.getElementById('loginModal');
const loginForm = document.getElementById('loginForm');
const usernameInput = document.getElementById('username');
const passwordInput = document.getElementById('password');
const loginError = document.getElementById('loginError');
const userInfo = document.getElementById('userInfo');
const usernameDisplay = document.getElementById('usernameDisplay');
const logoutBtn = document.getElementById('logoutBtn');
const conversationList = document.getElementById('conversationList');
const messagesContainer = document.getElementById('messages');
const messageForm = document.getElementById('messageForm');
const messageInput = document.getElementById('messageInput');
const currentChatName = document.getElementById('currentChatName');

// Inicialización
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    setupEventListeners();
});

// Verificar autenticación
function checkAuth() {
    const token = localStorage.getItem('token');
    if (token) {
        // Validar token con el servidor
        fetch(`${API_BASE_URL}/api/user`, {
            headers: {
                'Authorization': `Bearer ${token}`
            }
        })
        .then(response => {
            if (response.ok) {
                return response.json();
            }
            throw new Error('No autenticado');
        })
        .then(userData => {
            currentUser = userData;
            initApp();
        })
        .catch(() => {
            showLogin();
        });
    } else {
        showLogin();
    }
}

// Configurar event listeners
function setupEventListeners() {
    // Login
    loginForm.addEventListener('submit', handleLogin);
    
    // Logout
    logoutBtn.addEventListener('click', handleLogout);
    
    // Envío de mensajes
    messageForm.addEventListener('submit', handleSendMessage);
}

// Manejar inicio de sesión
async function handleLogin(e) {
    e.preventDefault();
    
    const username = usernameInput.value.trim();
    const password = passwordInput.value;
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ username, password })
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            console.error('Error del servidor:', errorData);
            throw new Error(errorData.message || 'Error en las credenciales');
        }
        
        const data = await response.json();
        console.log('Respuesta del servidor:', data);
        
        if (!data.token) {
            throw new Error('No se recibió el token de autenticación');
        }
        
        // Guardar token y datos del usuario
        localStorage.setItem('token', data.token);
        currentUser = data.user;
        
        console.log('Usuario autenticado:', currentUser);
        
        // Inicializar la aplicación
        initApp();
    } catch (error) {
        console.error('Error detallado al iniciar sesión:', error);
        loginError.textContent = error.message || 'Error al iniciar sesión';
        loginError.classList.remove('hidden');
    }
}

// Manejar cierre de sesión
function handleLogout() {
    localStorage.removeItem('token');
    currentUser = null;
    currentConversationId = null;
    
    if (pusher) {
        pusher.disconnect();
        pusher = null;
        channel = null;
    }
    
    showLogin();
}

// Inicializar la aplicación después del login
function initApp() {
    // Ocultar modal de login
    loginModal.classList.add('hidden');
    
    // Mostrar información del usuario
    userInfo.style.display = 'flex';
    usernameDisplay.textContent = currentUser.username;
    
    // Inicializar Pusher para mensajes en tiempo real
    initPusher();
    
    // Cargar conversaciones
    loadConversations();
    
    // Habilitar el formulario de mensajes
    messageInput.disabled = false;
    messageForm.querySelector('button[type="submit"]').disabled = false;
}

// Inicializar Pusher
function initPusher() {
    pusher = new Pusher('733f29d8795d4e0e4fd0', {
        cluster: 'us2',
        authEndpoint: `${API_BASE_URL}/pusher/auth`,
        auth: {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('token')}`
            }
        }
    });
}

// Cargar conversaciones
async function loadConversations() {
    try {
        console.log('Obteniendo token de localStorage:', localStorage.getItem('token'));
        
        const response = await fetch(`${API_BASE_URL}/api/conversations`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('token')}`,
                'Content-Type': 'application/json'
            },
            credentials: 'include'
        });
        
        console.log('Respuesta del servidor:', response);
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            console.error('Error en la respuesta:', errorData);
            throw new Error(errorData.message || 'Error al cargar conversaciones');
        }
        
        const data = await response.json();
        console.log('Datos recibidos:', data);
        
        // Manejar la nueva estructura de respuesta
        const conversations = data.conversations || data;
        const availableUsers = data.available_users || [];
        
        if (!Array.isArray(conversations)) {
            console.error('La respuesta no es un array:', conversations);
            throw new Error('Formato de respuesta inválido');
        }
        
        renderConversations(conversations);
        renderAvailableUsers(availableUsers);
        
        // Cargar la primera conversación por defecto si existe
        if (conversations.length > 0) {
            openConversation(conversations[0].id, conversations[0].name);
        } else {
            console.log('No hay conversaciones disponibles');
            messagesContainer.innerHTML = '<p class="text-center text-gray-500 py-8">No hay conversaciones disponibles.</p>';
        }
    } catch (error) {
        console.error('Error detallado al cargar conversaciones:', error);
        const errorDiv = document.createElement('div');
        errorDiv.className = 'p-4 bg-red-100 text-red-700 rounded';
        errorDiv.textContent = `Error al cargar conversaciones: ${error.message}`;
        conversationList.appendChild(errorDiv);
    }
}

// Renderizar lista de conversaciones
function renderConversations(conversations) {
    const conversationListElement = document.getElementById('conversationList');
    if (!conversationListElement) {
        console.error('No se encontró el elemento con ID conversationList');
        return;
    }
    
    conversationListElement.innerHTML = '';
    
    if (!conversations || conversations.length === 0) {
        const noConversations = document.createElement('div');
        noConversations.className = 'p-4 text-gray-500 text-center';
        noConversations.textContent = 'No hay conversaciones disponibles';
        conversationListElement.appendChild(noConversations);
        return;
    }
    
    conversations.forEach(conv => {
        const convElement = document.createElement('div');
        convElement.className = 'p-2 rounded hover:bg-gray-100 cursor-pointer';
        convElement.textContent = conv.name || 'Conversación sin nombre';
        convElement.addEventListener('click', () => openConversation(conv.id, conv.name || 'Conversación'));
        conversationListElement.appendChild(convElement);
    });
}

// Renderizar usuarios disponibles para chatear
function renderAvailableUsers(users) {
    const conversationListElement = document.getElementById('conversationList');
    if (!conversationListElement || !users || users.length === 0) {
        return;
    }
    
    // Crear sección de usuarios
    const usersSection = document.createElement('div');
    usersSection.className = 'mt-4 pt-4 border-t border-gray-200';
    
    const usersTitle = document.createElement('h3');
    usersTitle.className = 'text-sm font-semibold text-gray-500 uppercase px-2 mb-2';
    usersTitle.textContent = currentUser.role === 'admin' ? 'Usuarios' : 'Contactos';
    usersSection.appendChild(usersTitle);
    
    users.forEach(user => {
        const userElement = document.createElement('div');
        userElement.className = 'p-2 rounded hover:bg-gray-100 cursor-pointer flex items-center';
        
        const statusDot = document.createElement('span');
        statusDot.className = 'w-2 h-2 rounded-full bg-green-500 mr-2';
        
        const userName = document.createElement('span');
        userName.textContent = user.username;
        if (user.role === 'admin') {
            userName.textContent += ' (Admin)';
        }
        
        userElement.appendChild(statusDot);
        userElement.appendChild(userName);
        
        userElement.addEventListener('click', () => startPrivateChat(user.id, user.username));
        usersSection.appendChild(userElement);
    });
    
    conversationListElement.appendChild(usersSection);
}

// Iniciar un chat privado con un usuario
async function startPrivateChat(userId, username) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/conversations/private`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('token')}`
            },
            body: JSON.stringify({ user_id: userId })
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.message || 'Error al crear la conversación');
        }
        
        const data = await response.json();
        console.log('Conversación creada/obtenida:', data);
        
        // Abrir la conversación
        const conversation = data.conversation;
        openConversation(conversation.id, conversation.name || `Chat con ${username}`);
        
        // Si es nueva, recargar la lista de conversaciones
        if (data.is_new) {
            loadConversations();
        }
        
    } catch (error) {
        console.error('Error al iniciar chat privado:', error);
        alert('Error al iniciar el chat: ' + error.message);
    }
}

// Abrir una conversación
function openConversation(conversationId, conversationName) {
    currentConversationId = conversationId;
    currentChatName.textContent = conversationName;
    
    // Suscribirse al canal de la conversación
    if (channel) {
        pusher.unsubscribe(`private-conversation-${currentConversationId}`);
    }
    
    channel = pusher.subscribe(`private-conversation-${conversationId}`);
    
    // Escuchar nuevos mensajes
    channel.bind('new-message', (data) => {
        appendMessage(data);
    });
    
    // Cargar mensajes de la conversación
    loadMessages(conversationId);
}

// Cargar mensajes de una conversación
async function loadMessages(conversationId) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/messages/${conversationId}`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('token')}`
            }
        });
        
        if (!response.ok) {
            throw new Error('Error al cargar mensajes');
        }
        
        const messages = await response.json();
        renderMessages(messages);
    } catch (error) {
        console.error('Error al cargar mensajes:', error);
        messagesContainer.innerHTML = `
            <div class="text-center text-red-500 py-8">
                Error al cargar mensajes: ${error.message}
            </div>
        `;
    }
}

// Renderizar mensajes
function renderMessages(messages) {
    messagesContainer.innerHTML = '';
    
    if (messages.length === 0) {
        messagesContainer.innerHTML = `
            <div class="text-center text-gray-500 py-8">
                No hay mensajes en esta conversación
            </div>
        `;
        return;
    }
    
    messages.forEach(message => {
        appendMessage(message);
    });
    
    // Desplazarse al último mensaje
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Agregar un mensaje al chat
function appendMessage(message) {
    const isCurrentUser = message.sender_id === currentUser.id;
    const messageElement = document.createElement('div');
    
    messageElement.className = `flex ${isCurrentUser ? 'justify-end' : 'justify-start'}`;
    messageElement.innerHTML = `
        <div class="max-w-xs lg:max-w-md px-4 py-2 rounded-lg ${isCurrentUser ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-800'}">
            <div class="font-semibold">${message.sender_name}</div>
            <div>${message.content}</div>
            <div class="text-xs mt-1 opacity-75">${new Date(message.created_at).toLocaleTimeString()}</div>
        </div>
    `;
    
    messagesContainer.appendChild(messageElement);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Manejar envío de mensajes
async function handleSendMessage(e) {
    e.preventDefault();
    
    const content = messageInput.value.trim();
    if (!content || !currentConversationId) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/messages`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('token')}`
            },
            body: JSON.stringify({
                conversation_id: currentConversationId,
                content: content
            })
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            console.error('Error del servidor:', errorData);
            throw new Error(errorData.message || 'Error al enviar el mensaje');
        }
        
        const data = await response.json();
        console.log('Mensaje enviado exitosamente:', data);
        
        // Agregar el mensaje a la interfaz inmediatamente
        appendMessage(data);
        
        // Limpiar el campo de entrada
        messageInput.value = '';
        
    } catch (error) {
        console.error('Error al enviar mensaje:', error);
        alert('Error al enviar el mensaje: ' + error.message);
    }
}

// Mostrar el modal de login
function showLogin() {
    loginModal.classList.remove('hidden');
    document.body.style.overflow = 'hidden';
    
    // Limpiar el formulario
    loginForm.reset();
    loginError.classList.add('hidden');
    
    // Limpiar la interfaz
    userInfo.style.display = 'none';
    
    // Usar el ID correcto del HTML
    const convList = document.getElementById('conversationList');
    if (convList) {
        convList.innerHTML = '<div class="p-2 rounded hover:bg-gray-100 cursor-pointer">Cargando conversaciones...</div>';
    }
    
    messagesContainer.innerHTML = '<div class="text-center text-gray-500 py-8">Selecciona una conversación para comenzar a chatear</div>';
    currentChatName.textContent = 'Selecciona un chat';
    messageInput.disabled = true;
    messageForm.querySelector('button[type="submit"]').disabled = true;
}
