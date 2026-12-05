// Alice Vectorial Library - JavaScript principal
// Aplicación de chat con documentos vectoriales

class AliceVectorialApp {
    constructor() {
        this.initializeElements();
        this.initializeTheme();
        this.initializeAuth();
        this.setupEventListeners();
        this.checkBrowserCompatibility();
        this.checkAuthState();
    }

    initializeElements() {
        // Elementos principales
        this.uploadForm = document.getElementById('upload-form');
        this.uploadStatus = document.getElementById('upload-status');
        this.docList = document.getElementById('doc-list');
        this.chatForm = document.getElementById('chat-form');
        this.chatBox = document.getElementById('chat-box');
        this.queryInput = document.getElementById('query');
        this.debugRaw = document.getElementById('debug-raw');
        this.debugChunks = document.getElementById('debug-chunks');
        this.uploadBtn = document.getElementById('upload-submit');
        this.chatBtn = document.getElementById('chat-submit');
        this.toasts = document.getElementById('toasts');
        this.charCounter = document.getElementById('char-counter');

        // Toolbar de documentos
        this.docSearch = document.getElementById('doc-search');
        this.docFilter = document.getElementById('doc-filter');
        this.docSort = document.getElementById('doc-sort');
        this.docOrder = document.getElementById('doc-order');

        // Estado de docs
        this.allDocs = [];
        this.docSortKey = localStorage.getItem('docSortKey') || 'name';
        this.docSortDir = localStorage.getItem('docSortDir') || 'asc';
        this.docFilterType = localStorage.getItem('docFilterType') || 'all';
        this.docSearchQuery = '';

        // Dashboard elements
        this.userDashboard = document.getElementById('user-dashboard');
        this.userInitial = document.getElementById('user-initial');
        this.userName = document.getElementById('user-name');
        this.userEmail = document.getElementById('user-email');
        this.logoutBtn = document.getElementById('logout-btn');
        this.settingsBtn = document.getElementById('settings-btn');

        // Botón de tema
        this.themeToggle = document.getElementById('theme-toggle');

        // Conversaciones
        this.convList = document.getElementById('conv-list');
        this.newConvBtn = document.getElementById('new-conv-btn');
    }

    initializeTheme() {
        // Inicializar tema desde preferencia del usuario o sistema
        const saved = localStorage.getItem('theme');
        const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
        const theme = saved || (prefersDark ? 'dark' : 'light');
        document.documentElement.setAttribute('data-theme', theme);
        this.updateThemeIcon(); // Set initial icon
        this.applyHighlightTheme(theme);
    }

    initializeAuth() {
        this.updateDashboardUI();
        // Estado de conversación actual
        this.currentConversationId = this.getSavedConversationId();
    }

    checkBrowserCompatibility() {
        // Verificar si es Firefox y si hay problemas conocidos
        const isFirefox = navigator.userAgent.toLowerCase().includes('firefox');
        const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
        const hasLocalStorage = typeof(Storage) !== "undefined";
        const hasFetch = typeof(fetch) !== "undefined";
        const hasPromise = typeof(Promise) !== "undefined";
        const hasTouchScreen = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
        
        console.log('🔍 Browser compatibility check:', {
            userAgent: navigator.userAgent,
            isFirefox,
            isMobile,
            hasTouchScreen,
            hasLocalStorage,
            hasFetch,
            hasPromise,
            cookiesEnabled: navigator.cookieEnabled,
            screenSize: `${window.screen.width}x${window.screen.height}`,
            viewport: `${window.innerWidth}x${window.innerHeight}`
        });

        // Si es Firefox y faltan funciones críticas, mostrar advertencia
        if (isFirefox && (!hasLocalStorage || !hasFetch || !hasPromise)) {
            const warning = document.getElementById('js-warning');
            if (warning) {
                warning.style.display = 'block';
                document.body.style.marginTop = '48px';
            }
        }

        // Optimizaciones para móvil
        if (isMobile || hasTouchScreen) {
            this.setupMobileOptimizations();
        }

        // Test básico de funcionalidad
        try {
            const testToken = localStorage.getItem('test');
            localStorage.setItem('test', 'working');
            localStorage.removeItem('test');
        } catch (e) {
            console.error('🔍 LocalStorage test failed:', e);
            this.showToast('Problema detectado: LocalStorage no funciona correctamente', 'error', 10000);
        }
    }

    setupMobileOptimizations() {
        console.log('📱 Setting up mobile optimizations...');
        
        // Prevenir zoom en inputs en iOS
        if (/iPhone|iPad|iPod/i.test(navigator.userAgent)) {
            const inputs = document.querySelectorAll('input, textarea, select');
            inputs.forEach(input => {
                if (input.style.fontSize < '16px') {
                    input.style.fontSize = '16px';
                }
            });
        }

        // Mejorar scroll en chat para móvil
        if (this.chatBox) {
            let isScrolling = false;
            this.chatBox.addEventListener('touchstart', () => {
                isScrolling = true;
            });
            this.chatBox.addEventListener('touchend', () => {
                setTimeout(() => { isScrolling = false; }, 100);
            });
            
            // Auto-scroll solo si no está haciendo scroll manual
            const originalAppendMessage = this.appendMessage.bind(this);
            this.appendMessage = (role, content) => {
                originalAppendMessage(role, content);
                if (!isScrolling) {
                    setTimeout(() => {
                        this.chatBox.scrollTop = this.chatBox.scrollHeight;
                    }, 50);
                }
            };
        }

        // Mejorar experiencia táctil en botones
        document.addEventListener('touchstart', (e) => {
            if (e.target.matches('button, .download-btn, .dashboard-btn')) {
                e.target.style.transform = 'scale(0.98)';
            }
        });

        document.addEventListener('touchend', (e) => {
            if (e.target.matches('button, .download-btn, .dashboard-btn')) {
                setTimeout(() => {
                    e.target.style.transform = '';
                }, 100);
            }
        });
    }





    setupEventListeners() {
        // Tema
        if (this.themeToggle) {
            this.themeToggle.addEventListener('click', () => this.toggleTheme());
        }

        // Dashboard botones
        if (this.logoutBtn) {
            this.logoutBtn.addEventListener('click', () => this.handleLogout());
        }
        if (this.settingsBtn) {
            this.settingsBtn.addEventListener('click', () => this.showSettings());
        }

        // Upload
        if (this.uploadForm) {
            this.uploadForm.addEventListener('submit', (e) => this.handleUpload(e));
        }

        // Toolbar de documentos
        if (this.docSearch) {
            this.docSearch.addEventListener('input', (e) => {
                this.docSearchQuery = e.target.value.toLowerCase();
                this.renderDocuments();
            });
        }
        if (this.docFilter) {
            this.docFilter.value = this.docFilterType;
            this.docFilter.addEventListener('change', (e) => {
                this.docFilterType = e.target.value;
                localStorage.setItem('docFilterType', this.docFilterType);
                this.renderDocuments();
            });
        }
        if (this.docSort) {
            this.docSort.value = this.docSortKey;
            this.docSort.addEventListener('change', (e) => {
                this.docSortKey = e.target.value;
                localStorage.setItem('docSortKey', this.docSortKey);
                this.renderDocuments();
            });
        }
        if (this.docOrder) {
            const setOrderBtn = () => { this.docOrder.textContent = this.docSortDir === 'asc' ? '⬆️' : '⬇️'; };
            setOrderBtn();
            this.docOrder.addEventListener('click', () => {
                this.docSortDir = this.docSortDir === 'asc' ? 'desc' : 'asc';
                localStorage.setItem('docSortDir', this.docSortDir);
                setOrderBtn();
                this.renderDocuments();
            });
        }

        // Chat
        if (this.chatForm) {
            this.chatForm.addEventListener('submit', (e) => this.handleChatSubmit(e));
        }

        // Conversaciones: nueva
        if (this.newConvBtn) {
            this.newConvBtn.addEventListener('click', () => this.createNewConversation());
        }

        // Conversaciones: delegación clicks en lista
        if (this.convList) {
            this.convList.addEventListener('click', (e) => this.handleConversationListClick(e));
        }

        // Acciones de mensaje (copiar/descargar) mediante delegación
        if (this.chatBox) {
            this.chatBox.addEventListener('click', async (e) => {
                const btn = e.target.closest('.chat-action');
                if (!btn) return;
                const msg = btn.closest('.msg.ai');
                if (!msg) return;
                const raw = msg.dataset.raw || '';

                if (btn.classList.contains('copy')) {
                    try {
                        await navigator.clipboard.writeText(raw);
                        this.showToast('Respuesta copiada al portapapeles', 'success');
                    } catch (err) {
                        this.showToast('No se pudo copiar. Permisos del portapapeles?', 'warning');
                    }
                } else if (btn.classList.contains('download')) {
                    const normalized = this.normalizeMarkdownText(raw);
                    const blob = new Blob([normalized], { type: 'text/markdown;charset=utf-8' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    const ts = new Date();
                    const pad = (n) => String(n).padStart(2, '0');
                    const base = `respuesta-${ts.getFullYear()}${pad(ts.getMonth()+1)}${pad(ts.getDate())}-${pad(ts.getHours())}${pad(ts.getMinutes())}`;
                    const fname = `${base}.md`;
                    a.href = url;
                    a.download = fname;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    setTimeout(() => URL.revokeObjectURL(url), 1000);
                    this.showToast('Descarga iniciada (.md)', 'success');
                } else if (btn.classList.contains('html')) {
                    const normalized = this.normalizeMarkdownText(raw);
                    const rendered = this.renderMarkdown(normalized);
                    const htmlDoc = this.buildStandaloneHTML('Respuesta de IA', rendered, { printable: false });
                    const blob = new Blob([htmlDoc], { type: 'text/html;charset=utf-8' });
                    const url = URL.createObjectURL(blob);
                    // Abrir renderizado en nueva ventana
                    window.open(url, '_blank', 'noopener');
                    // También ofrecer descarga del .html automáticamente
                    const ts = new Date();
                    const pad = (n) => String(n).padStart(2, '0');
                    const fname = `respuesta-${ts.getFullYear()}${pad(ts.getMonth()+1)}${pad(ts.getDate())}-${pad(ts.getHours())}${pad(ts.getMinutes())}.html`;
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = fname;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    setTimeout(() => URL.revokeObjectURL(url), 2000);
                    this.showToast('Respuesta abierta en nueva pestaña y descarga (.html) iniciada', 'success');
                } else if (btn.classList.contains('pdf')) {
                    const normalized = this.normalizeMarkdownText(raw);
                    const rendered = this.renderMarkdown(normalized);
                    const htmlDoc = this.buildStandaloneHTML('Respuesta de IA (PDF)', rendered, { printable: true, autoPrint: true });
                    const blob = new Blob([htmlDoc], { type: 'text/html;charset=utf-8' });
                    const url = URL.createObjectURL(blob);
                    // Abrir ventana imprimible; el contenido auto-invocará window.print()
                    window.open(url, '_blank', 'noopener');
                    this.showToast('Abriendo diálogo de impresión… Elige "Guardar como PDF"', 'success');
                }
            });
        }

        // Contador de caracteres y shortcuts
        if (this.queryInput) {
            this.queryInput.addEventListener('input', () => this.updateCharCounter());
            this.queryInput.addEventListener('keydown', (e) => this.handleChatKeydown(e));
        }


    }

    toggleTheme() {
        const html = document.documentElement;
        const current = html.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';
        html.setAttribute('data-theme', next);
        localStorage.setItem('theme', next);
        this.updateThemeIcon(); // Update icon
        this.applyHighlightTheme(next);
        // Re-aplicar resaltado por si el tema cambia con contenido ya renderizado
        this.initSyntaxHighlight(this.chatBox);
    }

    updateThemeIcon() {
        if (!this.themeToggle) return;
        const currentTheme = document.documentElement.getAttribute('data-theme');
        this.themeToggle.textContent = currentTheme === 'dark' ? '🌙' : '🌞';
    }

    // === Funciones de autenticación ===
    getToken() { 
        return localStorage.getItem('token'); 
    }

    setToken(token) { 
        localStorage.setItem('token', token); 
    }

    clearToken() { 
        localStorage.removeItem('token'); 
    }

    updateDashboardUI() {
        const userEmail = localStorage.getItem('userEmail') || 'usuario@example.com';
        const userName = this.extractUserName(userEmail);
        const initial = userName.charAt(0).toUpperCase();
        
        if (this.userEmail) this.userEmail.textContent = userEmail;
        if (this.userName) this.userName.textContent = userName;
        if (this.userInitial) this.userInitial.textContent = initial;
    }

    extractUserName(email) {
        // Extraer nombre del email (parte antes del @)
        const name = email.split('@')[0];
        // Capitalizar primera letra
        return name.charAt(0).toUpperCase() + name.slice(1);
    }

    async authFetch(url, options = {}) {
        const token = this.getToken();
        console.log('authFetch - URL:', url);
        console.log('authFetch - Token exists:', !!token);
        console.log('authFetch - Token preview:', token ? token.substring(0, 20) + '...' : 'none');
        
        const headers = Object.assign({}, options.headers || {});
        if (token) headers['Authorization'] = `Bearer ${token}`;
        
        console.log('authFetch - Headers:', headers);
        
        // Configurar timeout largo para operaciones de upload (10 minutos)
        // Para otras operaciones usa 5 minutos (300000 ms) para dar tiempo al LLM local
        const isUpload = url.includes('/upload');
        const timeoutMs = isUpload ? 600000 : 300000; // 10 min para upload, 5 min para otras
        
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
        
        const finalOptions = Object.assign({}, options, { 
            headers,
            signal: controller.signal 
        });
        
        try {
            const res = await fetch(url, finalOptions);
            clearTimeout(timeoutId);
            
            if (res.status === 401) {
                this.clearToken();
                this.updateAuthUI();
                this.showToast('Sesión expirada o no iniciada. Por favor, inicia sesión.', 'error');
                throw new Error('unauthorized');
            }
            
            return res;
        } catch (err) {
            clearTimeout(timeoutId);
            if (err.name === 'AbortError') {
                const minutes = Math.floor(timeoutMs / 60000);
                throw new Error(`La operación excedió el tiempo límite de ${minutes} minuto(s). El documento puede ser demasiado grande.`);
            }
            throw err;
        }
    }

    checkAuthState() {
        const token = this.getToken();
        if (!token) {
            // No hay token, redirigir a la página de auth
            // Pero solo si no estamos ya en auth.html (aunque app.js se usa en index.html)
            // Si app.js se carga en auth.html, esto causaría un bucle si auth.html no tiene token.
            // Sin embargo, auth.html usa auth.js, no app.js.
            // app.js es para index.html (dashboard).
            
            // Si estamos en index.html (dashboard) y no hay token, redirigir a /
            // Pero / sirve auth.html si no hay token? No, / sirve auth.html siempre según main.py
            // Espera, main.py dice:
            // @app.get("/") -> auth.html
            // @app.get("/dashboard") -> index.html
            
            // Si el usuario va a /dashboard directamente sin token, app.js corre.
            // Si no hay token, debe ir a /.
            window.location.href = '/';
            return;
        }
        
        // Verificar token y cargar datos
        this.verifyTokenAndLoadData();
    }

    async verifyTokenAndLoadData() {
        try {
            const response = await this.authFetch('/api/documents');
            // Token válido, actualizar UI y cargar documentos
            this.updateDashboardUI();
            this.fetchDocuments();
            
            // Cargar conversaciones
            await this.fetchConversations();
            if (this.currentConversationId) {
                await this.loadConversation(this.currentConversationId);
            }
            
            // Test rápido de compatibilidad de headers
            this.testAuthHeaders();
        } catch (error) {
            if (error.message === 'unauthorized') {
                // Token inválido, redirigir a auth
                window.location.href = '/';
            }
        }
    }

    async testAuthHeaders() {
        // Test silencioso para verificar que los headers de autenticación funcionan
        try {
            const token = this.getToken();
            if (!token) return;

            // Hacer una request HEAD simple para verificar headers
            const testHeaders = new Headers();
            testHeaders.append('Authorization', `Bearer ${token}`);
            
            console.log('🧪 Testing auth headers compatibility...');
            
            // Test básico de Headers API
            const headersWork = testHeaders.has('Authorization');
            console.log('🧪 Headers API works:', headersWork);
            
            if (!headersWork) {
                console.warn('🧪 Headers API not working properly');
                this.showToast('Advertencia: Tu navegador puede tener problemas con las descargas autenticadas', 'warning', 5000);
            }
        } catch (e) {
            console.error('🧪 Auth headers test failed:', e);
        }
    }



    handleLogout() {
        this.clearToken();
        localStorage.removeItem('userEmail');
        this.showToast('Sesión cerrada', 'success');
        
        // Redirigir a la página de auth después de un breve delay
        setTimeout(() => {
            window.location.href = '/';
        }, 1000);
    }

    showSettings() {
        // Placeholder para futuras funcionalidades
        this.showToast('Configuración próximamente', 'info');
    }

    setButtonLoading(button, loading) {
        if (loading) {
            button.classList.add('loading');
            button.disabled = true;
        } else {
            button.classList.remove('loading');
            button.disabled = false;
        }
    }

    // === Estado de conversación ===
    getSavedConversationId() {
        const val = localStorage.getItem('currentConversationId');
        return val ? parseInt(val, 10) : null;
    }

    setCurrentConversationId(id) {
        this.currentConversationId = id;
        if (id) {
            localStorage.setItem('currentConversationId', String(id));
        } else {
            localStorage.removeItem('currentConversationId');
        }
        // resaltar selección en la lista
        this.highlightCurrentConversation();
    }

    clearCurrentConversationId() {
        this.setCurrentConversationId(null);
    }

    createDocButton(title, innerHTML, onClick, classes = []) {
        const button = document.createElement('button');
        button.className = 'download-btn ' + classes.join(' ');
        button.title = title;
        button.innerHTML = innerHTML;
        button.addEventListener('click', onClick);
        return button;
    }

    // === Funciones de documentos ===
    async fetchDocuments() {
        if (!this.docList) return;
        console.log('📋 fetchDocuments - Iniciando carga de documentos');
        try {
            const response = await this.authFetch('/api/documents');
            const docs = await response.json();
            console.log('📋 fetchDocuments - Documentos recibidos:', docs.length);
            this.allDocs = Array.isArray(docs) ? docs : [];
            this.renderDocuments();
        } catch (e) {
            if (e.message !== 'unauthorized') {
                this.docList.innerHTML = '<li class="doc-desc">Error al cargar documentos.</li>';
            } else {
                this.docList.innerHTML = '<li class="doc-desc">Inicia sesión para ver tus documentos.</li>';
            }
        }
    }

    renderDocuments() {
        if (!this.docList) return;
        const q = (this.docSearchQuery || '').trim().toLowerCase();
        const type = this.docFilterType || 'all';
        const key = this.docSortKey || 'name';
        const dir = this.docSortDir === 'desc' ? -1 : 1;

        let items = [...this.allDocs];
        // Filtro por búsqueda
        if (q) {
            items = items.filter(d =>
                (d.original_filename || '').toLowerCase().includes(q) ||
                (d.description || '').toLowerCase().includes(q)
            );
        }
        // Filtro por tipo (extensión)
        if (type !== 'all') {
            items = items.filter(d => (d.ext || '').toLowerCase() === type);
        }
        // Ordenamiento
        items.sort((a, b) => {
            let va, vb;
            if (key === 'date') {
                const ta = a.uploaded_at ? new Date(a.uploaded_at).getTime() : 0;
                const tb = b.uploaded_at ? new Date(b.uploaded_at).getTime() : 0;
                va = ta; vb = tb;
            } else if (key === 'size') {
                va = typeof a.size_bytes === 'number' ? a.size_bytes : -1;
                vb = typeof b.size_bytes === 'number' ? b.size_bytes : -1;
            } else { // name
                va = (a.original_filename || '').toLowerCase();
                vb = (b.original_filename || '').toLowerCase();
            }
            if (va < vb) return -1 * dir;
            if (va > vb) return 1 * dir;
            return 0;
        });

        // Render
        this.docList.innerHTML = '';
        if (items.length === 0) {
            this.docList.innerHTML = '<li class="doc-desc">No hay documentos que coincidan.</li>';
            return;
        }
        items.forEach(doc => {
            const li = document.createElement('li');
            li.className = 'doc-item';

            const checkboxContainer = document.createElement('div');
            checkboxContainer.className = 'doc-checkbox-container';

            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.className = 'document-checkbox';
            checkbox.dataset.docId = doc.id;
            checkbox.title = `Seleccionar "${doc.original_filename}" para la búsqueda`;
            checkboxContainer.appendChild(checkbox);

            const info = document.createElement('div');
            info.className = 'doc-info';
            const metaBits = [];
            if (doc.size_bytes != null) metaBits.push(`${(doc.size_bytes/1024/1024).toFixed(2)} MB`);
            if (doc.uploaded_at) {
                const d = new Date(doc.uploaded_at);
                metaBits.push(d.toLocaleDateString());
            }
            info.innerHTML = `
                <div class="doc-title">${this.escapeHtml(doc.original_filename)}</div>
                <div class="doc-desc">${this.escapeHtml(doc.description || '')}${metaBits.length?` — <span class="doc-meta">${metaBits.join(' • ')}</span>`:''}</div>
            `;

            const actions = document.createElement('div');
            actions.className = 'doc-actions';

            const downloadBtn = this.createDocButton(
                'Descargar original',
                `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="vertical-align:middle; margin-right:6px;"><path d="M7 10l5 5 5-5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M12 15V3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg> Descargar`,
                (e) => { e.preventDefault(); this.downloadFile(`/api/download/${doc.id}`, doc.original_filename); },
                ['primary']
            );

            const downloadMdBtn = this.createDocButton(
                'Descargar como Markdown',
                `<svg width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\" style=\"vertical-align:middle; margin-right:6px;\"><path d=\"M4 4h16v16H4z\" stroke=\"currentColor\" stroke-width=\"2\"/><path d=\"M7 15V9h2l2 3 2-3h2v6\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg> Descargar MD`,
                (e) => { e.preventDefault(); this.downloadFile(`/api/download_markdown/${doc.id}`, `${doc.original_filename}.md`); },
                ['accent']
            );

            const deleteBtn = this.createDocButton(
                'Eliminar documento permanentemente',
                `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="vertical-align:middle; margin-right:6px;"><path d="M3 6h18M8 6V4a2 2 0 012-2h4a2 2 0 012 2v2m3 0v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6h14z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg> Borrar`,
                (e) => { e.preventDefault(); this.handleDelete(doc.id, li); },
                ['danger']
            );

            actions.appendChild(downloadBtn);
            actions.appendChild(downloadMdBtn);
            actions.appendChild(deleteBtn);

            li.prepend(checkboxContainer);
            li.appendChild(info);
            li.appendChild(actions);
            this.docList.appendChild(li);
        });
    }

    async handleDelete(docId, element) {
        if (confirm(`¿Estás seguro de que quieres eliminar este documento de forma permanente?\nEsta acción no se puede deshacer.`)) {
            try {
                const response = await this.authFetch(`/api/document/${docId}`, { method: 'DELETE' });
                if (!response.ok) {
                    let errorData = null;
                    try { errorData = await response.json(); } catch (_) {}
                    throw new Error((errorData && errorData.detail) || 'Error del servidor');
                }
                const data = await response.json();
                this.showToast(data.message || 'Documento eliminado', 'success');
                // actualizar estado y re-renderizar
                this.allDocs = this.allDocs.filter(d => d.id !== docId);
                this.renderDocuments();
            } catch (err) {
                if (err.message !== 'unauthorized') {
                    this.showToast(`Error al eliminar: ${err.message}`, 'error');
                }
            }
        }
    }

    // === Funciones de upload ===
    async handleUpload(e) {
        e.preventDefault();
        
        if (!this.uploadBtn) return;

        const formData = new FormData();
        formData.append('description', document.getElementById('description').value);
        const file = document.getElementById('file').files[0];
        formData.append('file', file);

        const sizeMB = (file.size / (1024 * 1024)).toFixed(2);
        console.log(`📤 Subiendo archivo: ${file.name} (${sizeMB} MB)`);

        this.setButtonLoading(this.uploadBtn, true);
        this.uploadStatus.textContent = '';

        // Mostrar y resetear la barra de progreso
        const progressContainer = document.getElementById('progress-container');
        const progressBar = document.getElementById('progress-bar');
        const progressText = document.getElementById('progress-text');
        
        progressContainer.style.display = 'block';
        progressBar.style.width = '0%';
        progressText.textContent = 'Iniciando subida...';

        try {
            const response = await this.authFetch('/api/upload', { 
                method: 'POST', 
                body: formData 
            });
            
            if (!response.ok) {
                const errText = await response.text();
                throw new Error(errText || `Error del servidor: ${response.status}`);
            }

            const data = await response.json();
            const { task_id } = data;

            if (task_id) {
                this.pollTaskStatus(task_id);
            } else {
                throw new Error("No se recibió un ID de tarea del servidor.");
            }

        } catch (err) {
            console.error('❌ Error en handleUpload:', err);
            this.setButtonLoading(this.uploadBtn, false);
            progressText.textContent = `Error: ${err.message}`;
            progressBar.style.backgroundColor = 'var(--danger)';
            if (err.message !== 'unauthorized') {
                this.showToast(err.message, 'error', 10000);
            }
        }
    }

    pollTaskStatus(taskId) {
        const intervalId = setInterval(async () => {
            try {
                const response = await this.authFetch(`/api/task-status/${taskId}`);
                if (!response.ok) {
                    throw new Error(`Error del servidor: ${response.status}`);
                }
                const data = await response.json();

                const progressBar = document.getElementById('progress-bar');
                const progressText = document.getElementById('progress-text');

                progressBar.style.width = `${data.progress}%`;
                progressText.textContent = data.message;

                if (data.status === 'completed' || data.status === 'failed') {
                    clearInterval(intervalId);
                    this.setButtonLoading(this.uploadBtn, false);
                    this.uploadForm.reset();

                    if (data.status === 'completed') {
                        progressBar.style.backgroundColor = 'var(--accent)';
                        this.showToast('Documento procesado con éxito', 'success');
                        this.fetchDocuments();
                    } else {
                        progressBar.style.backgroundColor = 'var(--danger)';
                        this.showToast(`Error: ${data.message}`, 'error', 10000);
                    }
                }
            } catch (err) {
                clearInterval(intervalId);
                this.setButtonLoading(this.uploadBtn, false);
                const progressText = document.getElementById('progress-text');
                progressText.textContent = 'Error al consultar estado de la tarea.';
                if (err.message !== 'unauthorized') {
                    this.showToast('Error al consultar estado de la tarea', 'error');
                }
            }
        }, 2000); // Consultar cada 2 segundos
    }

    // === Funciones de chat ===
    async handleChatSubmit(e) {
        e.preventDefault();
        
        if (!this.queryInput || !this.chatBox || !this.chatBtn) return;
        
        const query = this.queryInput.value.trim();
        if (!query) return;

        this.appendMessage('user', query);
        this.queryInput.value = '';
        this.updateCharCounter();

        const typing = document.createElement('div');
        typing.className = 'msg ai typing';
        typing.textContent = 'IA está escribiendo…';
        this.chatBox.appendChild(typing);
        this.chatBox.scrollTop = this.chatBox.scrollHeight;

        this.chatBtn.disabled = true;
        const originalText = this.chatBtn.textContent;
        this.chatBtn.textContent = 'Enviando…';

        try {
            const selectedCheckboxes = document.querySelectorAll('.document-checkbox:checked');
            const selectedDocIds = Array.from(selectedCheckboxes).map(cb => parseInt(cb.dataset.docId, 10));

            const payload = { 
                query, 
                selected_doc_ids: selectedDocIds 
            };
            if (this.currentConversationId) {
                payload.conversation_id = this.currentConversationId;
            }

            const response = await this.authFetch('/api/search', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            
            const data = await response.json();
            typing.remove();
            this.appendMessage('ai', data.answer || 'Sin respuesta', data.answer_html);
            
            // Debug: mostrar respuesta cruda del modelo o, si no, el JSON completo de la respuesta
            if (this.debugRaw) {
                try {
                    if (data.debug_raw !== undefined) {
                        this.debugRaw.value = typeof data.debug_raw === 'string' ? data.debug_raw : JSON.stringify(data.debug_raw, null, 2);
                    } else {
                        this.debugRaw.value = JSON.stringify(data, null, 2);
                    }
                } catch (_) {
                    this.debugRaw.value = String(data.debug_raw ?? '');
                }
            }
            
            // Guardar/actualizar conversación actual
            if (data.conversation_id) {
                this.setCurrentConversationId(data.conversation_id);
                // refrescar lista de conversaciones por si es nueva o cambió updated_at
                this.fetchConversations();
            }
            
            // Actualizar debug raw
            if (this.debugRaw) {
                this.debugRaw.value = data.debug_raw ? 
                    (typeof data.debug_raw === 'string' ? data.debug_raw : JSON.stringify(data.debug_raw, null, 2)) : '';
            }
            
            // Actualizar chunks recuperados
            if (this.debugChunks) {
                this.displayRetrievedChunks(data.context || []);
            }
        } catch (err) {
            typing.remove();
            if (err.message !== 'unauthorized') {
                this.appendMessage('ai', 'Error al contactar el backend.');
                this.showToast('Error al contactar el backend', 'error');
            }
        } finally {
            this.chatBtn.disabled = false;
            this.chatBtn.textContent = originalText;
        }
    }

    appendMessage(role, content, htmlContent = null) {
        if (!this.chatBox) return;
        
        const wrap = document.createElement('div');
        wrap.className = `msg ${role}`;
        
        const meta = document.createElement('div');
        meta.className = 'meta';
        
        const label = document.createElement('span');
        label.className = 'role';
        label.textContent = role === 'user' ? 'Tú' : 'IA';
        
        const ts = document.createElement('span');
        ts.className = 'timestamp';
        ts.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        
        meta.appendChild(label);
        meta.appendChild(ts);
        
        const body = document.createElement('div');
        if (role === 'ai') {
            body.className = 'markdown';
            if (htmlContent) {
                // Usar HTML renderizado por el servidor (con Pygments)
                // Permitimos 'div' y 'span' con clases para el resaltado
                body.innerHTML = DOMPurify.sanitize(htmlContent, {
                    ALLOWED_TAGS: [
                        'a','b','strong','i','em','u','s','p','br','ul','ol','li','blockquote','code','pre',
                        'h1','h2','h3','h4','h5','h6','hr','span','div',
                        'table','thead','tbody','tr','th','td'
                    ],
                    ALLOWED_ATTR: ['href','title','target','rel','class','style']
                });
            } else {
                const normalized = this.normalizeMarkdownText(String(content));
                body.innerHTML = this.renderMarkdown(normalized);
            }
            // Guardar contenido crudo en el contenedor para copiar/descargar
            wrap.dataset.raw = String(content);
        } else {
            body.textContent = content;
        }
        
        wrap.appendChild(meta);
        wrap.appendChild(body);

        // Barra de acciones solo para respuestas de IA
        if (role === 'ai') {
            const actions = document.createElement('div');
            actions.className = 'msg-actions';
            actions.innerHTML = `
                <button type="button" class="chat-action copy" title="Copiar respuesta">📋 Copiar</button>
                <button type="button" class="chat-action download" title="Descargar como Markdown">⬇️ .md</button>
                <button type="button" class="chat-action html" title="Abrir renderizado HTML en nueva ventana">🌐 HTML</button>
                <button type="button" class="chat-action pdf" title="Guardar/Imprimir como PDF">🖨️ PDF</button>
            `;
            wrap.appendChild(actions);
        }

        this.chatBox.appendChild(wrap);
        // Aplicar resaltado de sintaxis a cualquier bloque de código recién insertado
        this.initSyntaxHighlight(wrap);
        this.chatBox.scrollTop = this.chatBox.scrollHeight;
    }

    // === Conversaciones: API y UI ===
    async fetchConversations() {
        if (!this.convList) return;
        try {
            const res = await this.authFetch('/api/conversations');
            if (!res.ok) throw new Error('No se pudieron cargar conversaciones');
            const conversations = await res.json();
            this.renderConversations(conversations);
            this.highlightCurrentConversation();
        } catch (e) {
            console.error('Error cargando conversaciones', e);
        }
    }

    renderConversations(conversations) {
        if (!this.convList) return;
        this.convList.innerHTML = '';
        if (!conversations || conversations.length === 0) {
            const li = document.createElement('li');
            li.textContent = 'No hay conversaciones aún';
            li.className = 'doc-desc';
            this.convList.appendChild(li);
            return;
        }
        for (const c of conversations) {
            const li = document.createElement('li');
            li.className = 'doc-item';
            li.dataset.convId = c.id;
            const title = document.createElement('span');
            title.textContent = c.title || `Conversación ${c.id}`;
            title.className = 'conv-title';
            title.style.cursor = 'pointer';
            const actions = document.createElement('div');
            actions.style.display = 'flex';
            actions.style.gap = '6px';
            actions.style.marginLeft = 'auto';
            const edit = document.createElement('button');
            edit.className = 'download-btn conv-edit';
            edit.title = 'Renombrar conversación';
            edit.textContent = '✏️';
            const del = document.createElement('button');
            del.className = 'download-btn danger conv-delete';
            del.title = 'Eliminar conversación';
            del.textContent = '🗑';
            li.appendChild(title);
            actions.appendChild(edit);
            actions.appendChild(del);
            li.appendChild(actions);
            this.convList.appendChild(li);
        }
    }

    highlightCurrentConversation() {
        if (!this.convList) return;
        const items = this.convList.querySelectorAll('li');
        items.forEach(li => {
            if (parseInt(li.dataset.convId || '0', 10) === this.currentConversationId) {
                li.classList.add('active');
            } else {
                li.classList.remove('active');
            }
        });
    }

    async loadConversation(id) {
        if (!id) return;
        try {
            const res = await this.authFetch(`/api/conversations/${id}/messages`);
            if (!res.ok) throw new Error('No se pudieron cargar mensajes');
            const messages = await res.json();
            this.clearChat();
            for (const m of messages) {
                this.appendMessage(m.role, m.content);
            }
            this.setCurrentConversationId(id);
        } catch (e) {
            this.showToast('Error al cargar la conversación', 'error');
        }
    }

    clearChat() {
        if (this.chatBox) this.chatBox.innerHTML = '';
    }

    async createNewConversation() {
        try {
            const res = await this.authFetch('/api/conversations', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: 'Nueva conversación' })
            });
            if (!res.ok) throw new Error('No se pudo crear la conversación');
            const conv = await res.json();
            this.setCurrentConversationId(conv.id);
            this.clearChat();
            await this.fetchConversations();
            this.showToast('Conversación creada', 'success');
        } catch (e) {
            this.showToast('Error al crear conversación', 'error');
        }
    }

    async deleteConversation(id) {
        try {
            const res = await this.authFetch(`/api/conversations/${id}`, { method: 'DELETE' });
            if (!res.ok) throw new Error('No se pudo eliminar la conversación');
            if (this.currentConversationId === id) {
                this.clearCurrentConversationId();
                this.clearChat();
            }
            await this.fetchConversations();
            this.showToast('Conversación eliminada', 'success');
        } catch (e) {
            this.showToast('Error al eliminar conversación', 'error');
        }
    }

    handleConversationListClick(e) {
        const delBtn = e.target.closest('.conv-delete');
        const editBtn = e.target.closest('.conv-edit');
        const item = e.target.closest('li');
        if (!item) return;
        const id = parseInt(item.dataset.convId || '0', 10);
        if (delBtn) {
            this.deleteConversation(id);
            e.stopPropagation();
            return;
        }
        if (editBtn) {
            const currentTitle = item.querySelector('.conv-title')?.textContent || '';
            const newTitle = prompt('Nuevo título para la conversación:', currentTitle);
            if (newTitle !== null) {
                this.renameConversation(id, newTitle.trim());
            }
            e.stopPropagation();
            return;
        }
        this.loadConversation(id);
    }

    async renameConversation(id, title) {
        try {
            const res = await this.authFetch(`/api/conversations/${id}`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title })
            });
            if (!res.ok) throw new Error('No se pudo renombrar la conversación');
            await this.fetchConversations();
            this.highlightCurrentConversation();
            this.showToast('Título actualizado', 'success');
        } catch (e) {
            this.showToast('Error al renombrar conversación', 'error');
        }
    }

    displayRetrievedChunks(chunks) {
        if (!this.debugChunks) return;
        
        if (!chunks || chunks.length === 0) {
            this.debugChunks.innerHTML = `
                <p style="color: var(--text-muted); font-style: italic;">
                    No se recuperaron chunks para esta consulta.
                </p>
            `;
            return;
        }

        let html = `
            <div style="margin-bottom: 12px; padding-bottom: 8px; border-bottom: 2px solid var(--border);">
                <strong style="color: var(--accent);">
                    📦 ${chunks.length} chunk${chunks.length > 1 ? 's' : ''} recuperado${chunks.length > 1 ? 's' : ''}
                </strong>
            </div>
        `;

        chunks.forEach((chunk, index) => {
            const chunkText = chunk || '';
            const preview = chunkText.length > 300 ? chunkText.substring(0, 300) + '...' : chunkText;
            const chunkId = `chunk-${Date.now()}-${index}`;
            
            html += `
                <div style="margin-bottom: 16px; padding: 12px; background: var(--surface); border-left: 3px solid var(--accent); border-radius: 4px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <strong style="color: var(--text); font-size: 0.9em;">
                            🔍 Chunk ${index + 1}
                        </strong>
                        <button 
                            onclick="window.aliceApp.toggleChunkExpansion('${chunkId}')"
                            style="background: var(--accent); color: white; border: none; padding: 4px 12px; border-radius: 4px; cursor: pointer; font-size: 0.85em;"
                        >
                            Ver completo
                        </button>
                    </div>
                    <div id="${chunkId}" style="color: var(--text-muted); font-size: 0.9em; line-height: 1.5; white-space: pre-wrap; max-height: 100px; overflow: hidden;">
                        ${this.escapeHtml(preview)}
                    </div>
                    <div id="${chunkId}-full" style="display: none; color: var(--text-muted); font-size: 0.9em; line-height: 1.5; white-space: pre-wrap;">
                        ${this.escapeHtml(chunkText)}
                    </div>
                    <div style="margin-top: 8px; font-size: 0.8em; color: var(--text-muted);">
                        ${chunkText.length} caracteres
                    </div>
                </div>
            `;
        });

        this.debugChunks.innerHTML = html;
    }

    toggleChunkExpansion(chunkId) {
        const preview = document.getElementById(chunkId);
        const full = document.getElementById(`${chunkId}-full`);
        const button = event.target;

        if (preview && full) {
            if (preview.style.display === 'none') {
                preview.style.display = 'block';
                full.style.display = 'none';
                button.textContent = 'Ver completo';
            } else {
                preview.style.display = 'none';
                full.style.display = 'block';
                button.textContent = 'Ver resumen';
            }
        }
    }

    updateCharCounter() {
        if (!this.queryInput || !this.charCounter) return;
        
        const len = this.queryInput.value.length;
        const max = this.queryInput.maxLength || 1000;
        this.charCounter.textContent = `${len}/${max}`;
    }

    handleChatKeydown(e) {
        const isEnter = e.key === 'Enter';
        const sendCombo = (e.ctrlKey || e.metaKey) && isEnter && !e.shiftKey;
        if (sendCombo) {
            e.preventDefault();
            this.chatForm.requestSubmit();
        }
    }

    // === Utilidades ===
    async downloadFile(url, filename) {
        console.log('🔽 downloadFile - Iniciando descarga:', { url, filename });
        console.log('🔽 downloadFile - Token disponible:', !!this.getToken());
        
        try {
            const response = await this.authFetch(url);
            console.log('🔽 downloadFile - Response status:', response.status);
            console.log('🔽 downloadFile - Response headers:', Object.fromEntries(response.headers.entries()));
            
            if (!response.ok) {
                console.error('🔽 downloadFile - Error response:', response.status, response.statusText);
                if (response.status === 401) {
                    const isFirefox = navigator.userAgent.toLowerCase().includes('firefox');
                    const errorMsg = isFirefox 
                        ? 'Error de autenticación (Firefox). Verifica que JavaScript esté completamente habilitado y no bloqueado por extensiones.'
                        : 'Error de autenticación al descargar';
                    this.showToast(errorMsg, 'error', 8000);
                } else if (response.status === 404) {
                    this.showToast('Archivo no encontrado', 'error');
                } else {
                    this.showToast('Error al descargar el archivo', 'error');
                }
                return;
            }

            // Obtener el blob del archivo
            const blob = await response.blob();
            
            // Crear URL temporal para la descarga
            const downloadUrl = window.URL.createObjectURL(blob);
            
            // Crear elemento de descarga temporal
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            
            // Limpiar
            document.body.removeChild(a);
            window.URL.revokeObjectURL(downloadUrl);
            
            this.showToast('Archivo descargado correctamente', 'success');
        } catch (error) {
            console.error('Error downloading file:', error);
            this.showToast('Error de red al descargar', 'error');
        }
    }

    renderMarkdown(md) {
        if (!window.marked || !window.DOMPurify) return this.escapeHtml(md);
        
        // Configurar Highlight.js (autodetección sin lista fija de lenguajes)
        if (window.hljs && typeof window.hljs.configure === 'function') {
            try { window.hljs.configure({ languages: null }); } catch (_) {}
        }
        
        // Renderer personalizado compatible con versiones nuevas y antiguas de Marked
        const renderer = new marked.Renderer();
        // NOTA: En Marked v15+, los métodos del renderer reciben un "token" objeto.
        // En versiones anteriores, reciben (code, infostring, escaped).
        renderer.code = function (...args) {
            let codeText = '';
            let langInfo = '';
            let isEscaped = false;

            if (args.length === 1 && args[0] && typeof args[0] === 'object') {
                // Nuevo API (token)
                const token = args[0];
                // token.text es el contenido del bloque, token.lang o token.info el lenguaje
                codeText = String(token.text ?? token.code ?? token.raw ?? '');
                langInfo = String(token.lang ?? token.info ?? '').trim();
                // Marked ya entregó el texto "escapado" en token.text
                isEscaped = true;
            } else {
                // API legado (code, infostring, escaped)
                const [code, infostring, escaped] = args;
                codeText = String(code ?? '');
                langInfo = String(infostring ?? '').trim();
                isEscaped = !!escaped;
            }

            const classAttr = langInfo ? ` class="language-${langInfo}"` : '';
            const safeCode = isEscaped
                ? codeText
                : DOMPurify.sanitize(codeText, { ALLOWED_TAGS: [], ALLOWED_ATTR: [] });
            return `<pre><code${classAttr}>${safeCode}\n</code></pre>`;
        };

        marked.setOptions({ breaks: true, gfm: true, renderer });
        const html = marked.parse(String(md || ''));
        // Corrección: algunos modelos devuelven secuencias literales "<br>" que Marked convierte a &lt;br&gt; dentro de celdas de tabla.
        // Reconvertimos de forma segura las entidades &lt;br&gt; / &lt;br/\&gt; en etiquetas <br> reales antes de sanitizar.
        const htmlFixed = html.replace(/&lt;\s*br\s*\/?\s*&gt;/gi, '<br>');
        const safe = DOMPurify.sanitize(htmlFixed, {
            ALLOWED_TAGS: [
                'a','b','strong','i','em','u','s','p','br','ul','ol','li','blockquote','code','pre',
                'h1','h2','h3','h4','h5','h6','hr','span',
                'table','thead','tbody','tr','th','td'
            ],
            ALLOWED_ATTR: ['href','title','target','rel','class']
        });
        return safe;
    }

    // Normaliza respuestas que traen secuencias literales (\\n, \\r\\n, \\t, \\`\\`\\`) para que el Markdown se renderice correctamente
    normalizeMarkdownText(text) {
        if (text == null) return '';
        let s = String(text);

        // Hack: Pre-procesar bloques de código para evitar que rompan tablas al normalizar saltos de línea
        // Buscamos ```lang\n...\n``` y lo convertimos a HTML con entidades de salto de línea
        // Esto permite que marked.js renderice la tabla correctamente y highlight.js resalte el código
        s = s.replace(/```(\w*)\\n(.*?)\\n```/gs, (match, lang, code) => {
            // Reemplazamos \n con entidad HTML y escapamos caracteres HTML básicos
            const cleanCode = code
                .replace(/\\n/g, '&#10;')
                .replace(/\\t/g, '    ')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;');
            const langClass = lang ? ` class="language-${lang}"` : '';
            return `<pre><code${langClass}>${cleanCode}</code></pre>`;
        });

        // Evitar normalizar si ya hay saltos reales abundantes y casi no hay secuencias literales
        // Aun así, las sustituciones siguientes son seguras porque actúan solo sobre barras invertidas
        s = s.replace(/\\r\\n/g, '\n');
        s = s.replace(/\\n/g, '\n');
        s = s.replace(/\\t/g, '    ');
        // Normalizar comillas invertidas triples escapadas (\`\`\`) a ```
        s = s.replace(/\\`\\`\\`/g, '```');
        // Normalizar comillas invertidas simples escapadas (\`) a `
        s = s.replace(/\\`/g, '`');
        return s;
    }

    applyHighlightTheme(theme) {
        const lightLink = document.getElementById('hljs-theme-light');
        const darkLink = document.getElementById('hljs-theme-dark');
        if (!lightLink || !darkLink) return;
        const useDark = theme === 'dark';
        darkLink.disabled = !useDark;
        lightLink.disabled = useDark;
    }

    initSyntaxHighlight(container) {
        try {
            if (!window.hljs) return;
            const scope = container || document;
            // Incluimos 'table code' para soportar bloques de código dentro de tablas
            const codeBlocks = scope.querySelectorAll('pre code, code[class^="language-"], table code');
            codeBlocks.forEach((block) => {
                // Si el bloque ya fue resaltado, evitar trabajo extra
                if (!block.classList.contains('hljs')) {
                    window.hljs.highlightElement(block);
                }
            });
        } catch (e) {
            console.warn('Highlight init skipped:', e);
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    buildStandaloneHTML(title, innerHtml, opts = {}) {
        const { printable = false, autoPrint = false } = opts;
        const styles = `
            :root {
                --bg: #0b0f14;
                --text: #e5e7eb;
                --muted: #9aa0a6;
                --card: #0f172a;
                --border: #263043;
                --primary: #ff00ff;
                --accent: #39ff14;
            }
            * { box-sizing: border-box; }
            html, body { margin: 0; padding: 0; }
            body {
                font-family: -apple-system, Segoe UI, Roboto, Inter, system-ui, sans-serif;
                color: var(--text);
                background: radial-gradient(1000px 400px at 10% -10%, color-mix(in oklab, var(--primary) 15%, transparent) 0%, transparent 70%),
                            radial-gradient(800px 400px at 110% 10%, color-mix(in oklab, var(--accent) 20%, transparent) 0%, transparent 70%),
                            linear-gradient(180deg, #0b0f1420 0%, #0b0f1410 100%),
                            #0b0f14;
                padding: 24px;
                line-height: 1.6;
            }
            .doc {
                max-width: 900px;
                margin: 0 auto;
                background: #0f172a;
                border: 1px solid #263043;
                border-radius: 14px;
                padding: 24px;
                box-shadow: 0 10px 30px rgba(0,0,0,.35);
            }
            h1,h2,h3 { margin: 0 0 10px; }
            .meta { color: var(--muted); margin-bottom: 16px; font-size: 12px; }
            .markdown code { background: #111827; border: 1px solid #1f2937; padding: 2px 6px; border-radius: 6px; }
            .markdown pre { background: #111827; border: 1px solid #1f2937; color: #e5e7eb; padding: 12px; border-radius: 10px; overflow: auto; }
            .markdown table { border-collapse: collapse; width: 100%; margin: 12px 0; }
            .markdown th, .markdown td { border: 1px solid #374151; padding: 8px 10px; text-align: left; }
            .markdown th { background: #0d1b2a; color: #e5e7eb; }
            .footer-note { margin-top: 20px; color: var(--muted); font-size: 12px; }
            @media print {
                body { background: white; }
                .doc { box-shadow: none; background: white; color: black; border-color: #ccc; }
                .markdown code { background: #f3f4f6; border-color: #e5e7eb; color: #111827; }
                .markdown pre { background: #f3f4f6; border-color: #e5e7eb; color: #111827; }
                .markdown th, .markdown td { border-color: #d1d5db; }
                .markdown th { background: #f9fafb; color: #111827; }
                a { color: black; }
            }
        `;
        const now = new Date();
        const ts = now.toLocaleString();
        // Sanitize the provided innerHtml once more by writing into a container and reading back
        // to avoid inline scripts sneaking in (defense in depth)
        const safe = (function(html){
            try {
                if (window.DOMPurify) return DOMPurify.sanitize(html);
            } catch (_) {}
            return html;
        })(innerHtml);
        const autoPrintScript = autoPrint ? '<script>window.addEventListener("load",()=>setTimeout(()=>window.print(),300));<\/script>' : '';
        const printableHint = printable ? '<meta name="robots" content="noindex">' : '';
        return `<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${this.escapeHtml(title)}</title>
${printableHint}
<link rel="stylesheet" href="/static/libs/github-dark-dimmed.min.css">
<style>${styles}</style>
</head>
<body>
  <div class="doc">
    <h1>${this.escapeHtml(title)}</h1>
    <div class="meta">Generado ${ts} — Alice Vectorial Library</div>
    <div class="markdown">${safe}</div>
    <div class="footer-note">Consejo: en el diálogo de impresión elige "Guardar como PDF".</div>
  </div>
<script src="/static/libs/highlight.min.js"></script>
<script>try{document.querySelectorAll('pre code, code[class^="language-"]').forEach((el)=>{if(window.hljs&&!el.classList.contains('hljs')){window.hljs.highlightElement(el);}});}catch(e){console.warn('hljs export init skipped',e);}</script>
${autoPrintScript}
</body>
</html>`;
    }

    showToast(message, type = 'success', timeout = 3500) {
        if (!this.toasts) return;
        
        const toast = document.createElement('div');
        toast.className = `toast ${type} fade`;
        toast.setAttribute('role', 'status');
        toast.textContent = message;
        
        this.toasts.appendChild(toast);
        requestAnimationFrame(() => { toast.style.opacity = '1'; });
        
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(-4px)';
            setTimeout(() => toast.remove(), 220);
        }, timeout);
    }
}

// Inicializar la aplicación cuando el DOM esté listo
document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 app.js - DOMContentLoaded - Inicializando aplicación');
    console.log('🚀 app.js - URL actual:', window.location.href);
    console.log('🚀 app.js - Token en localStorage:', !!localStorage.getItem('token'));
    window.aliceApp = new AliceVectorialApp();
    console.log('🚀 app.js - AliceVectorialApp inicializada');
});