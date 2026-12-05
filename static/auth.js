// Alice Vectorial Library - Autenticación
// JavaScript para la página de login/registro

class AuthPage {
    constructor() {
        this.initializeTheme();
        this.initializeElements();
        this.setupEventListeners();
        this.checkExistingAuth();
    }

    initializeTheme() {
        // Inicializar tema desde preferencia del usuario o sistema
        const saved = localStorage.getItem('theme');
        const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
        const theme = saved || (prefersDark ? 'dark' : 'light');
        document.documentElement.setAttribute('data-theme', theme);
    }

    initializeElements() {
        // Elementos del DOM
        this.themeToggle = document.getElementById('theme-toggle');
        this.loginSection = document.getElementById('login-section');
        this.registerSection = document.getElementById('register-section');
        this.forgotPasswordSection = document.getElementById('forgot-password-section');
        this.resetPasswordSection = document.getElementById('reset-password-section');
        
        this.loginForm = document.getElementById('login-form');
        this.registerForm = document.getElementById('register-form');
        this.forgotPasswordForm = document.getElementById('forgot-password-form');
        this.resetPasswordForm = document.getElementById('reset-password-form');
        
        this.showRegisterBtn = document.getElementById('show-register');
        this.showLoginBtn = document.getElementById('show-login');
        this.showForgotPasswordBtn = document.getElementById('show-forgot-password');
        this.backToLoginFromForgotBtn = document.getElementById('back-to-login-from-forgot');
        
        this.toasts = document.getElementById('toasts');

        // Botones de formulario
        this.loginBtn = document.getElementById('login-btn');
        this.registerBtn = document.getElementById('register-btn');
        this.forgotPasswordBtn = document.getElementById('forgot-password-btn');
        this.resetPasswordBtn = document.getElementById('reset-password-btn');
    }

    setupEventListeners() {
        // Cambio de tema
        if (this.themeToggle) {
            this.themeToggle.addEventListener('click', () => this.toggleTheme());
        }

        // Navegación entre formularios
        if (this.showRegisterBtn) {
            this.showRegisterBtn.addEventListener('click', () => this.showRegisterForm());
        }
        if (this.showLoginBtn) {
            this.showLoginBtn.addEventListener('click', () => this.showLoginForm());
        }
        if (this.showForgotPasswordBtn) {
            this.showForgotPasswordBtn.addEventListener('click', () => this.showForgotPasswordForm());
        }
        if (this.backToLoginFromForgotBtn) {
            this.backToLoginFromForgotBtn.addEventListener('click', () => this.showLoginForm());
        }

        // Envío de formularios
        if (this.loginForm) {
            this.loginForm.addEventListener('submit', (e) => this.handleLogin(e));
        }
        if (this.registerForm) {
            this.registerForm.addEventListener('submit', (e) => this.handleRegister(e));
        }
        if (this.forgotPasswordForm) {
            this.forgotPasswordForm.addEventListener('submit', (e) => this.handleForgotPassword(e));
        }
        if (this.resetPasswordForm) {
            this.resetPasswordForm.addEventListener('submit', (e) => this.handleResetPassword(e));
        }

        // Validación en tiempo real para el registro
        const confirmPasswordInput = document.getElementById('register-confirm');
        const passwordInput = document.getElementById('register-password');
        
        if (confirmPasswordInput && passwordInput) {
            confirmPasswordInput.addEventListener('input', () => {
                this.validatePasswordMatch();
            });
            passwordInput.addEventListener('input', () => {
                this.validatePasswordMatch();
            });
        }

        // Enter key navigation
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                // Aquí podrías añadir lógica para cerrar modales si decides añadirlos
            }
        });
    }

    toggleTheme() {
        const html = document.documentElement;
        const current = html.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';
        html.setAttribute('data-theme', next);
        localStorage.setItem('theme', next);
    }

    showRegisterForm() {
        this.loginSection.classList.add('hidden');
        this.registerSection.classList.remove('hidden');
        
        // Focus en el primer input del registro
        const firstInput = this.registerSection.querySelector('input');
        if (firstInput) {
            setTimeout(() => firstInput.focus(), 100);
        }
    }

    showLoginForm() {
        this.registerSection.classList.add('hidden');
        this.loginSection.classList.remove('hidden');
        
        // Focus en el primer input del login
        const firstInput = this.loginSection.querySelector('input');
        if (firstInput) {
            setTimeout(() => firstInput.focus(), 100);
        }
    }

    validatePasswordMatch() {
        const password = document.getElementById('register-password').value;
        const confirmPassword = document.getElementById('register-confirm').value;
        const confirmInput = document.getElementById('register-confirm');
        
        if (confirmPassword && password !== confirmPassword) {
            confirmInput.setCustomValidity('Las contraseñas no coinciden');
        } else {
            confirmInput.setCustomValidity('');
        }
    }

    async handleLogin(e) {
        e.preventDefault();
        
        const formData = new FormData(this.loginForm);
        const email = formData.get('email').trim();
        const password = formData.get('password');

        if (!email || !password) {
            this.showToast('Por favor completa todos los campos', 'error');
            return;
        }

        this.setLoading(this.loginBtn, true);

        try {
            const params = new URLSearchParams();
            params.append('username', email);
            params.append('password', password);

            const response = await fetch('/auth/token', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body: params
            });

            if (!response.ok) {
                const errorData = await response.json();
                this.showToast(errorData.detail || 'Error al iniciar sesión', 'error');
                return;
            }

            const data = await response.json();
            
            if (data && data.access_token) {
                localStorage.setItem('token', data.access_token);
                localStorage.setItem('userEmail', email);
                
                this.showToast('Inicio de sesión exitoso', 'success');
                
                // Redirigir al dashboard después de un breve delay
                setTimeout(() => {
                    window.location.href = '/dashboard';
                }, 1500);
            }

        } catch (error) {
            console.error('Login error:', error);
            this.showToast('Error de conexión', 'error');
        } finally {
            this.setLoading(this.loginBtn, false);
        }
    }

    async handleRegister(e) {
        e.preventDefault();
        
        const formData = new FormData(this.registerForm);
        const email = formData.get('email').trim();
        const password = formData.get('password');
        const confirmPassword = formData.get('confirmPassword');

        // Validaciones
        if (!email || !password || !confirmPassword) {
            this.showToast('Por favor completa todos los campos', 'error');
            return;
        }

        if (password.length < 6) {
            this.showToast('La contraseña debe tener al menos 6 caracteres', 'error');
            return;
        }

        if (password !== confirmPassword) {
            this.showToast('Las contraseñas no coinciden', 'error');
            return;
        }

        // Validación de email
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email)) {
            this.showToast('Por favor introduce un email válido', 'error');
            return;
        }

        this.setLoading(this.registerBtn, true);

        try {
            const response = await fetch('/auth/register', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ email, password })
            });

            if (!response.ok) {
                const errorData = await response.json();
                const errorMessage = errorData.detail || 'Error al crear la cuenta';
                
                this.showToast(errorMessage, 'error');
                return;
            }

            this.showToast('Cuenta creada. Por favor verifica tu correo electrónico.', 'success');
            
            // Limpiar formulario y mostrar login
            this.registerForm.reset();
            setTimeout(() => {
                this.showLoginForm();
            }, 3000);

        } catch (error) {
            console.error('Register error:', error);
            this.showToast('Error de conexión', 'error');
        } finally {
            this.setLoading(this.registerBtn, false);
        }
    }

    checkExistingAuth() {
        // Verificar parámetros URL para acciones de correo
        const urlParams = new URLSearchParams(window.location.search);
        const action = urlParams.get('action');
        const token = urlParams.get('token');

        if (action && token) {
            if (action === 'verify') {
                this.handleEmailVerification(token);
                return;
            } else if (action === 'reset') {
                this.showResetPasswordForm(token);
                return;
            }
        }

        // Verificar si ya hay token guardado
        const tokenStored = localStorage.getItem('token');
        if (tokenStored) {
            // Validar token con backend o redirigir
            window.location.href = '/dashboard';
        }
    }

    showForgotPasswordForm() {
        this.loginSection.classList.add('hidden');
        this.registerSection.classList.add('hidden');
        this.forgotPasswordSection.classList.remove('hidden');
    }

    showResetPasswordForm(token) {
        this.loginSection.classList.add('hidden');
        this.registerSection.classList.add('hidden');
        this.forgotPasswordSection.classList.add('hidden');
        this.resetPasswordSection.classList.remove('hidden');
        
        const tokenInput = document.getElementById('reset-token');
        if (tokenInput) {
            tokenInput.value = token;
        }
    }

    async handleForgotPassword(e) {
        e.preventDefault();
        const email = document.getElementById('forgot-email').value;
        
        this.setLoading(this.forgotPasswordBtn, true);
        
        try {
            const response = await fetch('/auth/forgot-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ email })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.showToast('Si el correo existe, se ha enviado un enlace de recuperación', 'success');
                setTimeout(() => this.showLoginForm(), 3000);
            } else {
                this.showToast(data.detail || 'Error al solicitar recuperación', 'error');
            }
        } catch (error) {
            this.showToast('Error de conexión', 'error');
        } finally {
            this.setLoading(this.forgotPasswordBtn, false);
        }
    }

    async handleResetPassword(e) {
        e.preventDefault();
        const token = document.getElementById('reset-token').value;
        const newPassword = document.getElementById('reset-password-new').value;
        const confirmPassword = document.getElementById('reset-password-confirm').value;
        
        if (newPassword !== confirmPassword) {
            this.showToast('Las contraseñas no coinciden', 'error');
            return;
        }
        
        this.setLoading(this.resetPasswordBtn, true);
        
        try {
            const response = await fetch('/auth/reset-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ token, new_password: newPassword })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.showToast('Contraseña actualizada exitosamente', 'success');
                setTimeout(() => {
                    window.location.href = '/static/auth.html'; // Recargar sin parámetros
                }, 2000);
            } else {
                this.showToast(data.detail || 'Error al restablecer contraseña', 'error');
            }
        } catch (error) {
            this.showToast('Error de conexión', 'error');
        } finally {
            this.setLoading(this.resetPasswordBtn, false);
        }
    }

    async handleEmailVerification(token) {
        try {
            const response = await fetch('/auth/verify-email', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ token })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.showToast('Email verificado exitosamente. Ya puedes iniciar sesión.', 'success');
                // Limpiar URL
                window.history.replaceState({}, document.title, window.location.pathname);
            } else {
                this.showToast(data.detail || 'Error al verificar email', 'error');
            }
        } catch (error) {
            this.showToast('Error de conexión al verificar email', 'error');
        }
    }

    setLoading(btn, isLoading) {
        if (!btn) return;
        const spinner = btn.querySelector('.btn-spinner');
        const text = btn.querySelector('.btn-text');
        
        if (isLoading) {
            btn.disabled = true;
            if (spinner) spinner.style.display = 'inline-block';
            if (text) text.style.opacity = '0.7';
        } else {
            btn.disabled = false;
            if (spinner) spinner.style.display = 'none';
            if (text) text.style.opacity = '1';
        }
    }

    // Alias para compatibilidad con código anterior
    setButtonLoading(btn, isLoading) {
        this.setLoading(btn, isLoading);
    }

    showToast(message, type = 'info') {
        // Implementación simple de toast si no existe
        if (!this.toasts) {
            alert(message);
            return;
        }
        
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        
        this.toasts.appendChild(toast);
        
        // Trigger reflow
        toast.offsetHeight;
        
        toast.classList.add('show');
        
        setTimeout(() => {
            toast.classList.remove('show');
            setTimeout(() => {
                toast.remove();
            }, 300);
        }, 3000);
    }

    // Utilidades
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Inicializar cuando el DOM esté listo
document.addEventListener('DOMContentLoaded', () => {
    window.authPage = new AuthPage();
});

// También manejar el caso de que el script se cargue después del DOM
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        if (!window.authPage) {
            window.authPage = new AuthPage();
        }
    });
} else {
    // DOM ya cargado
    if (!window.authPage) {
        window.authPage = new AuthPage();
    }
}