const API_BASE = "http://localhost:8000";
let jwtToken = null;
let eventSource = null;
let documentsQueue = [];

// DOM Elements
const authOverlay = document.getElementById('auth-overlay');
const appDashboard = document.getElementById('app-dashboard');
const loginForm = document.getElementById('login-form');
const loginBtn = document.getElementById('login-btn');
const logoutBtn = document.getElementById('logout-btn');
const loginError = document.getElementById('login-error');

const fileInput = document.getElementById('file-input');
const dropZone = document.getElementById('drop-zone');
const browseBtn = document.getElementById('browse-btn');

const queueList = document.getElementById('queue-list');
const refreshQueueBtn = document.getElementById('refresh-queue-btn');
const sseStatus = document.getElementById('sse-status');

const welcomeState = document.getElementById('welcome-state');
const analysisState = document.getElementById('analysis-state');
const processingOverlay = document.getElementById('processing-overlay');
const resultsContent = document.getElementById('results-content');
const deleteDocBtn = document.getElementById('delete-doc-btn');
const liveStatusText = document.getElementById('live-processing-status');

const V = {
    filename: document.getElementById('view-filename'),
    size: document.getElementById('view-size'),
    date: document.getElementById('view-date'),
    status: document.getElementById('view-status'),
    summary: document.getElementById('result-summary'),
    sentiment: document.getElementById('result-sentiment'),
    topics: document.getElementById('result-topics'),
    actions: document.getElementById('result-actions'),
    rawText: document.getElementById('result-raw-text')
};

let currentViewingDocId = null;

// Initialization
document.addEventListener('DOMContentLoaded', () => {
    // Check if user is already logged in
    const storedToken = localStorage.getItem('docintel_token');
    if (storedToken) {
        jwtToken = storedToken;
        showDashboard();
    }
});

// Utilities
function showToast(message, type = 'success') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;
    setTimeout(() => { toast.className = 'toast'; }, 3000);
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024, sizes = ['Bytes', 'KB', 'MB', 'GB'], i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function formatDate(dateStr) {
    const d = new Date(dateStr);
    return new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: 'numeric', month: 'short', day: 'numeric'}).format(d);
}

// Authentication
loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const u = document.getElementById('username').value;
    const p = document.getElementById('password').value;
    
    loginBtn.textContent = 'Authenticating...';
    loginBtn.disabled = true;

    try {
        const res = await fetch(`${API_BASE}/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: u, password: p })
        });
        
        if (!res.ok) throw new Error("Invalid credentials");
        
        const data = await res.json();
        jwtToken = data.access_token;
        localStorage.setItem('docintel_token', jwtToken);
        showDashboard();
    } catch (err) {
        loginError.textContent = err.message;
    } finally {
        loginBtn.textContent = 'Authenticate';
        loginBtn.disabled = false;
    }
});

logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('docintel_token');
    jwtToken = null;
    if (eventSource) eventSource.close();
    authOverlay.style.display = 'flex';
    appDashboard.style.display = 'none';
});

async function showDashboard() {
    authOverlay.style.display = 'none';
    appDashboard.style.display = 'block';
    await fetchQueue();
    connectSSE();
}

// File Upload Handling
browseBtn.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files.length) uploadFiles(e.dataTransfer.files);
});
fileInput.addEventListener('change', () => {
    if (fileInput.files.length) uploadFiles(fileInput.files);
});

async function uploadFiles(files) {
    const formData = new FormData();
    for (let f of files) { formData.append('files', f); }
    
    browseBtn.textContent = 'Uploading...'; browseBtn.disabled = true;
    
    try {
        const res = await fetch(`${API_BASE}/documents/upload`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${jwtToken}` },
            body: formData
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Upload failed");
        
        showToast(data.message);
        
        // Add new documents to top of UI queue list
        if (data.documents) {
            documentsQueue = [...data.documents, ...documentsQueue];
            renderQueue();
            // Auto open the first one
            viewDocument(data.documents[0].id);
        } else {
            fetchQueue(); // Fallback if old API format
        }
        
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        browseBtn.textContent = 'Browse Files'; browseBtn.disabled = false;
        fileInput.value = '';
    }
}

// Queue Management
refreshQueueBtn.addEventListener('click', fetchQueue);

async function fetchQueue() {
    refreshQueueBtn.style.opacity = '0.5';
    try {
        const res = await fetch(`${API_BASE}/documents`, {
            headers: { 'Authorization': `Bearer ${jwtToken}` }
        });
        if (res.status === 401) { logoutBtn.click(); return; }
        documentsQueue = await res.json();
        renderQueue();
    } catch (err) {
        showToast("Error fetching queue", "error");
    } finally {
        refreshQueueBtn.style.opacity = '1';
    }
}

function renderQueue() {
    queueList.innerHTML = '';
    if (documentsQueue.length === 0) {
        queueList.innerHTML = '<li style="text-align: center; color: var(--text-tertiary); padding: 2rem 0;">No documents in queue</li>';
        return;
    }
    
    documentsQueue.forEach(doc => {
        const li = document.createElement('li');
        li.className = `doc-item ${currentViewingDocId === doc.id ? 'active' : ''}`;
        li.id = `queue-item-${doc.id}`;
        li.onclick = () => viewDocument(doc.id);
        
        li.innerHTML = `
            <div class="doc-info-row">
                <span class="doc-name" title="${doc.filename}">${doc.filename}</span>
                <span class="status-badge ${doc.status}" id="badge-${doc.id}">${doc.status}</span>
            </div>
            <div class="doc-meta">
                <span>${doc.file_type.toUpperCase()} • ${formatBytes(doc.file_size)}</span>
                <span>${formatDate(doc.created_at)}</span>
            </div>
        `;
        queueList.appendChild(li);
    });
}

// SSE Connection
function connectSSE() {
    if (eventSource) eventSource.close();
    
    // We pass the token via query param (which our endpoint now explicitly parses)
    eventSource = new EventSource(`${API_BASE}/documents/stream?token=${jwtToken}`);
    
    eventSource.onopen = () => {
        sseStatus.innerHTML = '<span class="pulse-dot green"></span> Live Sync Active';
    };
    
    eventSource.onmessage = (e) => {
        const data = JSON.parse(e.data);
        console.log("SSE Received:", data);
        
        // 1. Update the item in the sidebar queue
        const docIndex = documentsQueue.findIndex(d => d.id === data.document_id);
        if (docIndex !== -1) {
            documentsQueue[docIndex].status = data.status;
            // Optimistic update of the badge
            const badge = document.getElementById(`badge-${data.document_id}`);
            if (badge) {
                badge.className = `status-badge ${data.status}`;
                badge.textContent = data.status;
            }
        }
        
        // 2. If we are currently viewing this document, update the main panel LIVE
        if (currentViewingDocId === data.document_id) {
            V.status.className = `status-badge ${data.status}`;
            V.status.textContent = data.status;
            
            if (data.status === 'analyzing') {
                liveStatusText.textContent = 'AI Neural Network Analyzing Document...';
            } else if (data.status === 'completed' || data.status === 'failed') {
                // Fetch the complete new row details!
                viewDocument(currentViewingDocId);
            }
        }
    };
    
    eventSource.onerror = (err) => {
        console.error("SSE Error", err);
        sseStatus.innerHTML = '<span class="pulse-dot red"></span> Connection Lost';
        eventSource.close();
        // Try reconnecting after 5 seconds
        setTimeout(connectSSE, 5000);
    };
}

// Analytics Viewing
async function viewDocument(id) {
    currentViewingDocId = id;
    
    // Update active state in sidebar
    document.querySelectorAll('.doc-item').forEach(el => el.classList.remove('active'));
    const item = document.getElementById(`queue-item-${id}`);
    if (item) item.classList.add('active');
    
    welcomeState.style.display = 'none';
    analysisState.style.display = 'flex';
    resultsContent.style.display = 'none';
    processingOverlay.classList.add('active');
    
    try {
        const res = await fetch(`${API_BASE}/documents/${id}`, {
            headers: { 'Authorization': `Bearer ${jwtToken}` }
        });
        const doc = await res.json();
        
        // Update Header
        V.filename.textContent = doc.filename;
        V.size.textContent = formatBytes(doc.file_size);
        V.date.textContent = formatDate(doc.created_at);
        V.status.className = `status-badge ${doc.status}`;
        V.status.textContent = doc.status;
        
        // Handle UI Pipeline State
        if (doc.status === 'pending' || doc.status === 'processing') {
            liveStatusText.textContent = 'Extracting Text and Metadata from File...';
            return; // Wait for SSE event to refresh
        } else if (doc.status === 'analyzing') {
            liveStatusText.textContent = 'AI Neural Network Analyzing Text...';
            return; // Wait for SSE event to refresh
        }
        
        // Document has finished! (Either success or failed)
        processingOverlay.classList.remove('active');
        resultsContent.style.display = 'block';
        
        if (doc.status === 'failed') {
            V.summary.innerHTML = `<span style="color:var(--status-error)"><b>Error:</b> ${doc.error_message || "Unknown error occurred"}</span>`;
            V.sentiment.textContent = 'N/A';
            V.topics.innerHTML = '';
            V.actions.innerHTML = '';
            V.rawText.textContent = '';
            return;
        }
        
        // Setup Analysis Insights
        const ar = doc.analysis_result || {};
        V.summary.textContent = ar.summary || "No summary generated.";
        
        V.sentiment.textContent = ar.sentiment || "Neutral";
        // Dynamic sentiment coloring
        const sentLower = (ar.sentiment || "").toLowerCase();
        if(sentLower.includes('positive')) V.sentiment.style.color = 'var(--status-success)';
        else if(sentLower.includes('negative')) V.sentiment.style.color = 'var(--status-error)';
        else V.sentiment.style.color = 'var(--text-primary)';
        
        // Setup Topics
        V.topics.innerHTML = '';
        (ar.key_topics || []).forEach(t => {
            const li = document.createElement('li'); li.textContent = t;
            V.topics.appendChild(li);
        });
        
        // Setup Actions
        V.actions.innerHTML = '';
        if (ar.actionable_items && ar.actionable_items.length > 0) {
            ar.actionable_items.forEach(a => {
                const li = document.createElement('li'); li.innerHTML = `<strong>Action Required:</strong> ${a}`;
                V.actions.appendChild(li);
            });
        } else {
            V.actions.innerHTML = '<li style="list-style: none;">No actionable items identified in this document.</li>';
        }
        
        // Setup Raw Extracted Text
        V.rawText.textContent = doc.extracted_text || "No text could be extracted.";

    } catch (err) {
        showToast("Error loading document details", "error");
        welcomeState.style.display = 'flex';
        analysisState.style.display = 'none';
        currentViewingDocId = null;
    }
}

// Delete Document
deleteDocBtn.addEventListener('click', async () => {
    if(!currentViewingDocId) return;
    if(!confirm("Are you sure you want to permanently delete this document and its AI analysis?")) return;
    
    try {
        const res = await fetch(`${API_BASE}/documents/${currentViewingDocId}`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${jwtToken}` }
        });
        if(!res.ok) throw new Error("Delete failed");
        
        showToast("Document deleted successfully");
        currentViewingDocId = null;
        welcomeState.style.display = 'flex';
        analysisState.style.display = 'none';
        
        fetchQueue();
    } catch(err) {
        showToast(err.message, "error");
    }
});
