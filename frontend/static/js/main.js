/**
 * Face Recognition System - Main JavaScript
 */

// ===================== State =====================
const state = {
    currentView: 'home',
    chart: null,
    adminChart: null,
    mediaStream: null,
    recogStream: null,
    recordsPage: 1,
    adminRecordsPage: 1
};

// ===================== API Calls =====================
const API = {
    async request(url, options = {}) {
        const config = {
            headers: { 'Content-Type': 'application/json' },
            ...options
        };
        // Don't set Content-Type for FormData
        if (options.body instanceof FormData) {
            delete config.headers['Content-Type'];
        }
        try {
            const res = await fetch(url, config);
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || '请求失败');
            return data;
        } catch (e) {
            if (e.name === 'TypeError') throw new Error('网络连接失败，请检查服务器是否运行');
            throw e;
        }
    },

    // Auth
    checkAuth: () => API.request('/api/auth/check'),
    login: (data) => API.request('/api/auth/login', { method: 'POST', body: JSON.stringify(data) }),
    logout: () => API.request('/api/auth/logout', { method: 'POST' }),

    // Register
    register: (formData) => fetch('/api/auth/register', { method: 'POST', body: formData }).then(r => {
        const data = r.json();
        if (!r.ok) return data.then(d => { throw new Error(d.error || '注册失败') });
        return data;
    }),

    // Recognition
    recognize: (formData) => fetch('/api/recognition/recognize', { method: 'POST', body: formData }).then(r => {
        const data = r.json();
        if (!r.ok) return data.then(d => { throw new Error(d.error || '识别失败') });
        return data;
    }),

    // User
    getProfile: () => API.request('/api/user/profile'),
    getMyRecords: (page = 1) => API.request(`/api/user/records?page=${page}`),
    getMyStats: () => API.request('/api/user/stats'),

    // Admin
    getUsers: () => API.request('/api/admin/users'),
    deleteUser: (id) => API.request(`/api/admin/users/${id}`, { method: 'DELETE' }),
    toggleUser: (id) => API.request(`/api/admin/users/${id}/toggle`, { method: 'POST' }),
    getAdminRecords: (params = {}) => {
        const q = new URLSearchParams(params).toString();
        return API.request(`/api/admin/records?${q}`);
    },
    getAdminSummary: () => API.request('/api/admin/summary'),
    getAdminStats: (params = {}) => {
        const q = new URLSearchParams(params).toString();
        return API.request(`/api/admin/stats?${q}`);
    }
};

// ===================== Router =====================
function showView(viewName) {
    // Hide all views
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    // Show target view
    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) targetView.classList.add('active');
    state.currentView = viewName;

    // Update nav
    document.querySelectorAll('.nav-link[data-view]').forEach(l => l.classList.remove('active'));
    const navLink = document.querySelector(`.nav-link[data-view="${viewName}"]`);
    if (navLink) navLink.classList.add('active');

    // Close mobile menu
    document.getElementById('navMenu').classList.remove('open');

    // Load view-specific data
    switch (viewName) {
        case 'dashboard': loadDashboard(); break;
        case 'admin': loadAdmin(); break;
        case 'register': resetUpload(); break;
        case 'recognize': setupRecognitionCamera(); break;
        default:
            if (state.recogStream) stopRecognitionCamera();
            if (state.mediaStream) stopCamera();
            break;
    }
}

function toggleMobileMenu() {
    document.getElementById('navMenu').classList.toggle('open');
}

// ===================== Auth =====================
async function checkAuthState() {
    try {
        const data = await API.checkAuth();
        if (data.authenticated) {
            document.getElementById('navLogin').style.display = 'none';
            document.getElementById('navRegister').style.display = 'none';
            document.getElementById('navDashboard').style.display = 'inline';
            document.getElementById('navLogout').style.display = 'inline';
            if (data.user.role === 'admin') {
                document.getElementById('navAdmin').style.display = 'inline';
            } else {
                document.getElementById('navAdmin').style.display = 'none';
            }
            return data.user;
        }
    } catch (e) {
        // Not logged in
    }
    // Not logged in
    document.getElementById('navLogin').style.display = 'inline';
    document.getElementById('navRegister').style.display = 'inline';
    document.getElementById('navDashboard').style.display = 'none';
    document.getElementById('navAdmin').style.display = 'none';
    document.getElementById('navLogout').style.display = 'none';
    return null;
}

async function handleLogin(e) {
    e.preventDefault();
    const btn = document.getElementById('loginBtn');
    const errorEl = document.getElementById('loginError');

    btn.disabled = true;
    btn.querySelector('.btn-text').style.display = 'none';
    btn.querySelector('.btn-loading').style.display = 'inline';
    errorEl.textContent = '';

    try {
        const data = await API.login({
            username: document.getElementById('loginUsername').value.trim(),
            password: document.getElementById('loginPassword').value
        });
        showToast('登录成功！', 'success');
        await checkAuthState();
        showView('dashboard');
        document.getElementById('loginForm').reset();
    } catch (e) {
        errorEl.textContent = e.message;
    } finally {
        btn.disabled = false;
        btn.querySelector('.btn-text').style.display = 'inline';
        btn.querySelector('.btn-loading').style.display = 'none';
    }
}

async function handleRegister(e) {
    e.preventDefault();
    const btn = document.getElementById('registerBtn');
    const errorEl = document.getElementById('registerError');

    const username = document.getElementById('regUsername').value.trim();
    const password = document.getElementById('regPassword').value;
    const studentId = document.getElementById('regStudentId').value.trim();
    const idCard = document.getElementById('regIdCard').value.trim();
    const faceFile = document.getElementById('faceFile').files[0];
    const canvas = document.getElementById('photoCanvas');
    let hasPhoto = faceFile || (canvas.dataset.hasPhoto === 'true');

    if (!hasPhoto) {
        errorEl.textContent = '请上传人脸照片或使用摄像头拍摄';
        return;
    }

    btn.disabled = true;
    btn.querySelector('.btn-text').style.display = 'none';
    btn.querySelector('.btn-loading').style.display = 'inline';
    errorEl.textContent = '';

    try {
        const formData = new FormData();
        formData.append('username', username);
        formData.append('password', password);
        formData.append('student_id', studentId);
        formData.append('id_card', idCard);

        if (canvas.dataset.hasPhoto === 'true') {
            // Use canvas photo
            const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
            formData.append('face_image', blob, 'camera_capture.png');
        } else if (faceFile) {
            formData.append('face_image', faceFile);
        }

        await API.register(formData);
        showToast('注册成功！请登录', 'success');
        showView('login');
        document.getElementById('registerForm').reset();
        resetUpload();
    } catch (e) {
        errorEl.textContent = e.message;
    } finally {
        btn.disabled = false;
        btn.querySelector('.btn-text').style.display = 'inline';
        btn.querySelector('.btn-loading').style.display = 'none';
    }
}

async function logout() {
    try {
        await API.logout();
    } catch (e) { /* ignore */ }
    if (state.recogStream) stopRecognitionCamera();
    if (state.mediaStream) stopCamera();
    showToast('已退出登录', 'info');
    await checkAuthState();
    showView('home');
}

// ===================== Upload & Camera =====================
function previewUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (ev) => {
        document.getElementById('uploadPlaceholder').style.display = 'none';
        const preview = document.getElementById('uploadPreview');
        preview.style.display = 'block';
        document.getElementById('previewImage').src = ev.target.result;
        document.getElementById('uploadStatus').textContent = `已选择: ${file.name}`;
    };
    reader.readAsDataURL(file);
}

function resetUpload() {
    document.getElementById('faceFile').value = '';
    document.getElementById('uploadPlaceholder').style.display = 'block';
    document.getElementById('uploadPreview').style.display = 'none';
    document.getElementById('uploadStatus').textContent = '';
    document.getElementById('photoCanvas').dataset.hasPhoto = 'false';
}

function toggleCamera(checked) {
    const container = document.getElementById('cameraContainer');
    if (checked) {
        container.style.display = 'block';
        startCamera();
    } else {
        container.style.display = 'none';
        stopCamera();
    }
}

async function startCamera() {
    try {
        state.mediaStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 640, height: 480 } });
        document.getElementById('cameraVideo').srcObject = state.mediaStream;
    } catch (e) {
        showToast('无法访问摄像头: ' + e.message, 'error');
        document.getElementById('useCamera').checked = false;
        document.getElementById('cameraContainer').style.display = 'none';
    }
}

function stopCamera() {
    if (state.mediaStream) {
        state.mediaStream.getTracks().forEach(t => t.stop());
        state.mediaStream = null;
    }
    document.getElementById('cameraVideo').srcObject = null;
}

function capturePhoto() {
    const video = document.getElementById('cameraVideo');
    const canvas = document.getElementById('photoCanvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0);
    canvas.dataset.hasPhoto = 'true';

    // Show preview
    document.getElementById('uploadPlaceholder').style.display = 'none';
    document.getElementById('uploadPreview').style.display = 'block';
    document.getElementById('previewImage').src = canvas.toDataURL('image/png');
    document.getElementById('uploadStatus').textContent = '已通过摄像头拍摄';

    // Auto-stop camera
    stopCamera();
    document.getElementById('cameraContainer').style.display = 'none';
    document.getElementById('useCamera').checked = false;
}

// ===================== Recognition =====================
async function setupRecognitionCamera() {
    try {
        state.recogStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 640, height: 480 } });
        document.getElementById('recogVideo').srcObject = state.recogStream;
        document.getElementById('recogResult').style.display = 'none';
        document.getElementById('recogLoading').style.display = 'none';
        document.getElementById('startRecogBtn').style.display = 'inline-flex';
        document.getElementById('recogOverlay').style.display = 'flex';
    } catch (e) {
        showToast('无法访问摄像头: ' + e.message, 'error');
    }
}

function stopRecognitionCamera() {
    if (state.recogStream) {
        state.recogStream.getTracks().forEach(t => t.stop());
        state.recogStream = null;
    }
    document.getElementById('recogVideo').srcObject = null;
}

async function startRecognition() {
    const video = document.getElementById('recogVideo');
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0);

    // Show loading
    document.getElementById('recogResult').style.display = 'none';
    document.getElementById('startRecogBtn').style.display = 'none';
    document.getElementById('recogLoading').style.display = 'block';
    document.getElementById('recogOverlay').style.display = 'none';

    try {
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        const formData = new FormData();
        formData.append('face_image', blob, 'recognition.png');

        const data = await API.recognize(formData);

        document.getElementById('recogLoading').style.display = 'none';
        document.getElementById('recogResult').style.display = 'block';

        if (data.recognized) {
            document.getElementById('recogSuccess').style.display = 'block';
            document.getElementById('recogFailed').style.display = 'none';
            document.getElementById('recogUsername').textContent = data.user.username;
            document.getElementById('recogStudentId').textContent = data.user.student_id;
            document.getElementById('recogConfidence').textContent =
                data.confidence < 50 ? '高' : data.confidence < 70 ? '中' : '一般';
        } else {
            document.getElementById('recogSuccess').style.display = 'none';
            document.getElementById('recogFailed').style.display = 'block';
            document.getElementById('recogErrorMsg').textContent = data.error || '未识别到匹配的人脸';
        }
    } catch (e) {
        document.getElementById('recogLoading').style.display = 'none';
        document.getElementById('recogResult').style.display = 'block';
        document.getElementById('recogSuccess').style.display = 'none';
        document.getElementById('recogFailed').style.display = 'block';
        document.getElementById('recogErrorMsg').textContent = e.message;
    }
}

// ===================== Dashboard =====================
async function loadDashboard() {
    try {
        const user = await API.getProfile();
        document.getElementById('dashboardWelcome').textContent = `欢迎回来，${user.username}`;

        const statsData = await API.getMyStats();
        const stats = statsData.stats;
        document.getElementById('statToday').textContent = stats.today;
        document.getElementById('statWeek').textContent = stats.week;
        document.getElementById('statMonth').textContent = stats.month;
        document.getElementById('statTotal').textContent = stats.total;

        // Chart
        renderChart(statsData.daily);

        // Records
        await loadMyRecords();
    } catch (e) {
        showToast('加载数据失败: ' + e.message, 'error');
    }
}

async function loadMyRecords(page = 1) {
    try {
        state.recordsPage = page;
        const data = await API.getMyRecords(page);
        const tbody = document.getElementById('recordsBody');

        if (data.records.length === 0) {
            tbody.innerHTML = '<tr><td colspan="2" class="text-center text-muted">暂无记录</td></tr>';
            document.getElementById('recordsPagination').innerHTML = '';
            return;
        }

        tbody.innerHTML = data.records.map(r => `
            <tr>
                <td>${r.recognized_at}</td>
                <td>${r.confidence < 50 ? '高' : r.confidence < 70 ? '中' : '低'}</td>
            </tr>
        `).join('');

        // Pagination
        renderPagination('recordsPagination', data.page, data.pages, (p) => loadMyRecords(p));
    } catch (e) {
        showToast('加载记录失败', 'error');
    }
}

function renderChart(dailyData) {
    const ctx = document.getElementById('statsChart').getContext('2d');

    if (state.chart) {
        state.chart.destroy();
    }

    const labels = dailyData.map(d => d.day.slice(5));
    const counts = dailyData.map(d => d.count);

    state.chart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: '识别次数',
                data: counts,
                borderColor: '#4f46e5',
                backgroundColor: 'rgba(79, 70, 229, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 3,
                pointBackgroundColor: '#4f46e5'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { stepSize: 1 }
                }
            }
        }
    });
}

// ===================== Admin =====================
async function loadAdmin() {
    if (state.recogStream) stopRecognitionCamera();
    switchAdminTab('users');
    loadAdminStats();
}

function switchAdminTab(tabName, btn) {
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.getElementById(`admin-${tabName}`).classList.add('active');
    if (btn) btn.classList.add('active');

    switch (tabName) {
        case 'users': adminLoadUsers(); break;
        case 'records': adminLoadRecords(); break;
        case 'stats': break;
    }
}

async function adminLoadUsers() {
    try {
        const data = await API.getUsers();
        const tbody = document.getElementById('adminUsersBody');
        document.getElementById('userCount').textContent = data.users.length;

        tbody.innerHTML = data.users
            .filter(u => u.role !== 'admin')
            .map(u => `
            <tr>
                <td>${u.id}</td>
                <td><strong>${u.username}</strong></td>
                <td>${u.student_id || '-'}</td>
                <td><span class="badge badge-user">${u.role}</span></td>
                <td>${u.created_at}</td>
                <td>${u.is_active ? '<span class="text-success">正常</span>' : '<span class="text-danger">禁用</span>'}</td>
                <td>
                    <button class="btn btn-sm btn-outline" onclick="adminToggleUser(${u.id})">
                        ${u.is_active ? '禁用' : '启用'}
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="adminDeleteUser(${u.id})">删除</button>
                </td>
            </tr>
        `).join('');
    } catch (e) {
        document.getElementById('adminUsersBody').innerHTML =
            `<tr><td colspan="7" class="text-center text-muted">加载失败: ${e.message}</td></tr>`;
    }
}

async function adminToggleUser(id) {
    if (!confirm('确定要更改该用户状态吗？')) return;
    try {
        await API.toggleUser(id);
        showToast('状态已更新', 'success');
        adminLoadUsers();
    } catch (e) {
        showToast(e.message, 'error');
    }
}

async function adminDeleteUser(id) {
    if (!confirm('确定要删除该用户吗？此操作不可恢复！')) return;
    try {
        await API.deleteUser(id);
        showToast('用户已删除', 'success');
        adminLoadUsers();
    } catch (e) {
        showToast(e.message, 'error');
    }
}

async function adminLoadRecords(page = 1) {
    try {
        state.adminRecordsPage = page;
        const startDate = document.getElementById('filterStartDate').value;
        const endDate = document.getElementById('filterEndDate').value;

        const params = { page, per_page: 30 };
        if (startDate) params.start_date = startDate;
        if (endDate) params.end_date = endDate;

        const data = await API.getAdminRecords(params);
        const tbody = document.getElementById('adminRecordsBody');

        if (data.records.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">暂无记录</td></tr>';
            document.getElementById('adminRecordsPagination').innerHTML = '';
            return;
        }

        tbody.innerHTML = data.records.map(r => `
            <tr>
                <td>${r.username}</td>
                <td>${r.student_id}</td>
                <td>${r.recognized_at}</td>
                <td>${r.confidence < 50 ? '高' : r.confidence < 70 ? '中' : '低'}</td>
            </tr>
        `).join('');

        renderPagination('adminRecordsPagination', data.page, data.pages, (p) => adminLoadRecords(p));
    } catch (e) {
        document.getElementById('adminRecordsBody').innerHTML =
            `<tr><td colspan="4" class="text-center text-muted">加载失败: ${e.message}</td></tr>`;
    }
}

async function loadAdminStats() {
    try {
        const data = await API.getAdminStats();
        document.getElementById('adminStatToday').textContent = data.stats.today;
        document.getElementById('adminStatWeek').textContent = data.stats.week;
        document.getElementById('adminStatMonth').textContent = data.stats.month;
        document.getElementById('adminStatTotal').textContent = data.stats.total;

        // Admin chart
        renderAdminChart(data.daily);

        // User summary
        const summaryData = await API.getAdminSummary();
        const tbody = document.getElementById('adminSummaryBody');
        if (summaryData.summary.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted">暂无用户数据</td></tr>';
            return;
        }
        tbody.innerHTML = summaryData.summary.map(u => `
            <tr>
                <td>${u.username}</td>
                <td>${u.student_id || '-'}</td>
                <td><strong>${u.today_count || 0}</strong></td>
                <td>${u.week_count || 0}</td>
                <td>${u.month_count || 0}</td>
                <td><strong>${u.total_recognitions || 0}</strong></td>
                <td>${u.last_recognition || '从未'}</td>
            </tr>
        `).join('');
    } catch (e) {
        showToast('加载统计数据失败', 'error');
    }
}

function renderAdminChart(dailyData) {
    const ctx = document.getElementById('adminChart').getContext('2d');
    if (state.adminChart) state.adminChart.destroy();

    const labels = dailyData.map(d => d.day.slice(5));
    const counts = dailyData.map(d => d.count);

    state.adminChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: '识别次数',
                data: counts,
                backgroundColor: 'rgba(79, 70, 229, 0.6)',
                borderColor: '#4f46e5',
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { beginAtZero: true, ticks: { stepSize: 1 } }
            }
        }
    });
}

// ===================== Pagination =====================
function renderPagination(containerId, currentPage, totalPages, onClick) {
    const container = document.getElementById(containerId);
    if (totalPages <= 1) {
        container.innerHTML = '';
        return;
    }

    let html = '';
    const maxVisible = 5;
    let start = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let end = Math.min(totalPages, start + maxVisible - 1);
    if (end - start < maxVisible - 1) start = Math.max(1, end - maxVisible + 1);

    if (currentPage > 1) {
        html += `<button class="page-btn" onclick="(${onClick.toString()})(${currentPage - 1})">上一页</button>`;
    }
    for (let i = start; i <= end; i++) {
        html += `<button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="(${onClick.toString()})(${i})">${i}</button>`;
    }
    if (currentPage < totalPages) {
        html += `<button class="page-btn" onclick="(${onClick.toString()})(${currentPage + 1})">下一页</button>`;
    }
    container.innerHTML = html;
}

// ===================== Toast =====================
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        toast.style.transition = 'all 0.3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ===================== Init =====================
document.addEventListener('DOMContentLoaded', async () => {
    const user = await checkAuthState();
    // Show home by default
    showView('home');
});
