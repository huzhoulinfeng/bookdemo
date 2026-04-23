// toAuto Frontend Application

const API_BASE = '/api';

// State
let resources = [];
let currentMessage = null;
let isStreaming = false;

// DOM Elements
const resourceList = document.getElementById('resourceList');
const messagesContainer = document.getElementById('messages');
const welcomeScreen = document.getElementById('welcomeScreen');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const chatContainer = document.getElementById('chatContainer');
const addResourceModal = document.getElementById('addResourceModal');
const addResourceBtn = document.getElementById('addResourceBtn');
const modalClose = document.getElementById('modalClose');
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const uploadProgress = document.getElementById('uploadProgress');
const progressFill = document.getElementById('progressFill');
const uploadStatus = document.getElementById('uploadStatus');
const urlInput = document.getElementById('urlInput');
const addUrlBtn = document.getElementById('addUrlBtn');
const statusText = document.getElementById('statusText');
const toastContainer = document.getElementById('toastContainer');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadResources();
    setupEventListeners();
});

// Event Listeners
function setupEventListeners() {
    // Send message
    sendBtn.addEventListener('click', sendMessage);
    messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    messageInput.addEventListener('input', autoResize);

    // Modal
    addResourceBtn.addEventListener('click', () => openModal());
    modalClose.addEventListener('click', () => closeModal());
    document.querySelector('.modal-backdrop').addEventListener('click', () => closeModal());

    // Tabs
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    // File upload
    fileInput.addEventListener('change', handleFileSelect);
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragover');
    });
    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('dragover');
    });
    uploadZone.addEventListener('drop', handleFileDrop);

    // URL
    addUrlBtn.addEventListener('click', addUrlResource);

    // Quick actions
    document.querySelectorAll('.quick-action').forEach(btn => {
        btn.addEventListener('click', () => {
            const action = btn.dataset.action;
            let prompt = '';
            switch (action) {
                case 'explain':
                    prompt = '请解释这个概念：';
                    break;
                case 'summarize':
                    prompt = '请总结以下内容的要点：';
                    break;
                case 'analyze':
                    prompt = '请分析以下内容的优缺点：';
                    break;
            }
            messageInput.value = prompt;
            messageInput.focus();
            updateSendButton();
        });
    });
}

// API Functions
async function loadResources() {
    try {
        const res = await fetch(`${API_BASE}/resources`);
        const data = await res.json();
        resources = data.resources || [];
        renderResources();
        updateStatus();
    } catch (error) {
        console.error('Failed to load resources:', error);
        showToast('加载资源失败', 'error');
    }
}

async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    uploadProgress.style.display = 'block';
    uploadZone.style.display = 'none';
    uploadStatus.textContent = '上传中...';
    progressFill.style.width = '30%';

    try {
        const res = await fetch(`${API_BASE}/resources`, {
            method: 'POST',
            body: formData
        });

        if (!res.ok) {
            const error = await res.json();
            throw new Error(error.error?.message || '上传失败');
        }

        progressFill.style.width = '70%';
        uploadStatus.textContent = '处理中...';

        const resource = await res.json();
        await waitForResourceReady(resource.id);
        progressFill.style.width = '100%';
        uploadStatus.textContent = '完成！';

        showToast('文件上传成功', 'success');
        loadResources();
        closeModal();
    } catch (error) {
        showToast(error.message, 'error');
        resetUploadZone();
    }
}

async function waitForResourceReady(resourceId, maxAttempts = 60) {
    for (let i = 0; i < maxAttempts; i++) {
        await sleep(1000);
        const res = await fetch(`${API_BASE}/resources`);
        const data = await res.json();
        const resource = data.resources?.find(r => r.id === resourceId);

        if (resource && resource.status === 'ready') {
            return;
        }
        if (resource && resource.status === 'error') {
            throw new Error('文件处理失败');
        }
    }
    throw new Error('处理超时');
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function addUrlResource() {
    const url = urlInput.value.trim();
    if (!url) {
        showToast('请输入URL', 'error');
        return;
    }

    addUrlBtn.disabled = true;
    addUrlBtn.textContent = '抓取中...';

    try {
        const res = await fetch(`${API_BASE}/resources/url`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url })
        });

        if (!res.ok) {
            const error = await res.json();
            throw new Error(error.error?.message || '添加失败');
        }

        const resource = await res.json();
        showToast('正在抓取网页内容...', 'success');
        await waitForResourceReady(resource.id);

        showToast('URL添加成功', 'success');
        loadResources();
        closeModal();
        urlInput.value = '';
    } catch (error) {
        showToast(error.message, 'error');
    } finally {
        addUrlBtn.disabled = false;
        addUrlBtn.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10"></circle>
                <line x1="2" y1="12" x2="22" y2="12"></line>
                <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path>
            </svg>
            抓取内容
        `;
    }
}

async function toggleResource(resourceId) {
    const resource = resources.find(r => r.id === resourceId);
    if (!resource) return;

    if (resource.status !== 'ready') {
        showToast('资源尚未处理完成', 'error');
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/resources/${resourceId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ checked: !resource.checked })
        });

        if (!res.ok) throw new Error('更新失败');

        resource.checked = !resource.checked;
        renderResources();
    } catch (error) {
        showToast('更新失败', 'error');
    }
}

async function deleteResource(resourceId) {
    if (!confirm('确定要删除这个资源吗？')) return;

    try {
        const res = await fetch(`${API_BASE}/resources/${resourceId}`, {
            method: 'DELETE'
        });

        if (!res.ok) throw new Error('删除失败');

        resources = resources.filter(r => r.id !== resourceId);
        renderResources();
        showToast('资源已删除', 'success');
    } catch (error) {
        showToast('删除失败', 'error');
    }
}

async function sendMessage() {
    const message = messageInput.value.trim();
    if (!message || isStreaming) return;

    isStreaming = true;
    sendBtn.disabled = true;

    // Hide welcome screen
    welcomeScreen.style.display = 'none';
    messagesContainer.style.display = 'flex';

    // Add user message
    const userMsgEl = createMessageElement('user', message);
    messagesContainer.appendChild(userMsgEl);
    scrollToBottom();

    // Add AI message placeholder
    const aiMsgEl = createMessageElement('ai', '');
    messagesContainer.appendChild(aiMsgEl);
    const bubbleEl = aiMsgEl.querySelector('.message-bubble');

    // Show typing indicator
    const typingEl = document.createElement('div');
    typingEl.className = 'typing-indicator';
    typingEl.innerHTML = '<span></span><span></span><span></span>';
    bubbleEl.appendChild(typingEl);
    scrollToBottom();

    // Get checked resources
    const checkedResources = resources.filter(r => r.checked && r.status === 'ready');
    const resourceIds = checkedResources.length > 0 ? checkedResources.map(r => r.id) : null;

    try {
        const response = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message, resource_ids: resourceIds })
        });

        if (!response.ok) throw new Error('发送失败');

        // Handle SSE stream
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullContent = '';
        let sources = [];

        typingEl.remove();

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('event:')) {
                    const eventType = line.replace('event:', '').trim();
                    currentMessage = { type: eventType, data: '' };
                } else if (line.startsWith('data:')) {
                    const data = line.replace('data:', '').trim();
                    if (data) {
                        try {
                            const parsed = JSON.parse(data);
                            if (currentMessage) {
                                if (currentMessage.type === 'message') {
                                    fullContent += parsed.content;
                                    bubbleEl.textContent = fullContent;
                                    scrollToBottom();
                                } else if (currentMessage.type === 'source') {
                                    sources = parsed.sources || [];
                                }
                            }
                        } catch (e) {
                            // Ignore parse errors for incomplete JSON
                        }
                    }
                } else if (line === '' && currentMessage) {
                    currentMessage = null;
                }
            }
        }

        // Add sources if available
        if (sources.length > 0) {
            const sourcesEl = createSourcesElement(sources);
            aiMsgEl.querySelector('.message-content').appendChild(sourcesEl);
        }

    } catch (error) {
        typingEl.remove();
        bubbleEl.textContent = '发送消息失败，请重试';
        showToast('发送失败', 'error');
    } finally {
        isStreaming = false;
        sendBtn.disabled = false;
        messageInput.value = '';
        autoResize();
        scrollToBottom();
    }
}

// UI Functions
function renderResources() {
    if (resources.length === 0) {
        resourceList.innerHTML = `
            <div class="empty-state">
                <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.5">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                    <polyline points="14 2 14 8 20 8"></polyline>
                </svg>
                <p>暂无资源</p>
                <span>添加文档或链接开始</span>
            </div>
        `;
        return;
    }

    resourceList.innerHTML = resources.map(resource => `
        <div class="resource-card ${resource.checked ? 'checked' : ''}" data-id="${resource.id}">
            <div class="resource-card-header">
                <div class="resource-checkbox" onclick="toggleResource('${resource.id}')">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="3">
                        <polyline points="20 6 9 17 4 12"></polyline>
                    </svg>
                </div>
                <div class="resource-icon">
                    ${resource.type === 'url' ? `
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <circle cx="12" cy="12" r="10"></circle>
                            <line x1="2" y1="12" x2="22" y2="12"></line>
                            <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path>
                        </svg>
                    ` : `
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                            <polyline points="14 2 14 8 20 8"></polyline>
                        </svg>
                    `}
                </div>
                <div class="resource-info">
                    <div class="resource-name" title="${escapeHtml(resource.name)}">${escapeHtml(resource.name)}</div>
                    <div class="resource-meta">
                        <span class="resource-status ${resource.status}">
                            ${resource.status === 'ready' ? '✓ 就绪' : resource.status === 'processing' ? '⏳ 处理中' : '✗ 错误'}
                        </span>
                        ${resource.chunk_count > 0 ? `<span>${resource.chunk_count} 块</span>` : ''}
                    </div>
                </div>
                <div class="resource-actions">
                    <button class="btn-icon danger" onclick="event.stopPropagation(); deleteResource('${resource.id}')" title="删除">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="3 6 5 6 21 6"></polyline>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                        </svg>
                    </button>
                </div>
            </div>
        </div>
    `).join('');
}

function createMessageElement(type, content) {
    const div = document.createElement('div');
    div.className = `message ${type}`;
    div.innerHTML = `
        <div class="message-avatar">
            ${type === 'user' ? `
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                    <circle cx="12" cy="7" r="4"></circle>
                </svg>
            ` : `
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"></path>
                    <path d="M2 17l10 5 10-5M2 12l10 5 10-5"></path>
                </svg>
            `}
        </div>
        <div class="message-content">
            <div class="message-bubble">${escapeHtml(content)}</div>
        </div>
    `;
    return div;
}

function createSourcesElement(sources) {
    const div = document.createElement('div');
    div.className = 'message-sources';
    div.innerHTML = `
        <div class="sources-header">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                <polyline points="14 2 14 8 20 8"></polyline>
            </svg>
            参考了 ${sources.length} 个文档片段
        </div>
        ${sources.map(s => `
            <div class="source-item">
                <div class="source-name">${escapeHtml(s.resource_name || 'Unknown')}</div>
                <div class="source-preview">${escapeHtml(s.chunk)}</div>
            </div>
        `).join('')}
    `;
    return div;
}

function openModal() {
    addResourceModal.classList.add('active');
    resetUploadZone();
}

function closeModal() {
    addResourceModal.classList.remove('active');
}

function switchTab(tab) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
    });
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.toggle('active', content.id === `tab-${tab}`);
    });
    resetUploadZone();
}

function resetUploadZone() {
    uploadProgress.style.display = 'none';
    uploadZone.style.display = 'block';
    uploadZone.classList.remove('dragover');
    progressFill.style.width = '0%';
    fileInput.value = '';
}

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        uploadFile(file);
    }
}

function handleFileDrop(e) {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file) {
        uploadFile(file);
    }
}

function autoResize() {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 150) + 'px';
    updateSendButton();
}

function updateSendButton() {
    sendBtn.disabled = !messageInput.value.trim() || isStreaming;
}

function scrollToBottom() {
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function updateStatus() {
    const readyCount = resources.filter(r => r.status === 'ready').length;
    const totalCount = resources.length;

    if (totalCount === 0) {
        statusText.textContent = '就绪';
    } else {
        statusText.textContent = `${readyCount}/${totalCount} 资源就绪`;
    }
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        ${type === 'success' ? `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <polyline points="20 6 9 17 4 12"></polyline>
            </svg>
        ` : type === 'error' ? `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10"></circle>
                <line x1="15" y1="9" x2="9" y2="15"></line>
                <line x1="9" y1="9" x2="15" y2="15"></line>
            </svg>
        ` : `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10"></circle>
                <line x1="12" y1="16" x2="12" y2="12"></line>
                <line x1="12" y1="8" x2="12.01" y2="8"></line>
            </svg>
        `}
        ${escapeHtml(message)}
    `;
    toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
