// Global variables
let authToken = localStorage.getItem('auth_token');
let currentUser = null;
let userTier = 'free'; // track user subscription tier

// DOM elements
const loginBtn = document.getElementById('login-btn');
const registerBtn = document.getElementById('register-btn');
const getStartedBtn = document.getElementById('get-started-btn');
const loginModal = document.getElementById('login-modal');
const registerModal = document.getElementById('register-modal');
const landing = document.getElementById('landing');
const dashboard = document.getElementById('dashboard');
const logoutBtn = document.getElementById('logout-btn');

// Initialize app
document.addEventListener('DOMContentLoaded', function() {
    setupEventListeners();
    if (authToken) {
        showDashboard();
        loadUserData();
    }
});

// Event listeners
function setupEventListeners() {
    // Navigation
    loginBtn.addEventListener('click', showLoginModal);
    registerBtn.addEventListener('click', showRegisterModal);
    getStartedBtn.addEventListener('click', showRegisterModal);
    logoutBtn.addEventListener('click', logout);

    // Modal controls
    document.querySelectorAll('.close').forEach(close => {
        close.addEventListener('click', closeModals);
    });

    document.getElementById('show-register').addEventListener('click', (e) => {
        e.preventDefault();
        closeModals();
        showRegisterModal();
    });

    document.getElementById('show-login').addEventListener('click', (e) => {
        e.preventDefault();
        closeModals();
        showLoginModal();
    });

    // Forms
    document.getElementById('login-form').addEventListener('submit', handleLogin);
    document.getElementById('register-form').addEventListener('submit', handleRegister);
    document.getElementById('track-form').addEventListener('submit', handleTrackInstagram);

    // Payment buttons
    document.querySelectorAll('.plan-btn').forEach(btn => {
        btn.addEventListener('click', handlePayment);
    });

    // Close modals when clicking outside
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) {
            closeModals();
        }
    });

    // Prevent form submission if modal is not visible
    document.addEventListener('submit', (e) => {
        const form = e.target;
        const modal = form.closest('.modal');
        if (modal && modal.style.display === 'none') {
            e.preventDefault();
            return false;
        }
    });
}

// Modal functions
function showLoginModal() {
    loginModal.style.display = 'block';
}

function showRegisterModal() {
    registerModal.style.display = 'block';
}

function closeModals() {
    loginModal.style.display = 'none';
    registerModal.style.display = 'none';
}

// Authentication functions
async function handleLogin(e) {
    e.preventDefault();
    const email = document.getElementById('login-email').value;
    const password = document.getElementById('login-password').value;

    try {
        const response = await fetch('/api/auth/token', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: new URLSearchParams({
                username: email.includes('@') ? email : email,
                password: password
            })
        });

        const data = await response.json();

        if (response.ok) {
            authToken = data.access_token;
            localStorage.setItem('auth_token', authToken);
            closeModals();
            showDashboard();
            loadUserData();
            showNotification('Login successful!', 'success');
        } else {
            showNotification(data.detail || 'Login failed', 'error');
        }
    } catch (error) {
        showNotification('Network error. Please try again.', 'error');
        console.error('Login error:', error);
    }
}

async function handleRegister(e) {
    e.preventDefault();
    const username = document.getElementById('register-username').value;
    const email = document.getElementById('register-email').value;
    const password = document.getElementById('register-password').value;

    try {
        const response = await fetch('/api/auth/register', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                username: username,
                email: email,
                password: password
            })
        });

        const data = await response.json();

        if (response.ok) {
            showNotification('Registration successful! Please login.', 'success');
            closeModals();
            showLoginModal();
        } else {
            showNotification(data.detail || 'Registration failed', 'error');
        }
    } catch (error) {
        showNotification('Network error. Please try again.', 'error');
        console.error('Register error:', error);
    }
}

function logout() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem('auth_token');
    showLanding();
    showNotification('Logged out successfully', 'success');
}

// Dashboard functions
function showDashboard() {
    landing.classList.add('hidden');
    dashboard.classList.remove('hidden');
}

function showLanding() {
    dashboard.classList.add('hidden');
    landing.classList.remove('hidden');
}

async function loadUserData() {
    if (!authToken) return;

    try {
        const response = await fetch('/api/auth/me', {
            headers: {
                'Authorization': `Bearer ${authToken}`
            }
        });

        if (response.ok) {
            currentUser = await response.json();
            updateDashboard();
        } else {
            logout();
        }
    } catch (error) {
        console.error('Error loading user data:', error);
    }
}

function updateDashboard() {
    if (!currentUser) return;

    document.getElementById('account-status').textContent = 
        currentUser.is_premium ? 'Premium' : 'Free';
    
    // Update other stats as needed
    document.getElementById('followers-count').textContent = 'N/A';
    document.getElementById('following-count').textContent = 'N/A';
}

// Instagram tracking
async function handleTrackInstagram(e) {
    e.preventDefault();
    const username = document.getElementById('instagram-username').value;

    if (!authToken) {
        showNotification('Please login first', 'error');
        return;
    }

    try {
        showNotification('Starting to track @' + username + '...', 'info');
        
        const response = await fetch('/api/tracking/accounts', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify({
                instagram_username: username
            })
        });

        const data = await response.json();

        if (response.ok) {
            showNotification('Successfully started tracking @' + username, 'success');
            document.getElementById('instagram-username').value = '';
            loadActivity();
        } else {
            showNotification(data.detail || 'Failed to track account', 'error');
        }
    } catch (error) {
        showNotification('Network error. Please try again.', 'error');
        console.error('Tracking error:', error);
    }
}

// Payment handling
async function handlePayment(e) {
    const planType = e.target.getAttribute('data-plan');
    
    if (!authToken) {
        showNotification('Please login first', 'error');
        return;
    }

    try {
        showNotification('Redirecting to PayPal...', 'info');
        
        const response = await fetch('/api/payments/create-payment', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify({
                plan_type: planType,
                return_url: window.location.origin + '/payment-success',
                cancel_url: window.location.origin + '/payment-cancel'
            })
        });

        const data = await response.json();

        if (response.ok && data.approval_url) {
            window.location.href = data.approval_url;
        } else {
            showNotification('Payment setup failed. Please try again.', 'error');
        }
    } catch (error) {
        showNotification('Network error. Please try again.', 'error');
        console.error('Payment error:', error);
    }
}

// Activity loading
async function loadActivity() {
    if (!authToken) return;

    try {
        const response = await fetch('/api/reports/activity', {
            headers: {
                'Authorization': `Bearer ${authToken}`
            }
        });

        if (response.ok) {
            const data = await response.json();
            updateActivityList(data.activities || []);
        }
    } catch (error) {
        console.error('Error loading activity:', error);
    }
}

function updateActivityList(activities) {
    const activityList = document.getElementById('activity-list');
    
    if (activities.length === 0) {
        activityList.innerHTML = '<p>No activity yet. Start tracking an Instagram account to see updates here.</p>';
        return;
    }

    activityList.innerHTML = activities.map(activity => `
        <div class="activity-item">
            <strong>@${activity.username}</strong>: ${activity.description}
            <span class="activity-time">${new Date(activity.timestamp).toLocaleDateString()}</span>
        </div>
    `).join('');
}

// Notifications
function showNotification(message, type = 'info') {
    // Remove existing notifications
    const existingNotification = document.querySelector('.notification');
    if (existingNotification) {
        existingNotification.remove();
    }

    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    
    // Style the notification
    Object.assign(notification.style, {
        position: 'fixed',
        top: '20px',
        right: '20px',
        padding: '1rem 1.5rem',
        borderRadius: '5px',
        color: 'white',
        zIndex: '3000',
        fontSize: '0.9rem',
        maxWidth: '300px',
        boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
        backgroundColor: type === 'success' ? '#4CAF50' : 
                        type === 'error' ? '#f44336' : 
                        type === 'info' ? '#2196F3' : '#ff9800'
    });

    document.body.appendChild(notification);

    // Remove after 5 seconds
    setTimeout(() => {
        if (notification.parentNode) {
            notification.remove();
        }
    }, 5000);
}

// Handle URL parameters for payment returns
const urlParams = new URLSearchParams(window.location.search);
if (urlParams.get('success') === 'true') {
    showNotification('Payment successful! Your account has been upgraded.', 'success');
} else if (urlParams.get('cancelled') === 'true') {
    showNotification('Payment was cancelled.', 'info');
}