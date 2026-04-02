// MiMo Voice - 前端交互脚本

// 全局变量
let currentAudioId = null;
let stylesCache = [];
let currentSpeed = '正常';
let currentVoice = 'mimo_default';
let previewAudio = null;

// API Key 管理
const API_KEY_STORAGE = 'mimo_api_key';
const API_KEY_EXPIRY = 'mimo_api_key_expiry';
const EXPIRY_DAYS = 7;

// 获取缓存的 API Key（检查有效期）
function getCachedApiKey() {
    const apiKey = localStorage.getItem(API_KEY_STORAGE);
    const expiry = localStorage.getItem(API_KEY_EXPIRY);

    if (!apiKey) return null;

    // 检查是否过期
    if (expiry && new Date(expiry) < new Date()) {
        clearApiKey();
        return null;
    }

    return apiKey;
}

// 缓存 API Key
function cacheApiKey(apiKey) {
    localStorage.setItem(API_KEY_STORAGE, apiKey);
    const expiryDate = new Date();
    expiryDate.setDate(expiryDate.getDate() + EXPIRY_DAYS);
    localStorage.setItem(API_KEY_EXPIRY, expiryDate.toISOString());
}

// 清除缓存
function clearApiKey() {
    localStorage.removeItem(API_KEY_STORAGE);
    localStorage.removeItem(API_KEY_EXPIRY);
}

// 验证 API Key
async function verifyApiKey(apiKey) {
    const response = await apiRequest('/api/auth/verify', {
        method: 'POST',
        body: JSON.stringify({ api_key: apiKey })
    });
    return response;
}

// 显示设置模态框
function showSettingsModal() {
    document.getElementById('settings-modal').style.display = 'flex';
    document.getElementById('api-key-input').value = '';
    document.getElementById('api-key-status').textContent = '';
    document.getElementById('api-key-status').className = 'api-key-status';
}

// 关闭设置模态框
function closeSettingsModal() {
    document.getElementById('settings-modal').style.display = 'none';
}

// 点击模态框背景关闭
function handleSettingsModalClick(event) {
    if (event.target.id === 'settings-modal') {
        closeSettingsModal();
    }
}

// 检查并获取 API Key，无则提示
function requireApiKey() {
    const apiKey = getCachedApiKey();
    if (!apiKey) {
        showSettingsModal();
        showToast('请先配置 API Key');
        return null;
    }
    return apiKey;
}

// 设置按钮加载状态
function setButtonLoading(btn, isLoading) {
    btn.disabled = isLoading;
    btn.querySelector('.btn-text').style.display = isLoading ? 'none' : 'inline';
    btn.querySelector('.btn-loading').style.display = isLoading ? 'inline' : 'none';
}

// 验证并保存 API Key
async function verifyAndSaveApiKey() {
    const input = document.getElementById('api-key-input');
    const statusEl = document.getElementById('api-key-status');
    const btn = document.getElementById('verify-btn');

    const apiKey = input.value.trim();
    if (!apiKey) {
        statusEl.textContent = '请输入 API Key';
        statusEl.className = 'api-key-status error';
        return;
    }

    // 显示加载状态
    setButtonLoading(btn, true);
    statusEl.textContent = '验证中...';
    statusEl.className = 'api-key-status';

    try {
        const result = await verifyApiKey(apiKey);

        if (result.valid) {
            cacheApiKey(apiKey);
            statusEl.textContent = '✓ ' + result.message;
            statusEl.className = 'api-key-status success';

            // 延迟关闭模态框
            setTimeout(() => {
                closeSettingsModal();
            }, 800);
        } else {
            statusEl.textContent = '✗ ' + result.message;
            statusEl.className = 'api-key-status error';
        }
    } catch (error) {
        statusEl.textContent = '验证失败: ' + error.message;
        statusEl.className = 'api-key-status error';
    } finally {
        setButtonLoading(btn, false);
    }
}

// 工具函数
function showToast(message, duration = 3000) {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.classList.add('show');
    setTimeout(() => {
        toast.classList.remove('show');
    }, duration);
}

function formatDateTime(dateStr) {
    const date = new Date(dateStr);
    return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

// API 请求封装
async function apiRequest(url, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json'
        }
    };
    const response = await fetch(url, { ...defaultOptions, ...options });
    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: '请求失败' }));
        throw new Error(error.detail || '请求失败');
    }
    return response.json();
}

// 加载风格列表
async function loadStyles() {
    try {
        const styles = await apiRequest('/api/tts/styles');
        stylesCache = styles;

        // 更新选择框
        const styleSelect = document.getElementById('style-select');
        const batchStyleSelect = document.getElementById('batch-style');

        if (styleSelect) {
            styleSelect.innerHTML = styles.map(s =>
                `<option value="${s.name}">${s.name} - ${s.description}</option>`
            ).join('');
        }

        if (batchStyleSelect) {
            batchStyleSelect.innerHTML = styles.map(s =>
                `<option value="${s.name}">${s.name}</option>`
            ).join('');
        }

        // 更新风格预览网格
        const styleGrid = document.getElementById('style-grid');
        if (styleGrid) {
            styleGrid.innerHTML = styles.map(s => `
                <div class="style-card" onclick="handleStyleClick('${s.name}')" data-style="${s.name}">
                    <span class="play-indicator">🔊</span>
                    <div class="style-name">${s.name}</div>
                    <div class="style-desc">${s.description}</div>
                </div>
            `).join('');
        }
    } catch (error) {
        console.error('加载风格列表失败:', error);
        showToast('加载风格列表失败');
    }
}

// 处理风格卡片点击
async function handleStyleClick(styleName) {
    // 更新选中状态
    selectStyle(styleName);

    // 播放预览
    await playStylePreview(styleName);
}

// 选择风格
function selectStyle(styleName) {
    const styleSelect = document.getElementById('style-select');
    if (styleSelect) {
        styleSelect.value = styleName;
    }

    // 更新卡片选中状态
    document.querySelectorAll('.style-card').forEach(card => {
        card.classList.toggle('selected', card.dataset.style === styleName);
    });
}

// 播放风格预览
async function playStylePreview(styleName) {
    const card = document.querySelector(`.style-card[data-style="${styleName}"]`);

    // 停止之前的预览
    if (previewAudio) {
        previewAudio.pause();
        previewAudio = null;
    }

    // 移除其他卡片的播放状态
    document.querySelectorAll('.style-card.playing').forEach(c => {
        c.classList.remove('playing', 'loading');
    });

    if (card) {
        card.classList.add('loading');
    }

    try {
        const result = await apiRequest(`/api/tts/preview/${encodeURIComponent(styleName)}`, {
            method: 'POST'
        });

        // 创建音频并播放
        previewAudio = new Audio(result.audio_url);

        previewAudio.oncanplaythrough = () => {
            if (card) {
                card.classList.remove('loading');
                card.classList.add('playing');
            }
            previewAudio.play();
        };

        previewAudio.onended = () => {
            if (card) {
                card.classList.remove('playing');
            }
        };

        previewAudio.onerror = () => {
            if (card) {
                card.classList.remove('loading', 'playing');
            }
            showToast('预览加载失败');
        };

    } catch (error) {
        if (card) {
            card.classList.remove('loading', 'playing');
        }
        showToast(`预览失败: ${error.message}`);
    }
}

// 语速选择
function initSpeedButtons() {
    const buttons = document.querySelectorAll('.speed-btn');
    buttons.forEach(btn => {
        btn.addEventListener('click', () => {
            buttons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentSpeed = btn.dataset.speed;
        });
    });
}

// 音色选择
function initVoiceButtons() {
    const buttons = document.querySelectorAll('.voice-btn');
    buttons.forEach(btn => {
        btn.addEventListener('click', () => {
            buttons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentVoice = btn.dataset.voice;
        });
    });
}

// 文字转语音
async function convertText() {
    const textInput = document.getElementById('text-input');
    const styleSelect = document.getElementById('style-select');
    const convertBtn = document.getElementById('convert-btn');
    const resultPanel = document.getElementById('result-panel');

    const text = textInput.value.trim();
    if (!text) {
        showToast('请输入要转换的文字');
        return;
    }

    // 检查 API Key
    const apiKey = requireApiKey();
    if (!apiKey) return;

    // 显示加载状态
    setButtonLoading(convertBtn, true);

    try {
        const result = await apiRequest('/api/tts', {
            method: 'POST',
            body: JSON.stringify({
                text: text,
                style: styleSelect.value,
                speed: currentSpeed,
                voice: currentVoice,
                api_key: apiKey
            })
        });

        currentAudioId = result.id;

        // 显示结果
        const audioPlayer = document.getElementById('audio-player');
        audioPlayer.src = result.audio_url;
        resultPanel.style.display = 'block';
        audioPlayer.play();

        showToast('语音生成成功');

    } catch (error) {
        showToast(`生成失败: ${error.message}`);
    } finally {
        setButtonLoading(convertBtn, false);
    }
}

// 下载音频
function downloadAudio() {
    if (currentAudioId) {
        window.open(`/download/${currentAudioId}`, '_blank');
    }
}

// 查看历史
function addToHistory() {
    window.location.href = '/history';
}

// 批量转换模态框
function showBatchModal() {
    document.getElementById('batch-modal').style.display = 'flex';
}

function closeBatchModal() {
    document.getElementById('batch-modal').style.display = 'none';
}

// 批量转换
async function startBatchConvert() {
    const batchInput = document.getElementById('batch-input');
    const batchStyle = document.getElementById('batch-style');
    const batchVoice = document.getElementById('batch-voice');

    const lines = batchInput.value.split('\n').filter(line => line.trim());
    if (lines.length === 0) {
        showToast('请输入要转换的文本');
        return;
    }

    // 检查 API Key
    const apiKey = requireApiKey();
    if (!apiKey) return;

    try {
        const items = lines.map(line => ({
            text: line.trim(),
            style: batchStyle.value,
            speed: currentSpeed,
            voice: batchVoice.value,
            api_key: apiKey
        }));

        const result = await apiRequest('/api/tts/batch', {
            method: 'POST',
            body: JSON.stringify({ items })
        });

        const successCount = result.results.filter(r => r.success).length;
        showToast(`批量转换完成: ${successCount}/${lines.length} 成功`);

        closeBatchModal();
        batchInput.value = '';

    } catch (error) {
        showToast(`批量转换失败: ${error.message}`);
    }
}

// 初始化
document.addEventListener('DOMContentLoaded', async () => {
    // 初始化语速按钮
    initSpeedButtons();

    // 初始化音色按钮
    initVoiceButtons();

    // 字符计数
    const textInput = document.getElementById('text-input');
    const charCount = document.getElementById('char-count');

    if (textInput && charCount) {
        textInput.addEventListener('input', () => {
            charCount.textContent = textInput.value.length;
        });
    }

    // 加载风格列表
    await loadStyles();

    // 检查 API Key
    const apiKey = getCachedApiKey();
    if (!apiKey) {
        showSettingsModal();
    }
});

// 历史记录页面功能
let historyOffset = 0;
let favoriteOnly = false;

async function loadHistory(append = false) {
    const historyList = document.getElementById('history-list');
    if (!historyList) return;

    if (!append) {
        historyList.innerHTML = '<div class="loading">加载中...</div>';
        historyOffset = 0;
    }

    try {
        const url = `/api/history?skip=${historyOffset}&limit=20&favorite_only=${favoriteOnly}`;
        const records = await apiRequest(url);

        if (!append) {
            historyList.innerHTML = '';
        }

        if (records.length === 0) {
            if (!append) {
                historyList.innerHTML = '<div class="loading">暂无记录</div>';
            }
            document.querySelector('.load-more').style.display = 'none';
            return;
        }

        records.forEach(record => {
            const item = document.createElement('div');
            item.className = 'history-item';
            item.innerHTML = `
                <div class="history-item-content">
                    <div class="history-text">${escapeHtml(record.text)}</div>
                    <div class="history-meta">
                        <span>风格: ${record.style}</span>
                        <span>${formatDateTime(record.created_at)}</span>
                    </div>
                </div>
                <div class="history-actions">
                    <span class="favorite-btn ${record.is_favorite ? 'active' : ''}"
                          onclick="toggleFavorite(${record.id}, this)">★</span>
                    <button class="btn btn-small" onclick="playAudio(${record.id})">播放</button>
                    <button class="btn btn-small btn-outline" onclick="deleteRecord(${record.id}, this)">删除</button>
                </div>
            `;
            historyList.appendChild(item);
        });

        historyOffset += records.length;
        document.querySelector('.load-more').style.display = records.length >= 20 ? 'block' : 'none';

    } catch (error) {
        historyList.innerHTML = `<div class="loading">加载失败: ${error.message}</div>`;
    }
}

function filterHistory(favorite) {
    favoriteOnly = favorite;
    loadHistory();
}

function loadMore() {
    loadHistory(true);
}

async function toggleFavorite(id, element) {
    try {
        const result = await apiRequest(`/api/history/${id}/favorite`, {
            method: 'PUT'
        });
        element.classList.toggle('active', result.is_favorite);
    } catch (error) {
        showToast('操作失败');
    }
}

async function deleteRecord(id, element) {
    if (!confirm('确定要删除这条记录吗？')) return;

    try {
        await apiRequest(`/api/history/${id}`, {
            method: 'DELETE'
        });
        element.closest('.history-item').remove();
        showToast('删除成功');
    } catch (error) {
        showToast('删除失败');
    }
}

function playAudio(id) {
    const audio = new Audio(`/download/${id}`);
    audio.play();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
