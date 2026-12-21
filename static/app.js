/* ==========================================================================
   补番计划 — single-page frontend
   ========================================================================== */
(() => {
  'use strict';

  const ROUTES = ['dashboard', 'anime', 'releases', 'subscriptions', 'settings'];
  const ROUTE_TITLES = {
    dashboard: '总览',
    anime: '新番列表',
    releases: '最新资源',
    subscriptions: '我的订阅',
    settings: '设置',
  };
  const SOURCE_ORDER = ['mikan', 'dmhy', 'nyaa'];
  const SOURCE_FALLBACK = {
    mikan: { name: '蜜柑计划', short: '蜜柑' },
    dmhy: { name: '动漫花园', short: '花园' },
    nyaa: { name: 'Nyaa', short: 'Nyaa' },
  };
  const WEEKDAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  const DEFAULT_RESOLUTIONS = ['1080p', '4K'];
  const DEFAULT_LANGUAGES = ['简体', '繁体', '双语'];

  const ICONS = {
    home: '<path d="m3 10.5 9-7.5 9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9 21v-6h6v6"/>',
    tv: '<rect x="2.5" y="7" width="19" height="13" rx="3"/><path d="m8 3 4 4 4-4"/>',
    rss: '<path d="M5 11a8 8 0 0 1 8 8"/><path d="M5 4.5A15.5 15.5 0 0 1 20.5 20"/><circle cx="5.8" cy="19" r="1.2" fill="currentColor" stroke="none"/>',
    bookmark: '<path d="M6 3.5h12a1 1 0 0 1 1 1V21l-7-4.2L5 21V4.5a1 1 0 0 1 1-1Z"/>',
    download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M4 20h16"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    settings: '<path d="M4 6h9"/><circle cx="16" cy="6" r="2.2"/><path d="M4 12h3"/><circle cx="10" cy="12" r="2.2"/><path d="M13 12h7"/><path d="M4 18h10"/><circle cx="17" cy="18" r="2.2"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2.2M12 19.8V22M4.93 4.93l1.56 1.56M17.51 17.51l1.56 1.56M2 12h2.2M19.8 12H22M4.93 19.07l1.56-1.56M17.51 6.49l1.56-1.56"/>',
    moon: '<path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5 8.5 8.5 0 1 0 20.5 14.2Z"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.8-3.5L4 9"/><path d="M4 4v5h5"/><path d="M4 13a8 8 0 0 0 14.8 3.5L20 15"/><path d="M20 20v-5h-5"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.2-3.2"/>',
    'chevron-left': '<path d="m14.5 5-7 7 7 7"/>',
    'chevron-right': '<path d="m9.5 5 7 7-7 7"/>',
    'chevron-down': '<path d="m6 9 6 6 6-6"/>',
    'arrow-right': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    external: '<path d="M14 4h6v6"/><path d="M20 4 10 14"/><path d="M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6"/>',
    check: '<path d="m4.5 12.5 5 5 10-11"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    trash: '<path d="M4 7h16"/><path d="M9 7V4.5h6V7"/><path d="m6 7 .8 13h10.4L18 7"/><path d="M10 11v5M14 11v5"/>',
    edit: '<path d="M4 20h4l11-11a2.2 2.2 0 0 0-3.1-3.1L5 17v3Z"/><path d="m13.5 7.5 3 3"/>',
    folder: '<path d="M3.5 6.5h6l2 2h9V19a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1V6.5Z"/>',
    play: '<path d="M8 5v14l11-7L8 5Z"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    star: '<path d="m12 3 2.7 5.7 6.3.8-4.6 4.4 1.2 6.2L12 17.2 6.4 20.1l1.2-6.2L3 9.5l6.3-.8L12 3Z"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    sparkles: '<path d="m12 3 1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6L12 3Z"/><path d="m19 14 .8 2.2L22 17l-2.2.8L19 20l-.8-2.2L16 17l2.2-.8L19 14Z"/><path d="m5 14 .7 1.8L7.5 16.5l-1.8.7L5 19l-.7-1.8L2.5 16.5l1.8-.7L5 14Z"/>',
    alert: '<path d="M10.3 4.2 2.5 18a2 2 0 0 0 1.7 3h15.6a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4.5"/><circle cx="12" cy="17" r=".8" fill="currentColor" stroke="none"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><circle cx="12" cy="7.5" r=".9" fill="currentColor" stroke="none"/>',
    file: '<path d="M6 3h8l4 4v14H6V3Z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    filter: '<path d="M4 5h16l-6.2 7.3V19L10.2 21v-8.7L4 5Z"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/>',
    activity: '<path d="M3 12h4l2.5-7 5 14 2.5-7H21"/>',
    list: '<path d="M8 6h12M8 12h12M8 18h12"/><circle cx="4" cy="6" r="1" fill="currentColor" stroke="none"/><circle cx="4" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="4" cy="18" r="1" fill="currentColor" stroke="none"/>',
  };

  const state = {
    route: 'dashboard',
    status: null,
    subs: [],
    anime: {
      year: null,
      season: null,
      meta: null,
      items: null,
      extras: [],
      query: '',
      onlySubbed: false,
      fetchedAt: null,
      stale: false,
      warning: '',
    },
    releases: {
      items: [],
      total: 0,
      q: '',
      source: '',
      limit: 30,
    },
    settingsData: null,
    settingsTestResults: null,
    episodeModal: {
      subId: null,
      token: 0,
      pollTimer: null,
    },
    renderToken: 0,
    modalOpen: false,
    modalLastFocus: null,
    lastBusy: false,
    lastFeedRun: null,
    lastPending: 0,
    bgRenderTimer: null,
    isBooted: false,
  };

  const view = document.getElementById('view');
  const modalRoot = document.getElementById('modal-root');
  const toastRoot = document.getElementById('toast-root');
  let shellTimer = null;

  // ------------------------------------------------------------------ tiny helpers
  const esc = (value) =>
    String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');

  const pad = (n) => String(n).padStart(2, '0');
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  function icon(name, cls = '') {
    const body = ICONS[name] || ICONS.info;
    return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
  }

  function hydrateIcons(root = document) {
    root.querySelectorAll('[data-icon]').forEach((host) => {
      const name = host.getAttribute('data-icon');
      if (name) host.innerHTML = icon(name);
    });
  }

  function asArray(value) {
    return Array.isArray(value) ? value : [];
  }

  function parseDate(value, dateOnly = false) {
    if (!value) return null;
    if (dateOnly && /^\d{4}-\d{2}-\d{2}$/.test(String(value))) {
      const [y, m, d] = String(value).split('-').map(Number);
      return new Date(y, m - 1, d);
    }
    const date = value instanceof Date ? value : new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function dateKey(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  }

  function formatClock(iso) {
    const date = parseDate(iso);
    if (!date) return '—';
    const now = new Date();
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const targetStart = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const dayDiff = Math.round((targetStart - todayStart) / 86400000);
    const time = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    if (dayDiff === 0) return `今天 ${time}`;
    if (dayDiff === 1) return `明天 ${time}`;
    if (dayDiff === -1) return `昨天 ${time}`;
    return `${date.getMonth() + 1}月${date.getDate()}日 ${time}`;
  }

  function formatDateTime(iso) {
    const date = parseDate(iso);
    if (!date) return '—';
    return `${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日 ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }

  function formatShortDate(value, dateOnly = false) {
    const date = parseDate(value, dateOnly);
    if (!date) return '';
    const now = new Date();
    const prefix = date.getFullYear() !== now.getFullYear() ? `${date.getFullYear()}年` : '';
    return `${prefix}${date.getMonth() + 1}月${date.getDate()}日`;
  }

  function formatRelative(iso) {
    const date = parseDate(iso);
    if (!date) return '—';
    const diff = Date.now() - date.getTime();
    if (diff < 0) return formatClock(iso);
    const sec = Math.floor(diff / 1000);
    if (sec < 45) return '刚刚';
    if (sec < 3600) return `${Math.max(1, Math.floor(sec / 60))} 分钟前`;
    if (sec < 86400) return `${Math.floor(sec / 3600)} 小时前`;
    if (sec < 86400 * 7) return `${Math.floor(sec / 86400)} 天前`;
    return formatShortDate(iso);
  }

  function formatNowDate() {
    const now = new Date();
    const weeks = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
    return `${now.getMonth() + 1}月${now.getDate()}日 ${weeks[now.getDay()]}`;
  }

  function formatSize(bytes) {
    const value = Number(bytes || 0);
    if (!value) return '';
    if (value < 1024) return `${value} B`;
    if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
    return `${(value / 1024 / 1024).toFixed(1)} MB`;
  }

  function formatEpisode(value) {
    if (value === null || value === undefined || value === '') return '';
    const number = Number(value);
    if (!Number.isFinite(number)) return String(value);
    return Number.isInteger(number) ? String(number) : String(number);
  }

  function titleHue(title) {
    const text = String(title || '番');
    let hash = 0;
    for (let i = 0; i < text.length; i += 1) {
      hash = (hash * 31 + text.charCodeAt(i)) % 360;
    }
    return hash;
  }

  function firstGlyph(title) {
    const text = String(title || '番').replace(/^[\s\[【（(]+/, '').trim();
    const chars = Array.from(text);
    return (chars[0] || '番').toUpperCase();
  }

  function coverHtml(url, title, extraClass = '') {
    const hue = titleHue(title);
    const src = url ? `/api/image?url=${encodeURIComponent(url)}` : '';
    return `<div class="cover ${extraClass}" style="--hue:${hue}"><span class="cover-fallback">${esc(firstGlyph(title))}</span>${
      src ? `<img src="${esc(src)}" alt="" loading="lazy" decoding="async">` : ''
    }</div>`;
  }

  function sourceMeta(key) {
    return (state.status && state.status.sources && state.status.sources[key]) || SOURCE_FALLBACK[key] || { name: key, short: key };
  }

  function sourceBadge(key) {
    const meta = sourceMeta(key);
    if (key === 'bangumi') return `<span class="src-badge src-bangumi">Bangumi</span>`;
    return `<span class="src-badge src-${esc(key)}">${esc(meta.short)}</span>`;
  }

  function sourceDot(key) {
    const meta = sourceMeta(key);
    return `<span class="src-dot src-${esc(key)}">${esc(meta.short)}</span>`;
  }

  function sourceOrder() {
    const settings = (state.status && state.status.settings) || {};
    return asArray(settings.enabled_sources).filter((key) => SOURCE_ORDER.includes(key));
  }

  function downloadClient() {
    return (state.status && state.status.client) || {
      available: false,
      name: '',
      short: '',
      key: '',
      path: '',
      error: '未检测到下载客户端',
      detected: {},
    };
  }

  function clientShortName() {
    const client = downloadClient();
    return client.available ? client.name || '下载客户端' : '下载客户端';
  }

  function keywordParts(text) {
    return String(text || '')
      .split(/[,，;；\n\r]+/)
      .map((part) => part.trim())
      .filter(Boolean);
  }

  function emptyHtml(iconName, title, text, actions = '', compact = false) {
    return `<div class="empty-state ${compact ? 'compact' : ''}">
      <div class="empty-icon">${icon(iconName)}</div>
      <div class="empty-title">${esc(title)}</div>
      <div class="empty-text">${text}</div>
      ${actions ? `<div class="empty-actions">${actions}</div>` : ''}
    </div>`;
  }

  function switchHtml(name, checked, attrs = '') {
    return `<label class="switch"><input type="checkbox" name="${esc(name)}" ${checked ? 'checked' : ''} ${attrs}><span class="track"></span></label>`;
  }

  function switchRow(name, checked, title, desc, attrs = '') {
    return `<div class="switch-row">
      <div class="switch-row-copy"><strong>${esc(title)}</strong><span>${esc(desc)}</span></div>
      ${switchHtml(name, checked, attrs)}
    </div>`;
  }

  function checkChip(name, value, checked, label, options = {}) {
    return `<label class="check-chip ${options.cls || ''}"><input type="checkbox" name="${esc(name)}" value="${esc(value)}" ${
      checked ? 'checked' : ''
    } ${options.disabled ? 'disabled' : ''}><span>${esc(label)}</span></label>`;
  }

  function statCard(options) {
    return `<div class="stat-card ${options.tone || ''}">
      <div class="stat-top"><span class="stat-icon">${icon(options.icon)}</span><span>${esc(options.badge || '')}</span></div>
      <div>
        <div class="stat-value">${options.value}</div>
        <div class="stat-label">${esc(options.label)}</div>
        <div class="stat-sub">${esc(options.sub || '')}</div>
      </div>
    </div>`;
  }

  function loadingButton(text, iconName) {
    return `<button class="btn btn-secondary" type="button" disabled>${icon(iconName || 'refresh')}${esc(text)}</button>`;
  }

  // ------------------------------------------------------------------ API & toasts
  async function api(path, { method = 'GET', body, timeout = 30000 } = {}) {
    const controller = new AbortController();
    const timer = timeout ? setTimeout(() => controller.abort(), timeout) : null;
    let response;
    try {
      response = await fetch(path, {
        method,
        headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
        cache: 'no-store',
      });
    } catch (error) {
      if (error && error.name === 'AbortError') throw new Error('请求超时，请稍后重试');
      throw new Error('无法连接到本地服务，请确认补番计划仍在运行');
    } finally {
      if (timer) clearTimeout(timer);
    }
    const text = await response.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (error) {
        data = null;
      }
    }
    if (!response.ok) {
      const message = (data && (data.error || data.message)) || `请求失败（HTTP ${response.status}）`;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data || {};
  }

  function showToast(message, type = 'info', title = '') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    const iconName = type === 'success' ? 'check' : type === 'error' ? 'alert' : 'info';
    toast.innerHTML = `<span class="toast-icon">${icon(iconName)}</span>
      <div class="toast-body">${title ? `<span class="toast-title">${esc(title)}</span>` : ''}<span>${esc(message)}</span></div>
      <button class="toast-close" type="button" aria-label="关闭提示">${icon('x')}</button>`;
    const remove = () => {
      if (!toast.isConnected) return;
      toast.classList.add('out');
      setTimeout(() => toast.remove(), 260);
    };
    toast.querySelector('.toast-close').addEventListener('click', remove);
    toastRoot.appendChild(toast);
    const maxToasts = 4;
    while (toastRoot.children.length > maxToasts) toastRoot.firstElementChild.remove();
    setTimeout(remove, type === 'error' ? 6800 : 4200);
  }

  // ------------------------------------------------------------------ modal
  function resetEpisodeModalState() {
    stopEpisodePolling();
    state.episodeModal.token += 1;
    state.episodeModal.subId = null;
    state.episodeModal.pollTries = 0;
  }

  function openModal(html, { onOpen } = {}) {
    resetEpisodeModalState();
    state.modalLastFocus = document.activeElement;
    modalRoot.innerHTML = `<div class="modal-backdrop">${html}</div>`;
    state.modalOpen = true;
    document.body.classList.add('modal-open');
    hydrateIcons(modalRoot);
    if (typeof onOpen === 'function') onOpen(modalRoot);
    const target = modalRoot.querySelector('[data-autofocus]') || modalRoot.querySelector('input:not([type="hidden"]), button, a[href]');
    if (target) setTimeout(() => target.focus({ preventScroll: true }), 40);
  }

  function closeModal(skipFocus = false) {
    if (!state.modalOpen) return;
    const wasEpisodeModal = Boolean(state.episodeModal.subId);
    resetEpisodeModalState();
    modalRoot.innerHTML = '';
    state.modalOpen = false;
    document.body.classList.remove('modal-open');
    const last = state.modalLastFocus;
    state.modalLastFocus = null;
    if (!skipFocus && last && document.contains(last) && typeof last.focus === 'function') {
      try {
        last.focus({ preventScroll: true });
      } catch (error) {
        /* ignore */
      }
    }
    if (!skipFocus && wasEpisodeModal && ['subscriptions', 'dashboard', 'releases'].includes(state.route)) {
      scheduleBackgroundRender();
    }
  }

  function trapModalFocus(event) {
    if (event.key !== 'Tab' || !state.modalOpen) return;
    const modal = modalRoot.querySelector('.modal');
    if (!modal) return;
    const focusables = Array.from(
      modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
    ).filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (!focusables.length) {
      event.preventDefault();
      return;
    }
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  // ------------------------------------------------------------------ theme & shell
  function preferredTheme() {
    try {
      const saved = localStorage.getItem('bp-theme');
      if (saved === 'light' || saved === 'dark') return saved;
    } catch (error) {
      /* ignore */
    }
    return 'dark';
  }

  function applyTheme(theme) {
    const value = theme === 'light' ? 'light' : 'dark';
    document.documentElement.dataset.theme = value;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', value === 'light' ? '#f4f5fb' : '#0b0e17');
    document.querySelectorAll('[data-action="toggle-theme"]').forEach((button) => {
      const host = button.querySelector('[data-icon]');
      const nextIcon = value === 'dark' ? 'sun' : 'moon';
      if (host) host.innerHTML = icon(nextIcon);
      else button.innerHTML = icon(nextIcon);
      button.setAttribute('aria-label', value === 'dark' ? '切换到浅色主题' : '切换到深色主题');
      button.setAttribute('title', value === 'dark' ? '切换到浅色主题' : '切换到深色主题');
    });
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try {
      localStorage.setItem('bp-theme', next);
    } catch (error) {
      /* ignore */
    }
  }

  function updateActiveNav() {
    document.querySelectorAll('[data-route]').forEach((el) => {
      const route = el.getAttribute('data-route');
      const inNav = el.classList.contains('nav-item') || Boolean(el.closest('.bottom-nav'));
      if (inNav) el.classList.toggle('active', route === state.route);
    });
    document.title = `${ROUTE_TITLES[state.route] || '总览'} · 补番计划`;
  }

  function setBadge(id, value, alert = false) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = value ? String(value) : '';
    el.classList.toggle('alert', Boolean(alert));
  }

  function setDotBadge(id, show) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle('show', Boolean(show));
  }

  function updateShell() {
    const st = state.status;
    const sideLabel = document.getElementById('side-status-label');
    const sideSub = document.getElementById('side-status-sub');
    const pulse = document.getElementById('pulse-dot');
    const checkButton = document.querySelector('.side-status [data-action="check-all"]');
    const mobileState = document.getElementById('mobile-state');
    if (!sideLabel || !sideSub || !pulse) return;
    if (!st) {
      sideLabel.textContent = '正在连接';
      sideSub.textContent = '读取后台状态…';
      pulse.className = 'pulse-dot paused';
      if (mobileState) mobileState.innerHTML = '<i class="pulse-dot paused"></i><span>连接中</span>';
      return;
    }
    const scheduler = st.scheduler;
    const enabled = Boolean(scheduler.enabled);
    const busy = Boolean(scheduler.busy);
    let label = '自动补番运行中';
    let sub = '';
    let dotClass = 'pulse-dot';
    if (!scheduler.thread_alive) {
      label = '调度器未运行';
      sub = '请重启补番计划';
      dotClass = 'pulse-dot paused';
    } else if (busy) {
      label = '正在处理任务';
      sub = scheduler.current || '同步新番与资源中…';
      dotClass = 'pulse-dot busy';
    } else if (enabled) {
      label = '自动补番运行中';
      const interval = st.settings ? st.settings.poll_interval_minutes : '';
      sub = scheduler.next_sub_run ? `下次检查 ${formatClock(scheduler.next_sub_run)} · 每 ${interval} 分钟` : '等待下一次调度';
    } else {
      label = '自动检查已暂停';
      sub = '可在设置中重新开启';
      dotClass = 'pulse-dot paused';
    }
    sideLabel.textContent = label;
    sideSub.textContent = sub;
    pulse.className = dotClass;
    if (checkButton) {
      checkButton.disabled = busy || !scheduler.thread_alive;
      checkButton.title = busy ? '后台任务进行中' : '立即检查所有订阅';
    }
    if (mobileState) {
      const mobileLabel = busy ? '正在检查' : enabled ? '自动检查中' : '已暂停';
      mobileState.innerHTML = `<i class="${dotClass}"></i><span>${esc(mobileLabel)}</span>`;
    }
    const counts = st.counts;
    setBadge('badge-subscriptions', counts.subscriptions.active);
  }

  function applyStatus(st, { allowRerender = true } = {}) {
    const prevBusy = state.lastBusy;
    const prevFeed = state.lastFeedRun;
    const prevPending = state.lastPending;
    state.status = st;
    state.lastBusy = Boolean(st && st.scheduler && st.scheduler.busy);
    state.lastFeedRun = st && st.scheduler ? st.scheduler.last_feed_run : null;
    state.lastPending = st && st.counts && st.counts.downloads ? st.counts.downloads.pending : 0;
    updateShell();
    if (!allowRerender || state.modalOpen) return;
    if (prevBusy && !state.lastBusy && ['dashboard', 'releases', 'subscriptions'].includes(state.route)) {
      scheduleBackgroundRender();
    }
    if (state.lastFeedRun && state.lastFeedRun !== prevFeed && ['dashboard', 'releases'].includes(state.route)) {
      scheduleBackgroundRender();
    }
    if (prevPending > 0 && state.lastPending === 0 && ['dashboard', 'subscriptions', 'releases'].includes(state.route)) {
      scheduleBackgroundRender();
    }
  }

  function scheduleBackgroundRender() {
    clearTimeout(state.bgRenderTimer);
    state.bgRenderTimer = setTimeout(() => {
      if (state.modalOpen || isTyping()) return;
      renderRoute({ silent: true });
    }, 220);
  }

  async function refreshShell({ silent = false, allowRerender = true } = {}) {
    try {
      const st = await api('/api/status');
      applyStatus(st, { allowRerender });
      return st;
    } catch (error) {
      if (!silent) showToast(error.message || '读取状态失败', 'error');
      return null;
    }
  }

  async function waitForScheduler(timeout = 120000) {
    const start = Date.now();
    await sleep(250);
    while (Date.now() - start < timeout) {
      const st = await api('/api/status');
      applyStatus(st, { allowRerender: false });
      const scheduler = st.scheduler || {};
      if (!scheduler.thread_alive) throw new Error('后台调度线程未运行，请重启程序');
      if (!scheduler.busy && !scheduler.has_pending) return st;
      await sleep(450);
    }
    throw new Error('后台任务仍在进行，请稍后手动刷新');
  }

  function isTyping() {
    const el = document.activeElement;
    return Boolean(el && ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
  }

  // ------------------------------------------------------------------ boot & routing
  function parseRoute() {
    const raw = (location.hash || '').replace(/^#\/?/, '').split('?')[0];
    return ROUTES.includes(raw) ? raw : 'dashboard';
  }

  function onHashChange() {
    const next = parseRoute();
    if (next === state.route && state.isBooted) return;
    closeModal(true);
    state.route = next;
    updateActiveNav();
    window.scrollTo({ top: 0, behavior: 'auto' });
    renderRoute();
  }

  function skeletonBlocks(count, className = 'skeleton') {
    return Array.from({ length: count })
      .map(() => `<div class="${className}" style="height:74px"></div>`)
      .join('');
  }

  function skeletonCards(count) {
    return `<div class="anime-grid">${Array.from({ length: count })
      .map(
        () => `<div class="anime-card" style="pointer-events:none">
          <div class="skeleton" style="aspect-ratio:3/4;border-radius:0"></div>
          <div class="anime-body"><div class="skeleton" style="height:13px;width:88%"></div><div class="skeleton" style="height:13px;width:64%"></div><div class="skeleton" style="height:28px;width:100%;margin-top:6px"></div></div>
        </div>`
      )
      .join('')}</div>`;
  }

  function pageSkeleton(route) {
    const head = `<div class="page-head"><div class="page-head-copy"><div class="skeleton" style="width:84px;height:11px;margin-bottom:11px"></div><div class="skeleton" style="width:210px;height:30px;margin-bottom:10px"></div><div class="skeleton" style="width:min(560px,80vw);height:14px"></div></div></div>`;
    if (route === 'dashboard') {
      return `${head}
        <div class="skeleton" style="height:270px;border-radius:26px;margin-bottom:20px"></div>
        <div class="stats-grid">${Array.from({ length: 4 }).map(() => '<div class="skeleton" style="height:118px;border-radius:18px"></div>').join('')}</div>
        <div class="dash-grid"><div class="panel"><div class="loading-block">${skeletonBlocks(4)}</div></div><div class="panel"><div class="loading-block">${skeletonBlocks(3)}</div></div></div>`;
    }
    if (route === 'anime') {
      return `${head}<div class="skeleton" style="height:40px;width:100%;max-width:640px;border-radius:12px;margin-bottom:18px"></div>${skeletonCards(10)}`;
    }
    if (route === 'releases') {
      return `${head}<div class="skeleton" style="height:40px;width:100%;margin-bottom:14px;border-radius:12px"></div><div class="panel"><div class="loading-block">${skeletonBlocks(7)}</div></div>`;
    }
    if (route === 'subscriptions') {
      return `${head}<div class="subs-grid">${Array.from({ length: 4 }).map(() => '<div class="skeleton" style="height:250px;border-radius:20px"></div>').join('')}</div>`;
    }
    return `${head}<div class="settings-layout"><div class="panel"><div class="loading-block">${skeletonBlocks(6)}</div></div><div class="panel"><div class="loading-block">${skeletonBlocks(3)}</div></div></div>`;
  }

  function errorPage(error) {
    return `<div class="page-head"><div class="page-head-copy"><div class="eyebrow">LOAD ERROR</div><h1>${esc(ROUTE_TITLES[state.route] || '页面')}</h1><p>数据没有顺利送达，可能是网络或资源源暂时不稳定。</p></div></div>
      <div class="panel">${emptyHtml('alert', '加载失败', `<span class="text-danger">${esc(error.message || '未知错误')}</span>`, `<button class="btn btn-primary" type="button" data-action="reload-page">${icon('refresh')}重试</button>`)}</div>`;
  }

  async function renderRoute({ silent = false, forceAnime = false } = {}) {
    const route = state.route;
    const token = ++state.renderToken;
    if (!silent) {
      view.innerHTML = pageSkeleton(route);
      hydrateIcons(view);
    }
    try {
      if (route === 'dashboard') await renderDashboard(token);
      else if (route === 'anime') await renderAnimePage(token, { force: forceAnime });
      else if (route === 'releases') await renderReleasesPage(token);
      else if (route === 'subscriptions') await renderSubscriptionsPage(token);
      else if (route === 'settings') await renderSettingsPage(token);
    } catch (error) {
      if (token !== state.renderToken) return;
      if (silent) {
        showToast(error.message || '刷新页面失败', 'error');
      } else {
        view.innerHTML = errorPage(error);
        hydrateIcons(view);
      }
    }
  }

  // ------------------------------------------------------------------ shared rendering pieces
  function heroCoversFrom(items) {
    return asArray(items)
      .filter((item) => item && item.cover)
      .slice()
      .sort((a, b) => (Number(b.score) || 0) - (Number(a.score) || 0) || (Number(b.doing) || 0) - (Number(a.doing) || 0))
      .slice(0, 3);
  }

  function heroArtHtml(covers) {
    if (!covers.length) {
      return `<div class="hero-empty-stack">${icon('sparkles')}<span>正在汇集本季新番封面…</span></div>`;
    }
    return `<div class="hero-stack">
        ${covers
          .map(
            (item, index) => `<div class="hero-card card-${index + 1}">${coverHtml(item.cover, item.title)}</div>`
          )
          .join('')}
      </div>
      <div class="hero-float float-a">${icon('sparkles')}自动入库</div>
      <div class="hero-float float-b">${icon('check')}订阅后不迷路</div>`;
  }

  function feedItemHtml(item) {
    const chips = [];
    if (item.episode !== null && item.episode !== undefined) chips.push(`第 ${formatEpisode(item.episode)} 集`);
    if (item.resolution) chips.push(item.resolution);
    if (asArray(item.languages).length) chips.push(asArray(item.languages).join(' / '));
    if (item.size) chips.push(item.size);
    return `<div class="feed-item">
      ${sourceDot(item.source)}
      <div class="feed-body">
        <div class="feed-title" title="${esc(item.title)}">${esc(item.title)}</div>
        <div class="feed-meta">${chips.slice(0, 4).map((chip) => `<span class="chip">${esc(chip)}</span>`).join('')}</div>
      </div>
      <div class="feed-time" title="${esc(formatDateTime(item.pub_date))}">${esc(formatRelative(item.pub_date))}</div>
    </div>`;
  }

  function sourceStatusText(source) {
    const scheduler = state.status && state.status.scheduler;
    const info = scheduler && scheduler.sources ? scheduler.sources[source] : null;
    if (!info || info.ok === null || info.ok === undefined) {
      return { dot: 'wait', text: '尚未同步', title: '' };
    }
    if (info.ok) {
      return { dot: 'ok', text: `${info.count || 0} 条 · ${formatRelative(info.at)}`, title: info.at || '' };
    }
    return { dot: 'bad', text: '同步失败', title: info.error || '' };
  }

  // ------------------------------------------------------------------ dashboard
  async function renderDashboard(token) {
    const [st, releasesData] = await Promise.all([
      api('/api/status'),
      api('/api/releases?limit=6'),
    ]);
    if (token !== state.renderToken) return;
    applyStatus(st, { allowRerender: false });
    const settings = st.settings || {};
    const counts = st.counts || {};
    const scheduler = st.scheduler || {};
    const client = st.client || downloadClient();
    const subCounts = counts.subscriptions || { active: 0, total: 0 };
    const releaseCounts = counts.releases || { today: 0, total: 0 };
    const hour = new Date().getHours();
    let heroTitle = '新番更新，<span>自动入库。</span>';
    if (hour < 5 || hour >= 23) heroTitle = '夜深了，<span>新番交给我。</span>';
    else if (hour < 11) heroTitle = '早上好，<span>新番已就位。</span>';
    else if (hour < 14) heroTitle = '中午好，<span>新番自动入库。</span>';
    else if (hour < 18) heroTitle = '下午好，<span>新番不错过。</span>';
    else heroTitle = '晚上好，<span>新番交给我。</span>';

    const latestReleases = asArray(releasesData.items);
    const enabledSources = asArray(settings.enabled_sources).filter((key) => SOURCE_ORDER.includes(key));
    const sourceRows = enabledSources
      .map((source) => {
        const status = sourceStatusText(source);
        const meta = sourceMeta(source);
        return `<div class="source-row">
          <div class="source-row-left">${sourceDot(source)}<span>${esc(meta.name)}</span></div>
          <span class="status-line" title="${esc(status.title)}"><i class="status-dot ${status.dot}"></i>${esc(status.text)}</span>
        </div>`;
      })
      .join('');

    const scheduleTitle = scheduler.busy
      ? scheduler.current || '正在处理任务'
      : scheduler.enabled
        ? scheduler.next_sub_run
          ? `下一次检查 · ${formatClock(scheduler.next_sub_run)}`
          : '等待调度'
        : '自动检查已暂停';
    const scheduleSub = scheduler.busy
      ? '后台任务进行中，完成后这里会自动更新。'
      : scheduler.enabled
        ? `每 ${settings.poll_interval_minutes || 15} 分钟检查订阅，资源每 ${settings.feed_refresh_minutes || 30} 分钟刷新一次。`
        : '在「设置 → 自动补番」中开启后继续自动追番。';
    const clientTitle = client.available ? `${client.name} 已连接` : '下载客户端未连接';
    const clientSub = client.available
      ? settings.auto_download
        ? '新剧集会自动发送到客户端；点开订阅番剧可看剧集列表并手动下载。'
        : '自动发送已关闭；点开订阅番剧可看剧集列表并手动下载。'
      : client.error || '未检测到迅雷或 BitComet，请到设置中选择下载客户端。';

    view.innerHTML = `
      <div class="page-head">
        <div class="page-head-copy">
          <div class="eyebrow">AUTO BINGE · ${esc(formatNowDate())}</div>
          <h1>总览</h1>
          <p>把想追的番交给补番计划。新一集出现时自动发送到迅雷 / BitComet，资源从多个来源汇集，不让你错过更新。</p>
        </div>
        <div class="page-actions">
          <a class="btn btn-secondary" href="#/subscriptions">${icon('bookmark')}我的订阅</a>
          <button class="btn btn-primary" type="button" data-action="check-all">${icon('refresh')}立即检查</button>
        </div>
      </div>

      <section class="hero">
        <div class="hero-copy">
          <span class="hero-date">${icon('calendar')} ${esc(formatNowDate())}</span>
          <h1>${heroTitle}</h1>
          <p class="hero-desc">从蜜柑计划、动漫花园和 Nyaa 汇集新番资源。订阅之后，新一集出现就自动发送到迅雷或 BitComet；点开订阅番剧可以查看剧集列表，挑选版本手动下载。</p>
          <div class="hero-actions">
            <a class="btn btn-primary btn-lg" href="#/anime">${icon('tv')}浏览本季新番</a>
            <button class="btn btn-glass btn-lg" type="button" data-action="check-all">${icon('refresh')}立即检查更新</button>
          </div>
        </div>
        <div class="hero-art" id="hero-art">
          <div class="hero-stack">
            ${Array.from({ length: 3 }).map((_, index) => `<div class="hero-card card-${index + 1}"><div class="cover" style="--hue:${250 + index * 28}"><span class="cover-fallback">番</span></div></div>`).join('')}
          </div>
        </div>
      </section>

      <section class="stats-grid" aria-label="运行概况">
        ${statCard({
          icon: 'bookmark',
          label: '在用订阅',
          value: subCounts.active,
          sub: `共 ${subCounts.total} 个订阅`,
          badge: scheduler.enabled ? '自动' : '已暂停',
        })}
        ${statCard({
          icon: 'rss',
          label: '今日新资源',
          value: releaseCounts.today,
          sub: `累计 ${releaseCounts.total} 条资源`,
          badge: '汇集',
          tone: 'blue',
        })}
        ${statCard({
          icon: 'download',
          label: '下载客户端',
          value: client.available ? esc(client.name) : '未连接',
          sub: client.available ? '剧集自动发送到客户端' : '请在设置中选择迅雷或 BitComet',
          badge: client.available ? '已就绪' : '需要设置',
          tone: client.available ? 'green' : 'amber',
        })}
        ${statCard({
          icon: 'refresh',
          label: '自动检查',
          value: scheduler.busy ? '运行中' : scheduler.enabled ? '运行中' : '已暂停',
          sub: scheduler.enabled && scheduler.next_sub_run ? `下次 ${formatClock(scheduler.next_sub_run)}` : '可在设置中开启',
          badge: scheduler.thread_alive ? '调度器在线' : '未启动',
          tone: 'amber',
        })}
      </section>

      <div class="dash-grid">
        <div class="panel">
          <div class="panel-head">
            <div class="panel-head-copy">
              <h2><span class="head-icon">${icon('rss')}</span>最新资源</h2>
              <div class="sub">来自已启用资源源的最新种子，点击右侧按钮查看全部</div>
            </div>
            <a class="panel-link" href="#/releases">查看全部${icon('arrow-right')}</a>
          </div>
          <div class="panel-body">
            ${
              latestReleases.length
                ? `<div class="feed-list">${latestReleases.map(feedItemHtml).join('')}</div>`
                : emptyHtml('rss', '还没有同步到资源', '点击「立即检查」或稍等片刻，资源会在这里出现。', `<button class="btn btn-secondary btn-sm" type="button" data-action="refresh-feed">${icon('refresh')}刷新资源</button>`, true)
            }
          </div>
        </div>

        <div class="stack">
          <div class="panel schedule-panel">
            <div class="panel-head">
              <div class="panel-head-copy">
                <h2><span class="head-icon">${icon('clock')}</span>自动补番</h2>
                <div class="sub">订阅检查与资源同步状态</div>
              </div>
              <a class="panel-link" href="#/settings">设置${icon('arrow-right')}</a>
            </div>
            <div class="panel-body">
              <div class="schedule-main">
                <div class="schedule-ring">${icon('clock')}</div>
                <div>
                  <div class="schedule-title">${esc(scheduleTitle)}</div>
                  <div class="schedule-sub">${esc(scheduleSub)}</div>
                </div>
              </div>
              <div class="source-status">
                ${
                  sourceRows ||
                  `<div class="schedule-note">还没有启用任何资源源，请到设置中开启。</div>`
                }
              </div>
              <div class="schedule-foot">
                <button class="btn btn-secondary btn-sm" type="button" data-action="check-all">${icon('refresh')}检查全部订阅</button>
                <button class="btn btn-secondary btn-sm" type="button" data-action="refresh-feed">${icon('rss')}刷新资源</button>
              </div>
              <div class="schedule-note">资源源状态来自最近一次同步；失败时可在设置中测试连接。</div>
            </div>
          </div>

          <div class="panel client-panel">
            <div class="panel-head">
              <div class="panel-head-copy">
                <h2><span class="head-icon">${icon('send')}</span>下载客户端</h2>
                <div class="sub">下载到迅雷或 BitComet</div>
              </div>
              <a class="panel-link" href="#/settings">设置${icon('arrow-right')}</a>
            </div>
            <div class="panel-body">
              <div class="client-state ${client.available ? 'ok' : 'bad'}">
                <span class="client-state-icon">${icon(client.available ? 'send' : 'alert')}</span>
                <div class="client-state-copy">
                  <div class="client-state-title">${esc(clientTitle)}</div>
                  <div class="client-state-sub">${esc(clientSub)}</div>
                </div>
              </div>
              ${client.available && client.path ? `<div class="client-path" title="${esc(client.path)}">${esc(client.path)}</div>` : ''}
              <div class="schedule-foot">
                <a class="btn btn-secondary btn-sm" href="#/subscriptions">${icon('bookmark')}我的订阅</a>
                <a class="btn btn-secondary btn-sm" href="#/settings">${icon('settings')}客户端设置</a>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;
    hydrateIcons(view);

    // Load the current season's covers asynchronously so the dashboard never blocks on Mikan.
    api('/api/anime')
      .then((data) => {
        if (token !== state.renderToken || state.route !== 'dashboard') return;
        const art = document.getElementById('hero-art');
        if (!art) return;
        const covers = heroCoversFrom(data.items);
        art.innerHTML = heroArtHtml(covers);
      })
      .catch(() => {
        if (token !== state.renderToken || state.route !== 'dashboard') return;
        const art = document.getElementById('hero-art');
        if (art) art.innerHTML = heroArtHtml([]);
      });
  }

  // ------------------------------------------------------------------ anime page
  function findSubForItem(item) {
    if (!item) return null;
    if (item.mikan_id) {
      const found = state.subs.find((sub) => String(sub.mikan_id) === String(item.mikan_id));
      if (found) return found;
    }
    const titles = [item.title, item.title_original].filter(Boolean);
    return (
      state.subs.find((sub) => {
        if (sub.mikan_id) return false;
        if (titles.includes(sub.title)) return true;
        return keywordParts(sub.keyword).some((word) => titles.includes(word));
      }) || null
    );
  }

  function findAnimeItem(kind, id) {
    if (kind === 'bangumi') {
      return (state.anime.extras || []).find((item) => `bgm-${item.bgm_id}` === String(id)) || null;
    }
    return (state.anime.items || []).find((item) => String(item.mikan_id) === String(id)) || null;
  }

  function animeDateLabel(item) {
    if (item.source === 'bangumi') {
      return item.air_date ? `${formatShortDate(item.air_date, true)} 开播` : '待定';
    }
    return item.update_date ? `${formatShortDate(item.update_date, true)} 更新` : '待更新';
  }

  function animeCardHtml(item, sub, compact = false) {
    const kind = item.source === 'bangumi' ? 'bangumi' : 'mikan';
    const id = kind === 'bangumi' ? `bgm-${item.bgm_id}` : item.mikan_id;
    const title = item.title || '';
    const original = item.title_original || '';
    const searchText = `${title} ${original} ${item.summary || ''}`.toLowerCase();
    const weekday = Number(item.weekday) >= 1 && Number(item.weekday) <= 7 ? WEEKDAYS[Number(item.weekday)] : '';
    const score = item.score !== null && item.score !== undefined ? Number(item.score) : null;
    const doing = item.doing !== null && item.doing !== undefined ? Number(item.doing) : null;
    const subscribed = Boolean(sub);
    const button = sub
      ? `<button class="btn btn-sm is-subbed" type="button" data-action="edit-subscription" data-id="${sub.id}" title="管理这个订阅">${icon('check')}已订阅</button>`
      : `<button class="btn btn-sm btn-primary" type="button" data-action="subscribe-anime" data-kind="${kind}" data-id="${esc(id)}">${icon('plus')}订阅</button>`;
    const subtitleText = original || (item.mikan_id ? `蜜柑条目 #${item.mikan_id}` : '');
    return `<article class="anime-card ${subscribed ? 'subscribed' : ''} ${compact ? 'compact' : ''}" data-action="view-anime" data-kind="${kind}" data-id="${esc(id)}" data-search="${esc(searchText)}" tabindex="0" aria-label="查看《${esc(title)}》详情">
      <div class="anime-cover">
        ${coverHtml(item.cover, title)}
        <div class="anime-top-badges">
          <span class="badge-glass">${esc(weekday || (item.source === 'bangumi' ? 'Bangumi' : '新番'))}</span>
          ${score !== null && score > 0 ? `<span class="badge-glass rating">${icon('star')}${score.toFixed(1)}</span>` : `<span class="badge-glass muted">${esc(item.source === 'bangumi' ? '补充' : '新番')}</span>`}
        </div>
        <div class="anime-cover-foot">
          <span class="time">${icon('clock')}${esc(animeDateLabel(item))}</span>
          ${subscribed ? `<span class="subbed-mark">${icon('check')}已订阅</span>` : ''}
        </div>
      </div>
      <div class="anime-body">
        <h3 class="anime-title" title="${esc(title)}">${esc(title)}</h3>
        <div class="anime-subtitle" title="${esc(original)}">${esc(subtitleText)}</div>
        <div class="anime-meta">
          ${sourceBadge(item.source === 'bangumi' ? 'bangumi' : 'mikan')}
          ${doing !== null ? `<span>${esc(String(doing))} 人在追</span>` : ''}
          ${item.source === 'bangumi' ? `<span>Bangumi</span>` : ''}
        </div>
        <div class="anime-footer">${button}</div>
      </div>
    </article>`;
  }

  function applyAnimeFilters() {
    if (state.route !== 'anime') return;
    const query = state.anime.query.trim().toLowerCase();
    const onlySubscribed = state.anime.onlySubbed;
    const visible = { main: 0, extra: 0 };
    const total = { main: 0, extra: 0 };
    view.querySelectorAll('.anime-card').forEach((card) => {
      const kind = card.dataset.kind === 'bangumi' ? 'extra' : 'main';
      total[kind] += 1;
      const titleMatch = !query || (card.dataset.search || '').includes(query);
      const subscribed = card.classList.contains('subscribed');
      const show = titleMatch && (!onlySubscribed || subscribed);
      card.classList.toggle('hidden', !show);
      if (show) visible[kind] += 1;
    });
    const mainEmpty = document.getElementById('main-search-empty');
    if (mainEmpty) mainEmpty.classList.toggle('show', total.main > 0 && visible.main === 0);
    const extraEmpty = document.getElementById('extra-search-empty');
    if (extraEmpty) extraEmpty.classList.toggle('show', total.extra > 0 && visible.extra === 0);
    const mainCount = document.getElementById('main-visible-count');
    if (mainCount) mainCount.textContent = String(visible.main);
    const extraCount = document.getElementById('extra-visible-count');
    if (extraCount) extraCount.textContent = String(visible.extra);
    const toggle = document.getElementById('anime-only-toggle');
    if (toggle) {
      toggle.classList.toggle('active', onlySubscribed);
      toggle.setAttribute('aria-pressed', String(onlySubscribed));
    }
  }

  async function renderAnimePage(token, { force = false } = {}) {
    let query = '';
    if (state.anime.year && state.anime.season) {
      query = `?year=${encodeURIComponent(state.anime.year)}&season=${encodeURIComponent(state.anime.season)}${force ? '&refresh=1' : ''}`;
    } else if (force) {
      query = '?refresh=1';
    }
    const [data, subsData] = await Promise.all([api(`/api/anime${query}`, { timeout: 60000 }), api('/api/subscriptions')]);
    if (token !== state.renderToken) return;

    state.anime.year = data.season ? data.season.year : state.anime.year;
    state.anime.season = data.season ? data.season.season : state.anime.season;
    state.anime.meta = data.season || null;
    state.anime.items = asArray(data.items);
    state.anime.extras = asArray(data.extras);
    state.anime.fetchedAt = data.fetched_at || null;
    state.anime.stale = Boolean(data.stale);
    state.anime.warning = data.warning || '';
    state.subs = asArray(subsData.items);

    const year = Number(state.anime.year) || new Date().getFullYear();
    const season = state.anime.season || '冬';
    const nowYear = new Date().getFullYear();
    const minYear = nowYear - 2;
    const maxYear = nowYear + 1;
    const items = state.anime.items || [];
    const extras = state.anime.extras || [];
    const allCount = items.length + extras.length;
    const seasonLabel = state.anime.meta ? state.anime.meta.label : `${year} ${season}季`;
    const seasons = ['冬', '春', '夏', '秋'];
    const yearButtons = `
      <div class="year-stepper" aria-label="选择年份">
        <button type="button" data-action="anime-year" data-delta="-1" aria-label="上一年" ${year <= minYear ? 'disabled' : ''}>${icon('chevron-left')}</button>
        <strong>${year}</strong>
        <button type="button" data-action="anime-year" data-delta="1" aria-label="下一年" ${year >= maxYear ? 'disabled' : ''}>${icon('chevron-right')}</button>
      </div>`;
    const seasonTabs = `<div class="segmented season-tabs" role="group" aria-label="选择季度">${seasons
      .map(
        (value) =>
          `<button class="segment ${value === season ? 'active' : ''}" type="button" data-action="set-season" data-season="${value}" aria-pressed="${value === season}">${value}</button>`
      )
      .join('')}</div>`;

    const mainCards = items.map((item) => animeCardHtml(item, findSubForItem(item))).join('');
    const extraCards = extras.map((item) => animeCardHtml(item, findSubForItem(item), true)).join('');
    const warning = state.anime.warning
      ? `<div class="form-note">${icon('info')}<span>${esc(state.anime.warning)}</span></div>`
      : '';

    view.innerHTML = `
      <div class="page-head">
        <div class="page-head-copy">
          <div class="eyebrow">SEASONAL ANIME</div>
          <h1>新番列表</h1>
          <p>汇集蜜柑计划的新番条目，并用 Bangumi 补齐中文译名、评分和简介。点开海报看详情，订阅后就会自动追更新。</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-secondary" type="button" data-action="new-subscription">${icon('plus')}关键词订阅</button>
          <button class="btn btn-primary" type="button" data-action="refresh-anime">${icon('refresh')}刷新列表</button>
        </div>
      </div>

      <div class="anime-toolbar">
        <div class="anime-toolbar-left">
          ${yearButtons}
          ${seasonTabs}
        </div>
        <div class="anime-toolbar-right">
          <div class="search-box">
            ${icon('search')}
            <input id="anime-search" type="search" placeholder="搜索番名 / 原名" value="${esc(state.anime.query)}" autocomplete="off" aria-label="搜索新番">
          </div>
          <button class="filter-toggle" id="anime-only-toggle" type="button" data-action="anime-only-toggle" aria-pressed="${state.anime.onlySubbed}">${icon('bookmark')}只看已订阅</button>
        </div>
      </div>

      <div class="subs-summary">
        <span class="chip accent">${esc(seasonLabel)}</span>
        <span class="chip">${allCount} 部作品</span>
        <span class="chip">蜜柑 ${items.length}</span>
        <span class="chip">Bangumi 补充 ${extras.length}</span>
        ${state.anime.fetchedAt ? `<span class="chip">更新于 ${esc(formatRelative(state.anime.fetchedAt))}</span>` : ''}
        ${state.anime.stale ? '<span class="chip amber">缓存数据</span>' : ''}
      </div>
      ${warning}

      ${
        allCount === 0
          ? `<div class="panel">${emptyHtml('calendar', '这个季度还没有新番数据', '可以切换年份或季度看看，或者稍后再刷新。新しい季度尚未在蜜柑计划发布时也会出现这种情况。', `<button class="btn btn-primary btn-sm" type="button" data-action="refresh-anime">${icon('refresh')}刷新列表</button><button class="btn btn-secondary btn-sm" type="button" data-action="go-current-season">回到本季</button>`)}</div>`
          : `<section class="anime-section">
              <div class="anime-section-head">
                <div class="anime-section-title">蜜柑新番 <span class="count-pill"><span id="main-visible-count">${items.length}</span> / ${items.length}</span></div>
                <div class="anime-section-desc">带评分的是 Bangumi 已匹配条目</div>
              </div>
              ${items.length ? `<div class="anime-grid">${mainCards}</div><div class="anime-search-empty" id="main-search-empty">没有符合条件的新番，换个关键词或取消“只看已订阅”试试。</div>` : emptyHtml('tv', '蜜柑暂未收录本季条目', '仍可查看下方的 Bangumi 补充作品，或换一个季度。', '', true)}
            </section>
            ${
              extras.length
                ? `<section class="anime-section">
                    <div class="anime-section-head">
                      <div class="anime-section-title">Bangumi 补充 <span class="count-pill"><span id="extra-visible-count">${extras.length}</span> / ${extras.length}</span></div>
                      <div class="anime-section-desc">蜜柑暂无条目，可按标题关键词订阅</div>
                    </div>
                    <div class="anime-grid">${extraCards}</div>
                    <div class="anime-search-empty" id="extra-search-empty">没有符合条件的补充作品。</div>
                  </section>`
                : ''
            }`
      }
    `;
    hydrateIcons(view);
    applyAnimeFilters();
  }

  // ------------------------------------------------------------------ releases page
  function releaseMetaHtml(item) {
    const chips = [];
    if (item.subgroup) chips.push(`<span class="chip">${esc(item.subgroup)}</span>`);
    if (item.episode !== null && item.episode !== undefined) chips.push(`<span class="chip accent">第 ${esc(formatEpisode(item.episode))} 集</span>`);
    if (item.resolution) chips.push(`<span class="chip">${esc(item.resolution)}</span>`);
    if (asArray(item.languages).length) chips.push(`<span class="chip blue">${esc(asArray(item.languages).join(' / '))}</span>`);
    if (item.is_batch) chips.push('<span class="chip amber">合集</span>');
    if (item.size) chips.push(`<span class="chip">${esc(item.size)}</span>`);
    return `${chips.join('')}<span class="size">${esc(formatRelative(item.pub_date))}</span>`;
  }

  function releaseActionHtml(item) {
    const clientName = clientShortName();
    if (item.download_status === 'completed') {
      return `<button class="btn btn-sm btn-secondary" type="button" data-action="send-release" data-id="${item.id}" title="再次发送到${esc(clientName)}">${icon('check')}再次发送</button>`;
    }
    if (item.download_status === 'queued' || item.download_status === 'downloading') {
      return `<span class="chip amber">发送中…</span>`;
    }
    if (item.download_status === 'failed') {
      return `<button class="btn btn-sm btn-danger" type="button" data-action="send-release" data-id="${item.id}" title="发送到${esc(clientName)}">${icon('refresh')}重试发送</button>`;
    }
    return `<button class="btn btn-sm btn-primary" type="button" data-action="send-release" data-id="${item.id}" title="发送到${esc(clientName)}">${icon('send')}发送</button>`;
  }

  function releaseRowHtml(item) {
    return `<div class="release-row">
      ${sourceDot(item.source)}
      <div class="release-main">
        <div class="release-title" title="${esc(item.title)}">${esc(item.title)}</div>
        <div class="release-meta">${releaseMetaHtml(item)}</div>
      </div>
      <div class="release-actions">
        ${releaseActionHtml(item)}
        ${item.link ? `<a class="icon-btn small" href="${esc(item.link)}" target="_blank" rel="noopener noreferrer" title="打开原页面" aria-label="打开原页面">${icon('external')}</a>` : ''}
      </div>
    </div>`;
  }

  async function fetchReleases({ append = false } = {}) {
    const lim = state.releases.limit;
    const offset = append ? state.releases.items.length : 0;
    const params = new URLSearchParams();
    params.set('limit', String(lim));
    params.set('offset', String(offset));
    if (state.releases.source) params.set('source', state.releases.source);
    if (state.releases.q.trim()) params.set('q', state.releases.q.trim());
    const data = await api(`/api/releases?${params.toString()}`);
    state.releases.items = append ? state.releases.items.concat(asArray(data.items)) : asArray(data.items);
    state.releases.total = data.total || 0;
  }

  async function renderReleasesPage(token, { fromState = false } = {}) {
    if (!fromState) await fetchReleases({ append: false });
    if (token !== state.renderToken) return;
    const items = state.releases.items;
    const total = state.releases.total;
    const sources = [{ key: '', label: '全部' }, ...SOURCE_ORDER.map((key) => ({ key, label: sourceMeta(key).short }))];
    const activeSource = state.releases.source;
    const filtered = Boolean(state.releases.q.trim() || activeSource);
    view.innerHTML = `
      <div class="page-head">
        <div class="page-head-copy">
          <div class="eyebrow">LATEST RELEASES</div>
          <h1>最新资源</h1>
          <p>蜜柑计划、动漫花园与 Nyaa 的最新种子聚合。点击「发送」即可交给${esc(clientShortName())}下载；订阅后同类更新会自动处理。</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-secondary" type="button" data-action="refresh-feed">${icon('refresh')}刷新资源</button>
          <a class="btn btn-primary" href="#/subscriptions">${icon('bookmark')}管理订阅</a>
        </div>
      </div>

      <div class="release-toolbar">
        <div class="segmented" role="group" aria-label="按资源来源筛选">
          ${sources
            .map(
              (source) =>
                `<button class="segment ${activeSource === source.key ? 'active' : ''}" type="button" data-action="set-release-source" data-source="${source.key}">${esc(source.label)}</button>`
            )
            .join('')}
        </div>
        <form class="search-box" id="release-search-form" role="search">
          ${icon('search')}
          <input id="release-search-input" type="search" name="q" placeholder="搜索标题、字幕组…" value="${esc(state.releases.q)}" autocomplete="off" aria-label="搜索资源">
        </form>
      </div>

      <div class="panel release-panel">
        ${
          items.length
            ? `<div class="release-list">${items.map(releaseRowHtml).join('')}</div>
               <div class="release-foot">
                 <span>共 ${total} 条资源${filtered ? '（已筛选）' : ''} · 点击发送会直接交给${esc(clientShortName())}</span>
                 ${items.length < total ? `<button class="btn btn-secondary btn-sm" type="button" data-action="load-more-releases">${icon('chevron-down')}加载更多</button>` : `<span>已经到底了</span>`}
               </div>`
            : filtered
              ? emptyHtml('search', '没有找到匹配的资源', '换个关键词，或清空筛选条件后再试。', `<button class="btn btn-secondary btn-sm" type="button" data-action="clear-release-filters">清除筛选</button>`)
              : emptyHtml('rss', '还没有资源', '点击「刷新资源」同步蜜柑计划、动漫花园和 Nyaa 的最新更新。', `<button class="btn btn-primary btn-sm" type="button" data-action="refresh-feed">${icon('refresh')}刷新资源</button>`)
        }
      </div>
    `;
    hydrateIcons(view);
  }

  // ------------------------------------------------------------------ subscriptions page
  function subscriptionCardHtml(sub) {
    const sources = asArray(sub.sources);
    const keywords = sub.keyword || '';
    const active = Boolean(sub.active);
    const auto = Boolean(sub.auto_download);
    const pending = Number(sub.pending_count) || 0;
    const failed = Number(sub.failed_count) || 0;
    const lastChecked = sub.last_checked ? formatRelative(sub.last_checked) : '尚未检查';
    const linked = Boolean(sub.mikan_id);
    const subId = sub.id;
    return `<article class="sub-card ${active ? '' : 'inactive'}" data-sub-id="${subId}" data-action="open-episodes" data-id="${subId}" tabindex="0" role="button" aria-label="查看《${esc(sub.title)}》的剧集列表">
      <div class="sub-head">
        <div class="sub-cover">${coverHtml(sub.cover, sub.title)}</div>
        <div class="sub-head-main">
          <div class="sub-title-row">
            <h3 class="sub-title">${esc(sub.title)}</h3>
            <div class="sub-actions-top">
              <button class="icon-btn small" type="button" data-action="edit-subscription" data-id="${subId}" aria-label="编辑订阅" title="编辑订阅">${icon('edit')}</button>
              <button class="icon-btn small danger" type="button" data-action="delete-subscription" data-id="${subId}" aria-label="删除订阅" title="删除订阅">${icon('trash')}</button>
            </div>
          </div>
          <div class="sub-tags">
            ${linked ? `<span class="chip accent">蜜柑 #${esc(sub.mikan_id)}</span>` : '<span class="chip">关键词订阅</span>'}
            ${sources.map((source) => `<span class="src-badge src-${esc(source)}">${esc(sourceMeta(source).short)}</span>`).join('')}
            ${pending ? `<span class="chip amber">${pending} 个发送中</span>` : ''}
            ${failed ? `<span class="chip red">${failed} 个发送失败</span>` : ''}
            ${!active ? '<span class="chip">已暂停</span>' : ''}
          </div>
          ${keywords ? `<div class="sub-keywords"><b>关键词</b> · ${esc(keywords)}</div>` : ''}
        </div>
      </div>

      <div class="sub-filter-line">${icon('filter')}<span>${esc(sub.filter_summary || '暂无筛选条件')}</span></div>
      ${sub.last_error ? `<div class="sub-error">${icon('alert')}<span>${esc(sub.last_error)}</span></div>` : ''}

      <div class="sub-stats">
        <div class="sub-stat"><span class="num">${Number(sub.matched_count) || 0}</span><span class="lbl">已匹配</span></div>
        <div class="sub-stat"><span class="num">${Number(sub.downloaded_count) || 0}</span><span class="lbl">已发送</span></div>
        <div class="sub-stat"><span class="num small">${esc(lastChecked)}</span><span class="lbl">上次检查</span></div>
      </div>

      <div class="sub-footer">
        <button class="btn btn-sm btn-primary" type="button" data-action="open-episodes" data-id="${subId}">${icon('play')}查看剧集</button>
        <button class="btn btn-sm btn-secondary" type="button" data-action="check-subscription" data-id="${subId}" ${active ? '' : 'disabled'}>${icon('refresh')}立即检查</button>
        <span class="spacer"></span>
        <button class="toggle-pill accent ${auto ? 'on' : ''}" type="button" data-action="toggle-sub-auto" data-id="${subId}" aria-pressed="${auto}" title="切换新剧集自动发送">自动下载</button>
        <button class="toggle-pill ${active ? 'on' : ''}" type="button" data-action="toggle-sub-active" data-id="${subId}" aria-pressed="${active}" title="切换订阅启用状态">${active ? '启用中' : '已暂停'}</button>
      </div>
    </article>`;
  }

  async function renderSubscriptionsPage(token) {
    const data = await api('/api/subscriptions');
    if (token !== state.renderToken) return;
    const subs = asArray(data.items);
    state.subs = subs;
    const active = subs.filter((sub) => sub.active).length;
    const auto = subs.filter((sub) => sub.active && sub.auto_download).length;
    view.innerHTML = `
      <div class="page-head">
        <div class="page-head-copy">
          <div class="eyebrow">MY SUBSCRIPTIONS</div>
          <h1>我的订阅</h1>
          <p>点击订阅卡片查看剧集列表并发送下载；新一集出现时也会自动发送到${esc(clientShortName())}。</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary" type="button" data-action="new-subscription">${icon('plus')}新增订阅</button>
        </div>
      </div>
      ${
        subs.length === 0
          ? `<div class="panel">${emptyHtml(
              'bookmark',
              '还没有订阅',
              '去新番列表挑一部喜欢的作品，或者在订阅里配置关键词。订阅之后，新一集出现时会自动发送到下载客户端；点开订阅卡片可查看剧集列表手动下载。',
              `<a class="btn btn-primary" href="#/anime">${icon('tv')}去挑番</a><button class="btn btn-secondary" type="button" data-action="new-subscription">${icon('plus')}手动关键词订阅</button>`
            )}</div>`
          : `<div class="subs-summary">
               <span class="chip accent">共 ${subs.length} 个订阅</span>
               <span class="chip green">${active} 个启用中</span>
               <span class="chip">${auto} 个自动下载</span>
             </div>
             <div class="subs-grid">${subs.map(subscriptionCardHtml).join('')}</div>`
      }
    `;
    hydrateIcons(view);
    updateShell();
  }

  // ------------------------------------------------------------------ episode list modal
  function clientChipHtml(client) {
    if (client && client.available) {
      return `<span class="chip green">${icon('send')}发送到 ${esc(client.name)}</span>`;
    }
    return `<span class="chip red">${icon('alert')}未检测到下载客户端</span>`;
  }

  function episodeVersionLabel(release) {
    const bits = [];
    if (release.subgroup) bits.push(release.subgroup);
    else bits.push(sourceMeta(release.source).short);
    if (release.resolution) bits.push(release.resolution);
    if (asArray(release.languages).length) bits.push(asArray(release.languages).join('/'));
    if (release.size) bits.push(release.size);
    return bits.join(' · ');
  }

  function episodeMetaHtml(release) {
    const chips = [];
    if (release.subgroup) chips.push(`<span class="chip">${esc(release.subgroup)}</span>`);
    else chips.push(sourceBadge(release.source));
    if (release.resolution) chips.push(`<span class="chip">${esc(release.resolution)}</span>`);
    if (asArray(release.languages).length) chips.push(`<span class="chip blue">${esc(asArray(release.languages).join(' / '))}</span>`);
    if (release.size) chips.push(`<span class="chip">${esc(release.size)}</span>`);
    return chips.join('');
  }

  function episodeRowHtml(group, clientAvailable) {
    const releases = asArray(group.releases);
    if (!releases.length) return '';
    const best = releases[0];
    const sent = Boolean(group.sent);
    const isEpisode = group.kind === 'episode';
    const numberHtml = isEpisode
      ? `<span class="episode-num">${esc(formatEpisode(group.episode))}</span><span class="episode-num-label">集</span>`
      : `<span class="episode-other-icon">${icon('file')}</span>`;
    const options = releases
      .map(
        (release, index) =>
          `<option value="${release.id}" ${index === 0 ? 'selected' : ''} data-title="${esc(release.title)}" data-subgroup="${esc(release.subgroup || '')}" data-resolution="${esc(release.resolution || '')}" data-languages="${esc(asArray(release.languages).join(' / '))}" data-size="${esc(release.size || '')}" data-source="${esc(release.source || '')}">${esc(episodeVersionLabel(release))}${release.send_status === 'completed' ? ' · 已发送' : ''}</option>`
      )
      .join('');
    const buttonTitle = clientAvailable ? '发送到下载客户端' : '请先在设置中配置迅雷或 BitComet';
    return `<div class="episode-row" data-episode-row data-default-release="${best.id}">
      <div class="episode-number ${isEpisode ? '' : 'other'}">${numberHtml}</div>
      <div class="episode-main">
        <div class="episode-head">
          <span class="episode-label">${esc(group.label)}</span>
          ${sent ? `<span class="chip green">${icon('check')}已发送</span>` : ''}
        </div>
        <div class="episode-title" title="${esc(best.title)}">${esc(best.title)}</div>
        <div class="episode-meta">${episodeMetaHtml(best)}</div>
        ${releases.length > 1 ? `<select class="select episode-select" aria-label="${esc(group.label)} 版本">${options}</select>` : ''}
      </div>
      <div class="episode-action">
        <button class="btn btn-sm btn-primary" type="button" data-action="send-episode" ${clientAvailable ? '' : 'disabled'} title="${esc(buttonTitle)}">${icon('send')}下载</button>
      </div>
    </div>`;
  }

  function episodeModalBodyHtml(payload) {
    const client = payload.client || downloadClient();
    const episodes = asArray(payload.episodes);
    const other = asArray(payload.other);
    const pending = Boolean(payload.pending);
    const message = payload.message || '';
    const clientName = client.available ? client.name : '下载客户端';
    const settingsHint = client.available
      ? ''
      : ` <span class="episode-client-warning">请先在<a href="#/settings" data-action="episode-go-settings">设置</a>中选择迅雷或 BitComet。</span>`;
    const toolbar = `<div class="episode-toolbar">
      <div class="episode-toolbar-info">
        <span class="chip accent">${episodes.length ? `${episodes.length} 集` : '剧集列表'}</span>
        ${clientChipHtml(client)}
      </div>
      <div class="episode-toolbar-actions">
        <a class="btn btn-sm btn-secondary" href="#/settings" data-action="episode-go-settings">${icon('settings')}客户端设置</a>
        <button class="btn btn-sm btn-secondary" type="button" data-action="refresh-episodes">${icon('refresh')}刷新剧集</button>
      </div>
    </div>`;

    if (!episodes.length && !other.length) {
      if (pending) {
        return `<div class="episode-loading"><i class="spinner"></i><span>正在同步这个订阅的剧集列表…</span></div>
          <div class="episode-skeleton">${Array.from({ length: 5 }).map(() => '<div class="skeleton" style="height:76px;border-radius:14px"></div>').join('')}</div>`;
      }
      return `${toolbar}${emptyHtml('tv', '还没有剧集数据', esc(message || '订阅检查完成后，这里会出现可下载的剧集。'), `<button class="btn btn-primary btn-sm" type="button" data-action="refresh-episodes">${icon('refresh')}刷新剧集</button>`)}`;
    }

    const rows = episodes.map((group) => episodeRowHtml(group, client.available)).join('');
    const otherRows = other.map((group) => episodeRowHtml(group, client.available)).join('');
    const note = `<div class="episode-footnote">${icon('info')}<span>下载会直接交给${esc(clientName)}处理，保存位置和下载进度请在客户端查看。${settingsHint}</span></div>`;
    return `${toolbar}
      ${pending ? `<div class="form-note">${icon('info')}<span>${esc(message || '正在同步这个订阅的剧集列表…')}</span></div>` : ''}
      ${message && !pending ? `<div class="form-note">${icon('info')}<span>${esc(message)}</span></div>` : ''}
      ${rows ? `<div class="episode-list">${rows}</div>` : `<div class="episode-empty-note">没有按集划分的剧集，下面是找到的合集或特别篇资源。</div>`}
      ${otherRows ? `<details class="episode-other"><summary>合集 / 特别篇 / 其他资源 <span>${other.length}</span></summary><div class="episode-other-list">${otherRows}</div></details>` : ''}
      ${note}`;
  }

  function setEpisodeModalBody(html) {
    const body = document.getElementById('episode-modal-body');
    if (!body) return;
    body.innerHTML = html;
    hydrateIcons(body);
  }

  function stopEpisodePolling() {
    if (state.episodeModal.pollTimer) {
      clearTimeout(state.episodeModal.pollTimer);
      state.episodeModal.pollTimer = null;
    }
  }

  async function loadEpisodeModal(subId, token, { showSkeleton = false, preserveScroll = false } = {}) {
    if (!state.modalOpen || String(state.episodeModal.subId) !== String(subId) || state.episodeModal.token !== token) {
      return;
    }
    if (showSkeleton) {
      setEpisodeModalBody(`<div class="episode-loading"><i class="spinner"></i><span>正在读取剧集列表…</span></div>
        <div class="episode-skeleton">${Array.from({ length: 5 }).map(() => '<div class="skeleton" style="height:76px;border-radius:14px"></div>').join('')}</div>`);
    }
    let payload;
    try {
      payload = await api(`/api/subscriptions/${encodeURIComponent(subId)}/episodes`, { timeout: 30000 });
    } catch (error) {
      if (!state.modalOpen || String(state.episodeModal.subId) !== String(subId) || state.episodeModal.token !== token) return;
      setEpisodeModalBody(`${episodeModalBodyHtml({ episodes: [], other: [], client: downloadClient(), message: '' })}
        <div class="form-note episode-error">${icon('alert')}<span>${esc(error.message || '读取剧集列表失败')}</span></div>`);
      return;
    }
    if (!state.modalOpen || String(state.episodeModal.subId) !== String(subId) || state.episodeModal.token !== token) return;
    const body = document.getElementById('episode-modal-body');
    const scrollTop = body ? body.scrollTop : 0;
    setEpisodeModalBody(episodeModalBodyHtml(payload));
    if (preserveScroll && body) body.scrollTop = scrollTop;
    if (payload.pending) {
      state.episodeModal.pollTries = (state.episodeModal.pollTries || 0) + 1;
      if (state.episodeModal.pollTries <= 40) {
        stopEpisodePolling();
        state.episodeModal.pollTimer = setTimeout(() => {
          if (state.modalOpen && state.episodeModal.subId === String(subId) && state.episodeModal.token === token) {
            loadEpisodeModal(subId, token, { preserveScroll: true });
          }
        }, 1500);
      }
    } else {
      stopEpisodePolling();
    }
  }

  function startEpisodeModalLoad(subId, { showSkeleton = true, preserveScroll = false } = {}) {
    stopEpisodePolling();
    state.episodeModal.token += 1;
    state.episodeModal.subId = String(subId);
    state.episodeModal.pollTries = 0;
    const token = state.episodeModal.token;
    loadEpisodeModal(subId, token, { showSkeleton, preserveScroll });
  }

  async function openEpisodeModal(subId) {
    const sub = await findSubscription(subId);
    if (!sub) {
      showToast('订阅不存在，可能已被删除', 'error');
      return;
    }
    stopEpisodePolling();
    state.episodeModal.token += 1;
    state.episodeModal.subId = String(subId);
    state.episodeModal.pollTries = 0;
    const token = state.episodeModal.token;
    state.modalLastFocus = document.activeElement;
    modalRoot.innerHTML = `<div class="modal-backdrop"><div class="modal modal-wide episode-modal" role="dialog" aria-modal="true" aria-labelledby="episode-modal-title" data-subscription-id="${subId}">
      <div class="modal-head">
        <div class="modal-head-copy">
          <h2 id="episode-modal-title">${esc(sub.title)}</h2>
          <p>剧集列表 · 选择集数和版本，点击下载即可发送到下载客户端。</p>
        </div>
        <button class="icon-btn" type="button" data-action="close-modal" aria-label="关闭">${icon('x')}</button>
      </div>
      <div class="modal-body episode-modal-body" id="episode-modal-body">
        <div class="episode-loading"><i class="spinner"></i><span>正在读取剧集列表…</span></div>
      </div>
    </div></div>`;
    state.modalOpen = true;
    document.body.classList.add('modal-open');
    hydrateIcons(modalRoot);
    const focusTarget = modalRoot.querySelector('[data-action="close-modal"]');
    if (focusTarget) setTimeout(() => focusTarget.focus({ preventScroll: true }), 40);
    loadEpisodeModal(subId, token, { showSkeleton: true });
  }

  // ------------------------------------------------------------------ settings page
  function option(value, label, current) {
    return `<option value="${esc(value)}" ${String(value) === String(current) ? 'selected' : ''}>${esc(label)}</option>`;
  }

  function optionsWithCurrent(base, current, suffix = '') {
    const values = base.map(String);
    if (!values.includes(String(current))) values.push(String(current));
    values.sort((a, b) => Number(a) - Number(b));
    return values.map((value) => option(value, `${value} 分钟${suffix}`, current)).join('');
  }

  function settingsSourceRow(source, enabled) {
    const meta = sourceMeta(source);
    const status = sourceStatusText(source);
    return `<div class="source-row">
      <div class="source-row-left">${sourceDot(source)}<span>${esc(meta.name)}${enabled ? '' : ' · 未启用'}</span></div>
      <span class="status-line" title="${esc(status.title)}"><i class="status-dot ${status.dot}"></i>${esc(status.text)}</span>
    </div>`;
  }

  function testResultsHtml() {
    const results = state.settingsTestResults;
    if (!results) return '';
    return `<div class="test-results">${results
      .map(
        (result) =>
          `<div class="test-result ${result.ok ? 'ok' : 'bad'}"><i class="status-dot ${result.ok ? 'ok' : 'bad'}"></i><div><strong>${esc(result.name)}</strong><span class="msg">${esc(result.message)}</span></div></div>`
      )
      .join('')}</div>`;
  }

  function clientDetectionHtml(client) {
    const detected = (client && client.detected) || {};
    const rows = ['thunder', 'bitcomet']
      .map((key) => {
        const info = detected[key] || {};
        const name = key === 'thunder' ? '迅雷' : 'BitComet';
        return `<div class="client-detect-row">
          <span class="client-detect-name">${esc(name)}</span>
          <span class="client-detect-state ${info.found ? 'ok' : ''}">${info.found ? '已检测到' : '未检测到'}</span>
          <span class="client-detect-path" title="${esc(info.path || '')}">${esc(info.path || '—')}</span>
        </div>`;
      })
      .join('');
    const current = client && client.available
      ? `当前使用：${esc(client.name)} · ${esc(client.path)}`
      : `当前不可用：${esc((client && client.error) || '未检测到下载客户端')}`;
    return `<div class="client-detect">${rows}<div class="client-detect-current ${client && client.available ? 'ok' : 'bad'}">${current}</div></div>`;
  }

  async function renderSettingsPage(token) {
    const [data, st] = await Promise.all([api('/api/settings'), api('/api/status')]);
    if (token !== state.renderToken) return;
    state.settingsData = data;
    applyStatus(st, { allowRerender: false });
    const settings = data.settings || {};
    const sources = data.sources || {};
    const clientInfo = data.client || st.client || downloadClient();
    const detected = clientInfo.detected || {};
    const enabledSources = asArray(settings.enabled_sources);
    const scheduler = st.scheduler || {};
    const counts = st.counts || {};
    const sourceOptions = SOURCE_ORDER.map((source) => ({
      key: source,
      ...(sources[source] || SOURCE_FALLBACK[source]),
    }));
    const sourceStatusRows = sourceOptions.map((source) => settingsSourceRow(source.key, enabledSources.includes(source.key))).join('');
    const sourceChecks = sourceOptions
      .map((source) => checkChip('enabled_sources', source.key, enabledSources.includes(source.key), source.name, { cls: 'src-chip' }))
      .join('');
    const nextCheck = st.scheduler && st.scheduler.enabled ? (st.scheduler.next_sub_run ? formatClock(st.scheduler.next_sub_run) : '等待调度') : '已暂停';
    view.innerHTML = `
      <div class="page-head">
        <div class="page-head-copy">
          <div class="eyebrow">SETTINGS</div>
          <h1>设置</h1>
          <p>调整自动检查频率、下载来源、下载客户端和网络代理。修改后立即生效，后台调度会自动按新设置运行。</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary" type="submit" form="settings-form">${icon('check')}保存设置</button>
        </div>
      </div>

      <form id="settings-form" autocomplete="off">
        <div class="form-error" id="settings-error"></div>
        <div class="settings-layout">
          <div class="stack">
            <section class="panel settings-panel">
              <div class="settings-panel-head">
                <span class="head-icon">${icon('refresh')}</span>
                <div><h2>自动补番</h2><p>后台会按设定的间隔检查订阅并同步最新资源。</p></div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>启用自动检查</strong><span>关闭后只保留手动操作，后台不再自动运行。</span></div>
                <div class="setting-control">${switchHtml('scheduler_enabled', Boolean(settings.scheduler_enabled), 'aria-label="启用自动检查"')}</div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>订阅检查间隔</strong><span>多久检查一次所有启用中的订阅。</span></div>
                <div class="setting-control"><select class="select" name="poll_interval_minutes" aria-label="订阅检查间隔">${optionsWithCurrent([5, 10, 15, 30, 60, 120], settings.poll_interval_minutes)}</select></div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>资源列表刷新间隔</strong><span>多久同步一次各资源站点的最新 RSS。</span></div>
                <div class="setting-control"><select class="select" name="feed_refresh_minutes" aria-label="资源刷新间隔">${optionsWithCurrent([15, 30, 60, 120, 240], settings.feed_refresh_minutes)}</select></div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>自动下载总开关</strong><span>关闭后仍会匹配并记录新资源，但不会自动发送到下载客户端。</span></div>
                <div class="setting-control">${switchHtml('auto_download', Boolean(settings.auto_download), 'aria-label="自动下载总开关"')}</div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>订阅时补全最近剧集</strong><span>新订阅最多自动补全多少个已更新剧集；单个订阅也可以在创建时关闭补全。</span></div>
                <div class="setting-control"><input class="input" style="width:96px" type="number" name="max_backfill_episodes" min="1" max="200" value="${Number(settings.max_backfill_episodes) || 24}" aria-label="补全剧集数量"></div>
              </div>
              <div class="setting-row">
                <div class="setting-copy"><strong>使用 Bangumi 资料</strong><span>为新番列表补充中文译名、评分和简介。关闭后新番列表只显示蜜柑条目。</span></div>
                <div class="setting-control">${switchHtml('bgm_enrich', Boolean(settings.bgm_enrich), 'aria-label="使用 Bangumi 资料"')}</div>
              </div>
            </section>

            <section class="panel settings-panel">
              <div class="settings-panel-head">
                <span class="head-icon">${icon('rss')}</span>
                <div><h2>资源来源</h2><p>只抓取勾选的来源；订阅中单独选择的来源也受到这里限制。</p></div>
              </div>
              <div class="source-checks">${sourceChecks}</div>
              <div class="setting-hint">蜜柑计划适合中文番剧，动漫花园资源丰富，Nyaa 以国际资源为主。至少保留一个来源。</div>
            </section>

            <section class="panel settings-panel">
              <div class="settings-panel-head">
                <span class="head-icon">${icon('send')}</span>
                <div><h2>下载客户端</h2><p>新剧集和手动下载都会直接交给迅雷或 BitComet，页面不再展示种子文件。</p></div>
              </div>
              <div class="setting-row network-row">
                <div class="setting-copy"><strong>下载客户端</strong><span>“自动”会优先选择已安装的迅雷，其次选择 BitComet。</span></div>
                <div class="setting-control wide">
                  <select class="select" name="download_client" aria-label="下载客户端">
                    ${option('auto', '自动（优先迅雷）', settings.download_client || 'auto')}
                    ${option('thunder', `迅雷${detected.thunder && detected.thunder.found ? ' · 已检测到' : ''}`, settings.download_client || 'auto')}
                    ${option('bitcomet', `BitComet${detected.bitcomet && detected.bitcomet.found ? ' · 已检测到' : ''}`, settings.download_client || 'auto')}
                  </select>
                </div>
              </div>
              <div class="setting-row network-row">
                <div class="setting-copy"><strong>客户端程序路径</strong><span>可选。留空时自动检测；如果装在非默认位置，可填写 Thunder.exe 或 BitComet.exe 的完整路径。</span></div>
                <div class="setting-control wide"><input class="input input-mono" type="text" name="client_path" value="${esc(settings.client_path || '')}" placeholder="留空自动检测" aria-label="客户端程序路径" spellcheck="false"></div>
              </div>
              <div class="setting-hint" style="margin-top:12px">客户端检测：</div>
              ${clientDetectionHtml(clientInfo)}
              <div class="setting-hint">支持迅雷（Thunder.exe）和 BitComet。保存后新剧集会自动发送；修改客户端后无需重启程序。</div>
            </section>

            <section class="panel settings-panel">
              <div class="settings-panel-head">
                <span class="head-icon">${icon('globe')}</span>
                <div><h2>网络代理</h2><p>访问蜜柑计划、动漫花园、Nyaa 和 Bangumi 时使用的网络方式。</p></div>
              </div>
              <div class="setting-row network-row">
                <div class="setting-copy"><strong>代理模式</strong><span>自动模式会读取环境变量或 Windows 系统代理设置。</span></div>
                <div class="setting-control wide">
                  <select class="select" name="proxy_mode" aria-label="代理模式">
                    ${option('auto', '自动（系统代理）', settings.proxy_mode)}
                    ${option('direct', '直连', settings.proxy_mode)}
                    ${option('custom', '自定义代理', settings.proxy_mode)}
                  </select>
                </div>
              </div>
              <div class="setting-row network-row">
                <div class="setting-copy"><strong>自定义代理地址</strong><span>仅在“自定义代理”时生效，例如 <span class="input-mono">http://127.0.0.1:7890</span>。</span></div>
                <div class="setting-control wide"><input class="input input-mono" id="proxy-url-input" type="text" name="proxy_url" value="${esc(settings.proxy_url || '')}" placeholder="http://127.0.0.1:7890" ${settings.proxy_mode === 'custom' ? '' : 'disabled'} aria-label="自定义代理地址" spellcheck="false"></div>
              </div>
              <div class="setting-hint">当前网络：${esc(settings.proxy_label || '—')}。如果资源总是同步失败，可以先在这里测试资源源连接。</div>
            </section>
          </div>

          <div class="stack">
            <section class="panel side-panel">
              <h2>${icon('activity')}运行状态</h2>
              <div class="info-list">
                <div class="info-row"><span class="k">调度器</span><span class="v">${scheduler.thread_alive ? (scheduler.enabled ? '运行中' : '已暂停') : '未运行'}</span></div>
                <div class="info-row"><span class="k">当前任务</span><span class="v">${esc(scheduler.current || (scheduler.busy ? '处理中' : '空闲'))}</span></div>
                <div class="info-row"><span class="k">下次检查</span><span class="v">${esc(nextCheck)}</span></div>
                <div class="info-row"><span class="k">上次检查</span><span class="v">${st.scheduler.last_sub_run ? esc(formatRelative(st.scheduler.last_sub_run)) : '尚未运行'}</span></div>
                <div class="info-row"><span class="k">上次资源同步</span><span class="v">${st.scheduler.last_feed_run ? esc(formatRelative(st.scheduler.last_feed_run)) : '尚未运行'}</span></div>
                <div class="info-row"><span class="k">订阅 / 启用</span><span class="v">${counts.subscriptions.total} / ${counts.subscriptions.active}</span></div>
                <div class="info-row"><span class="k">下载客户端</span><span class="v">${clientInfo.available ? esc(clientInfo.name) : '未连接'}</span></div>
                <div class="info-row"><span class="k">已发送任务</span><span class="v">${counts.downloads.completed} 个</span></div>
              </div>
            </section>

            <section class="panel side-panel">
              <h2>${icon('rss')}资源源状态</h2>
              <div class="source-status">${sourceStatusRows}</div>
              <div class="mt-14"><button class="btn btn-secondary btn-sm btn-block" type="button" data-action="test-sources">${icon('activity')}测试资源源连接</button></div>
              ${testResultsHtml()}
              <div class="setting-hint">测试会实际请求每个已启用来源的 RSS，可能需要几秒钟。</div>
            </section>

            <section class="panel side-panel">
              <h2>${icon('info')}关于补番计划</h2>
              <div class="about-brand">
                <span class="brand-mark"><svg viewBox="0 0 48 48" aria-hidden="true"><defs><linearGradient id="aboutGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#987dff"/><stop offset=".55" stop-color="#7b6cff"/><stop offset="1" stop-color="#ff7ba6"/></linearGradient></defs><rect width="48" height="48" rx="14" fill="url(#aboutGrad)"/><path d="M19.2 14.6v18.8L33.4 24 19.2 14.6Z" fill="#fff"/></svg></span>
                <div><strong>补番计划 v1.0.0</strong><span>AUTO ANIME</span></div>
              </div>
              <p class="about-text">一个本地运行的新番订阅与自动追番工具。下载任务交给迅雷或 BitComet 处理，数据与订阅记录保存在本机 SQLite 数据库；程序只监听本机地址。</p>
              <div class="info-row" style="margin-top:10px"><span class="k">数据目录</span><span class="v mono">${esc(data.paths.data)}</span></div>
              <div class="info-row"><span class="k">下载客户端</span><span class="v mono">${esc(clientInfo.available ? clientInfo.path : (clientInfo.error || '未检测到'))}</span></div>
              <div class="info-row"><span class="k">当前地址</span><span class="v mono">${esc(location.origin)}</span></div>
            </section>
          </div>
        </div>
        <div class="settings-actions">
          <span class="hint">保存后自动检查会按新间隔重新排程；修改网络设置会立即使用新的连接方式。</span>
          <button class="btn btn-primary" type="submit">${icon('check')}保存设置</button>
        </div>
      </form>
    `;
    hydrateIcons(view);
  }

  // ------------------------------------------------------------------ subscription modal
  function subscriptionDefaultsForItem(item) {
    const enabled = sourceOrder();
    let sources = enabled.slice();
    if (item.mikan_id) sources = enabled.includes('mikan') ? ['mikan'] : enabled.slice();
    const aliases = [];
    for (const value of [item.title, item.title_original]) {
      if (value && !aliases.includes(value)) aliases.push(value);
    }
    return {
      title: item.title || '',
      keyword: aliases.join(', '),
      mikan_id: item.mikan_id || '',
      cover: item.cover || '',
      sources,
      resolutions: DEFAULT_RESOLUTIONS.slice(),
      languages: DEFAULT_LANGUAGES.slice(),
      preferred_groups: [],
      exclude_keywords: [],
      auto_download: true,
      active: true,
      one_per_episode: true,
      allow_batch: false,
      backfill: true,
    };
  }

  function openSubscriptionModal({ sub = null, item = null } = {}) {
    const editing = Boolean(sub);
    const values = editing
      ? {
          title: sub.title || '',
          keyword: sub.keyword || '',
          mikan_id: sub.mikan_id || '',
          cover: sub.cover || '',
          sources: asArray(sub.sources),
          resolutions: asArray(sub.resolutions),
          languages: asArray(sub.languages),
          preferred_groups: asArray(sub.preferred_groups),
          exclude_keywords: asArray(sub.exclude_keywords),
          auto_download: Boolean(sub.auto_download),
          active: Boolean(sub.active),
          one_per_episode: Boolean(sub.one_per_episode),
          allow_batch: Boolean(sub.allow_batch),
          backfill: Boolean(sub.backfill),
        }
      : item
        ? { ...subscriptionDefaultsForItem(item), id: null }
        : {
            title: '',
            keyword: '',
            mikan_id: '',
            cover: '',
            sources: sourceOrder(),
            resolutions: DEFAULT_RESOLUTIONS.slice(),
            languages: DEFAULT_LANGUAGES.slice(),
            preferred_groups: [],
            exclude_keywords: [],
            auto_download: true,
            active: true,
            one_per_episode: true,
            allow_batch: false,
            backfill: true,
          };
    if (!values.sources.length) values.sources = sourceOrder();
    const enabledGlobally = sourceOrder();
    const sourceOptions = SOURCE_ORDER.map((source) => ({
      key: source,
      name: sourceMeta(source).name,
    }));
    const sourceChecks = sourceOptions
      .map((source) => {
        const enabled = enabledGlobally.includes(source.key);
        const checked = values.sources.includes(source.key);
        const label = `${source.name}${enabled ? '' : '（已停用）'}`;
        return `<label class="check-chip src-chip ${checked && !enabled ? 'is-disabled' : ''}"><input type="checkbox" name="sources" value="${esc(source.key)}" ${checked ? 'checked' : ''} ${!enabled && !checked ? 'disabled' : ''}><span>${esc(label)}</span></label>`;
      })
      .join('');
    const resolutionChecks = ['1080p', '4K', '720p', '480p']
      .map((value) => checkChip('resolutions', value, values.resolutions.includes(value), value))
      .join('');
    const languageChecks = ['简体', '繁体', '双语', '日语']
      .map((value) => checkChip('languages', value, values.languages.includes(value), value))
      .join('');
    const advancedOpen =
      editing &&
      (values.preferred_groups.length ||
        values.exclude_keywords.length ||
        values.allow_batch ||
        !values.one_per_episode ||
        values.resolutions.join(',') !== DEFAULT_RESOLUTIONS.join(',') ||
        values.languages.join(',') !== DEFAULT_LANGUAGES.join(','));
    const modal = `<div class="modal modal-wide" role="dialog" aria-modal="true" aria-labelledby="sub-modal-title">
      <div class="modal-head">
        <div class="modal-head-copy">
          <h2 id="sub-modal-title">${editing ? '编辑订阅' : '新增订阅'}</h2>
          <p>${editing ? '调整这个订阅的匹配条件和自动下载行为。' : '从新番页进入会自动关联蜜柑条目；关键词订阅则按标题匹配多个来源。'}</p>
        </div>
        <button class="icon-btn" type="button" data-action="close-modal" aria-label="关闭">${icon('x')}</button>
      </div>
      <form id="sub-form" data-mode="${editing ? 'edit' : 'create'}" autocomplete="off">
        <input type="hidden" name="subscription_id" value="${editing ? sub.id : ''}">
        <input type="hidden" name="cover" value="${esc(values.cover)}">
        <div class="modal-body">
          <div class="form-error" id="sub-form-error"></div>
          <div class="form-section">
            <div class="form-section-title">基本信息</div>
            <div class="field-grid">
              <div class="field">
                <label for="sub-title">订阅标题 <span class="text-danger">*</span></label>
                <input class="input" id="sub-title" name="title" type="text" maxlength="200" value="${esc(values.title)}" placeholder="例如：葬送的芙莉莲" required data-autofocus>
              </div>
              <div class="field">
                <label for="sub-keyword">标题关键词</label>
                <input class="input" id="sub-keyword" name="keyword" type="text" maxlength="500" value="${esc(values.keyword)}" placeholder="多个别名用逗号分隔">
                <span class="hint">蜜柑条目会优先使用番剧 RSS；其他来源按这里的别名搜索。</span>
              </div>
            </div>
            <div class="form-section" style="margin-top:14px;padding-top:14px">
              <div class="field">
                <label for="sub-mikan-id">蜜柑条目 ID（可选）</label>
                <input class="input input-mono" id="sub-mikan-id" name="mikan_id" type="text" inputmode="numeric" value="${esc(values.mikan_id)}" placeholder="从新番页订阅会自动填入">
                <span class="hint">填写后会直接订阅蜜柑计划该条目的番剧 RSS，更新更精准。留空则作为关键词订阅。</span>
              </div>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-title">资源来源</div>
            <div class="chip-checks">${sourceChecks}</div>
            <div class="hint" style="margin-top:8px">多个来源会按每集去重，优先选择字幕组、语言和清晰度更合适的版本。</div>
          </div>

          <div class="form-section">
            <div class="form-section-title">自动下载</div>
            <div class="form-box">
              ${switchRow('auto_download', values.auto_download, '自动下载新剧集', '匹配到新资源时自动发送到迅雷 / BitComet。关闭后只记录匹配。')}
              ${editing ? switchRow('active', values.active, '启用这个订阅', '暂停后后台检查会跳过它，但会保留全部历史配置。') : ''}
              ${editing ? '' : switchRow('backfill', values.backfill, '订阅后立即补全最近剧集', '最多补全设置中规定数量的最近剧集，之后的新更新始终会检查。')}
            </div>
          </div>

          <details class="advanced" ${advancedOpen ? 'open' : ''}>
            <summary>高级筛选 <small>分辨率 · 字幕 · 字幕组 · 合集</small></summary>
            <div class="advanced-body">
              <div class="field">
                <span class="field-label">分辨率</span>
                <div class="chip-checks">${resolutionChecks}</div>
                <span class="hint">都不勾选表示不限分辨率。标题中未标注分辨率的资源不会被这一项排除。</span>
              </div>
              <div class="field">
                <span class="field-label">字幕 / 语言</span>
                <div class="chip-checks">${languageChecks}</div>
                <span class="hint">标题中未识别到字幕信息的资源会被排除。都不勾选表示不限。</span>
              </div>
              <div class="field-grid">
                <div class="field">
                  <label for="sub-preferred-groups">偏好字幕组</label>
                  <input class="input" id="sub-preferred-groups" name="preferred_groups" type="text" value="${esc(values.preferred_groups.join(', '))}" placeholder="例如：LoliHouse, 喵萌奶茶屋">
                  <span class="hint">多个用逗号分隔；填写后只保留标题包含这些名字的资源。</span>
                </div>
                <div class="field">
                  <label for="sub-exclude-keywords">排除关键词</label>
                  <input class="input" id="sub-exclude-keywords" name="exclude_keywords" type="text" value="${esc(values.exclude_keywords.join(', '))}" placeholder="例如：合集, 全集, OST">
                  <span class="hint">标题包含任意词时跳过，多个用逗号分隔。</span>
                </div>
              </div>
              <div class="switch-row" style="margin-top:14px">
                <div class="switch-row-copy"><strong>每集只下载一个版本</strong><span>同一个订阅中，同一集只自动保存最先匹配的合适版本。</span></div>
                ${switchHtml('one_per_episode', values.one_per_episode, 'aria-label="每集只下载一个版本"')}
              </div>
              <div class="switch-row">
                <div class="switch-row-copy"><strong>包含合集 / 批量包</strong><span>允许标题中带全集、合集或集数范围（如 01-12）的资源。</span></div>
                ${switchHtml('allow_batch', values.allow_batch, 'aria-label="包含合集"')}
              </div>
            </div>
          </details>
        </div>
        <div class="modal-foot">
          <button class="btn btn-secondary" type="button" data-action="close-modal">取消</button>
          <button class="btn btn-primary" type="submit" id="sub-submit-button">${icon('check')}${editing ? '保存修改' : '创建订阅'}</button>
        </div>
      </form>
    </div>`;
    openModal(modal);
  }

  function collectSubscriptionForm(form) {
    const get = (name) => (form.querySelector(`[name="${esc(name)}"]`) || {}).value || '';
    const has = (name) => Boolean(form.querySelector(`[name="${esc(name)}"]`));
    const checked = (name) => has(name) && Boolean(form.querySelector(`[name="${esc(name)}"]`).checked);
    const checkedValues = (name) =>
      Array.from(form.querySelectorAll(`input[name="${esc(name)}"]:checked`)).map((input) => input.value);
    return {
      mode: form.dataset.mode || 'create',
      id: get('subscription_id'),
      title: get('title').trim(),
      keyword: get('keyword').trim(),
      mikan_id: get('mikan_id').trim(),
      cover: get('cover'),
      sources: checkedValues('sources'),
      resolutions: checkedValues('resolutions'),
      languages: checkedValues('languages'),
      preferred_groups: get('preferred_groups'),
      exclude_keywords: get('exclude_keywords'),
      auto_download: checked('auto_download'),
      active: has('active') ? checked('active') : true,
      one_per_episode: checked('one_per_episode'),
      allow_batch: checked('allow_batch'),
      backfill: checked('backfill'),
    };
  }

  async function saveSubscriptionForm(form) {
    const errorBox = form.querySelector('#sub-form-error');
    const submit = form.querySelector('#sub-submit-button');
    const values = collectSubscriptionForm(form);
    const fail = (message) => {
      if (errorBox) {
        errorBox.textContent = message;
        errorBox.classList.add('show');
      }
      showToast(message, 'error');
    };
    if (!values.title) return fail('请填写订阅标题');
    if (!values.mikan_id && !values.keyword) return fail('关键词订阅至少填写一个关键词');
    if (!values.sources.length) return fail('请至少选择一个资源来源');
    if (errorBox) errorBox.classList.remove('show');
    const payload = {
      title: values.title,
      keyword: values.keyword,
      mikan_id: values.mikan_id,
      cover: values.cover,
      sources: values.sources,
      resolutions: values.resolutions,
      languages: values.languages,
      preferred_groups: values.preferred_groups,
      exclude_keywords: values.exclude_keywords,
      auto_download: values.auto_download,
      active: values.active,
      one_per_episode: values.one_per_episode,
      allow_batch: values.allow_batch,
    };
    if (values.mode === 'create') payload.backfill = values.backfill;
    const loading = setLoading(submit, true);
    try {
      let result;
      if (values.mode === 'edit') {
        result = await api(`/api/subscriptions/${encodeURIComponent(values.id)}`, { method: 'PUT', body: payload });
      } else {
        result = await api('/api/subscriptions', { method: 'POST', body: payload });
      }
      closeModal(true);
      const wasCreate = values.mode === 'create';
      showToast(wasCreate ? '订阅已创建，后台开始检查新剧集。' : '订阅已更新。', 'success');
      await refreshShell({ silent: true, allowRerender: false });
      await renderRoute({ silent: true });
      if (wasCreate && result && result.subscription && result.subscription.last_error) {
        showToast(result.subscription.last_error, 'error');
      }
    } catch (error) {
      fail(error.message || '保存订阅失败');
    } finally {
      setLoading(submit, false, loading);
    }
  }

  // ------------------------------------------------------------------ anime detail modal
  function openAnimeDetail(kind, id) {
    const item = findAnimeItem(kind, id);
    if (!item) return;
    const sub = findSubForItem(item);
    const isExtra = item.source === 'bangumi';
    const weekday = Number(item.weekday) >= 1 && Number(item.weekday) <= 7 ? WEEKDAYS[Number(item.weekday)] : '';
    const chips = [];
    if (weekday) chips.push(`<span class="chip accent">${esc(weekday)}</span>`);
    if (item.score !== null && item.score !== undefined && Number(item.score) > 0) chips.push(`<span class="chip amber">${icon('star')}Bangumi ${Number(item.score).toFixed(1)}</span>`);
    if (item.rating_total) chips.push(`<span class="chip">${Number(item.rating_total)} 人评分</span>`);
    if (item.doing) chips.push(`<span class="chip">${Number(item.doing)} 人在追</span>`);
    if (item.update_date || item.air_date) chips.push(`<span class="chip">${esc(isExtra ? '开播 ' : '更新 ')}${esc(formatShortDate(item.air_date || item.update_date, true))}</span>`);
    chips.push(sourceBadge(isExtra ? 'bangumi' : 'mikan'));
    const links = [];
    if (item.mikan_url) links.push(`<a href="${esc(item.mikan_url)}" target="_blank" rel="noopener noreferrer">${icon('external')}蜜柑条目</a>`);
    if (item.bgm_url) links.push(`<a href="${esc(item.bgm_url)}" target="_blank" rel="noopener noreferrer">${icon('external')}Bangumi 页面</a>`);
    if (item.rss_url) links.push(`<a href="${esc(item.rss_url)}" target="_blank" rel="noopener noreferrer">${icon('rss')}番剧 RSS</a>`);
    const summary = item.summary ? `<div class="anime-detail-summary">${esc(item.summary)}</div>` : `<div class="anime-detail-summary muted">该条目暂无简介。订阅后仍可正常追踪更新。</div>`;
    const actions = sub
      ? `<button class="btn btn-primary" type="button" data-action="edit-subscription" data-id="${sub.id}">${icon('edit')}编辑订阅</button><button class="btn btn-secondary" type="button" data-action="check-subscription" data-id="${sub.id}">${icon('refresh')}立即检查</button>`
      : `<button class="btn btn-primary" type="button" data-action="subscribe-anime" data-kind="${isExtra ? 'bangumi' : 'mikan'}" data-id="${esc(isExtra ? `bgm-${item.bgm_id}` : item.mikan_id)}">${icon('plus')}订阅并自动补番</button>`;
    const modal = `<div class="modal modal-wide" role="dialog" aria-modal="true" aria-labelledby="anime-detail-title">
      <div class="modal-head">
        <div class="modal-head-copy"><h2 id="anime-detail-title">作品详情</h2><p>${sub ? '这部作品已在订阅列表中，可在「我的订阅」点开查看剧集列表。' : '订阅后，新资源出现时会自动发送到下载客户端。'}</p></div>
        <button class="icon-btn" type="button" data-action="close-modal" aria-label="关闭">${icon('x')}</button>
      </div>
      <div class="modal-body">
        <div class="anime-detail-modal">
          <div class="anime-detail-cover">${coverHtml(item.cover, item.title)}</div>
          <div class="anime-detail-info">
            <h2>${esc(item.title)}</h2>
            ${item.title_original && item.title_original !== item.title ? `<div class="anime-detail-original">${esc(item.title_original)}</div>` : ''}
            <div class="anime-detail-chips">${chips.join('')}</div>
            ${summary}
            ${links.length ? `<div class="anime-detail-links">${links.join('')}</div>` : ''}
            <div class="anime-detail-actions">${actions}</div>
          </div>
        </div>
      </div>
    </div>`;
    openModal(modal);
  }

  function openDeleteSubscription(sub) {
    const modal = `<div class="modal modal-sm" role="dialog" aria-modal="true" aria-labelledby="delete-sub-title">
      <div class="modal-head">
        <div class="modal-head-copy"><h2 id="delete-sub-title">删除订阅</h2><p>已发送到客户端的任务不受影响。</p></div>
        <button class="icon-btn" type="button" data-action="close-modal" aria-label="关闭">${icon('x')}</button>
      </div>
      <div class="modal-body">
        <p class="confirm-copy">确定删除订阅 <strong>《${esc(sub.title)}》</strong> 吗？<br><span class="danger-text">相关的匹配记录和发送任务记录会被移除；客户端里已经开始的任务不会被取消。</span></p>
      </div>
      <div class="modal-foot">
        <button class="btn btn-secondary" type="button" data-action="close-modal">取消</button>
        <button class="btn btn-danger" type="button" data-action="confirm-delete-sub" data-id="${sub.id}">${icon('trash')}确认删除</button>
      </div>
    </div>`;
    openModal(modal);
  }

  // ------------------------------------------------------------------ UI action helpers
  function setLoading(el, loading, previous) {
    if (!el || !el.classList) return null;
    if (loading) {
      el.classList.add('is-loading');
      el.dataset.wasDisabled = el.disabled ? '1' : '0';
      el.disabled = true;
      return null;
    }
    el.classList.remove('is-loading');
    if (el.dataset.wasDisabled !== '1') el.disabled = false;
    return previous;
  }

  async function findSubscription(id) {
    let sub = state.subs.find((item) => String(item.id) === String(id));
    if (sub) return sub;
    try {
      await refreshSubscriptionsCache();
      sub = state.subs.find((item) => String(item.id) === String(id));
    } catch (error) {
      /* ignore */
    }
    return sub || null;
  }

  async function refreshSubscriptionsCache() {
    const data = await api('/api/subscriptions');
    state.subs = asArray(data.items);
    return state.subs;
  }

  async function triggerScheduler(actionPath, { body = {}, successMessage, loadingEl = null, wait = true } = {}) {
    if (loadingEl) setLoading(loadingEl, true);
    try {
      await api(actionPath, { method: 'POST', body });
      if (successMessage) showToast(successMessage, 'info');
      if (wait) {
        await waitForScheduler();
        await refreshShell({ silent: true, allowRerender: false });
        if (successMessage) showToast('后台任务已完成，页面数据已更新。', 'success');
      }
    } finally {
      if (loadingEl) setLoading(loadingEl, false);
    }
  }

  // ------------------------------------------------------------------ global actions
  async function handleAction(action, el) {
    if (action === 'toggle-theme') {
      toggleTheme();
      return;
    }
    if (action === 'close-modal') {
      closeModal();
      return;
    }
    if (action === 'reload-page') {
      await renderRoute();
      return;
    }
    if (action === 'check-all') {
      await triggerScheduler('/api/check', { body: {}, successMessage: '已开始检查所有订阅…', loadingEl: el });
      await refreshShell({ silent: true, allowRerender: false });
      await renderRoute({ silent: true });
      return;
    }
    if (action === 'refresh-feed') {
      await triggerScheduler('/api/feed/refresh', { body: {}, successMessage: '已开始刷新最新资源…', loadingEl: el });
      await refreshShell({ silent: true, allowRerender: false });
      await renderRoute({ silent: true });
      return;
    }
    if (action === 'new-subscription') {
      openSubscriptionModal();
      return;
    }
    if (action === 'open-episodes') {
      await openEpisodeModal(el.dataset.id);
      return;
    }
    if (action === 'refresh-episodes') {
      const modal = el.closest('.episode-modal');
      const subId = modal ? modal.dataset.subscriptionId : el.dataset.id;
      if (!subId) return;
      setLoading(el, true);
      try {
        await api(`/api/subscriptions/${encodeURIComponent(subId)}/check`, { method: 'POST', body: {} });
        showToast('正在同步剧集列表…', 'info');
        await waitForScheduler();
        await refreshShell({ silent: true, allowRerender: false });
        showToast('剧集列表已更新。', 'success');
        startEpisodeModalLoad(subId, { showSkeleton: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'reload-episodes') {
      const modal = el.closest('.episode-modal');
      if (modal) startEpisodeModalLoad(modal.dataset.subscriptionId, { showSkeleton: true });
      return;
    }
    if (action === 'send-episode') {
      const modal = el.closest('.episode-modal');
      const row = el.closest('[data-episode-row]');
      if (!modal || !row) return;
      const select = row.querySelector('.episode-select');
      const releaseId = select ? select.value : row.dataset.defaultRelease;
      if (!releaseId) return;
      setLoading(el, true);
      try {
        const result = await api(`/api/releases/${encodeURIComponent(releaseId)}/send`, { method: 'POST', body: {} });
        if (result.ok) {
          showToast(result.message || `已发送到${clientShortName()}。`, 'success');
        } else if (result.task && result.task.status === 'failed') {
          showToast(result.error || '发送到下载客户端失败', 'error');
        } else {
          showToast('正在发送到下载客户端…', 'info');
        }
        await refreshShell({ silent: true, allowRerender: false });
        startEpisodeModalLoad(modal.dataset.subscriptionId, { showSkeleton: false, preserveScroll: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'episode-go-settings') {
      closeModal(true);
      if (state.route === 'settings') renderRoute();
      else location.hash = '#/settings';
      return;
    }
    if (action === 'view-anime') {
      const kind = el.dataset.kind || 'mikan';
      const id = el.dataset.id;
      openAnimeDetail(kind, id);
      return;
    }
    if (action === 'subscribe-anime') {
      const item = findAnimeItem(el.dataset.kind || 'mikan', el.dataset.id);
      if (!item) throw new Error('没有找到这部作品');
      openSubscriptionModal({ item });
      return;
    }
    if (action === 'edit-subscription') {
      const sub = await findSubscription(el.dataset.id);
      if (!sub) {
        showToast('订阅不存在，可能已被删除', 'error');
        return;
      }
      openSubscriptionModal({ sub });
      return;
    }
    if (action === 'delete-subscription') {
      const sub = await findSubscription(el.dataset.id);
      if (sub) openDeleteSubscription(sub);
      return;
    }
    if (action === 'confirm-delete-sub') {
      setLoading(el, true);
      try {
        await api(`/api/subscriptions/${encodeURIComponent(el.dataset.id)}`, { method: 'DELETE' });
        closeModal(true);
        showToast('订阅已删除。', 'success');
        await refreshSubscriptionsCache().catch(() => {});
        await refreshShell({ silent: true, allowRerender: false });
        await renderRoute({ silent: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'check-subscription') {
      await triggerScheduler(`/api/subscriptions/${encodeURIComponent(el.dataset.id)}/check`, {
        body: {},
        successMessage: '已开始检查这个订阅…',
        loadingEl: el,
      });
      await refreshShell({ silent: true, allowRerender: false });
      await renderRoute({ silent: true });
      return;
    }
    if (action === 'toggle-sub-auto' || action === 'toggle-sub-active') {
      const sub = await findSubscription(el.dataset.id);
      if (!sub) return;
      const key = action === 'toggle-sub-auto' ? 'auto_download' : 'active';
      const next = !sub[key];
      setLoading(el, true);
      try {
        await api(`/api/subscriptions/${encodeURIComponent(sub.id)}`, {
          method: 'PUT',
          body: { [key]: next },
        });
        showToast(key === 'auto_download' ? (next ? '已开启自动发送。' : '已关闭自动发送，仅记录匹配。') : (next ? '订阅已启用。' : '订阅已暂停。'), 'success');
        await refreshShell({ silent: true, allowRerender: false });
        await renderRoute({ silent: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'send-release') {
      setLoading(el, true);
      try {
        const result = await api(`/api/releases/${encodeURIComponent(el.dataset.id)}/send`, { method: 'POST', body: {} });
        if (result.ok) {
          showToast(result.message || `已发送到${clientShortName()}。`, 'success');
        } else if (result.task && result.task.status === 'failed') {
          showToast(result.error || '发送到下载客户端失败', 'error');
        } else {
          showToast('正在发送到下载客户端…', 'info');
        }
        await refreshShell({ silent: true, allowRerender: false });
        if (state.route === 'releases' && !state.modalOpen) await renderRoute({ silent: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'refresh-anime') {
      setLoading(el, true);
      try {
        await renderRoute({ forceAnime: true });
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'reload-anime') {
      await renderRoute({ forceAnime: true });
      return;
    }
    if (action === 'anime-year') {
      if (!state.anime.year) return;
      const minYear = new Date().getFullYear() - 2;
      const maxYear = new Date().getFullYear() + 1;
      const next = Math.max(minYear, Math.min(maxYear, Number(state.anime.year) + Number(el.dataset.delta || 0)));
      if (next === state.anime.year) return;
      state.anime.year = next;
      state.anime.season = state.anime.season || '冬';
      await renderRoute();
      return;
    }
    if (action === 'set-season') {
      const season = el.dataset.season;
      if (!season) return;
      state.anime.season = season;
      await renderRoute();
      return;
    }
    if (action === 'go-current-season') {
      state.anime.year = null;
      state.anime.season = null;
      await renderRoute();
      return;
    }
    if (action === 'anime-only-toggle') {
      state.anime.onlySubbed = !state.anime.onlySubbed;
      applyAnimeFilters();
      return;
    }
    if (action === 'load-more-releases') {
      setLoading(el, true);
      try {
        await fetchReleases({ append: true });
        await renderReleasesPage(++state.renderToken, { fromState: true });
      } catch (error) {
        showToast(error.message || '加载更多失败', 'error');
      } finally {
        setLoading(el, false);
      }
      return;
    }
    if (action === 'set-release-source') {
      state.releases.source = el.dataset.source || '';
      await renderRoute();
      return;
    }
    if (action === 'clear-release-filters') {
      state.releases.source = '';
      state.releases.q = '';
      await renderRoute();
      return;
    }
    if (action === 'test-sources') {
      setLoading(el, true);
      try {
        const data = await api('/api/sources/test', { method: 'POST', body: {}, timeout: 90000 });
        state.settingsTestResults = asArray(data.results);
        showToast('资源源连接测试完成。', 'success');
        await renderRoute({ silent: true });
      } catch (error) {
        showToast(error.message || '测试失败', 'error');
      } finally {
        setLoading(el, false);
      }
      return;
    }
    console.warn('Unhandled action:', action);
  }

  async function handleClick(event) {
    if (event.target && event.target.classList && event.target.classList.contains('modal-backdrop')) {
      closeModal();
      return;
    }
    const el = event.target.closest ? event.target.closest('[data-action]') : null;
    if (!el) return;
    const action = el.dataset.action;
    if (!action) return;
    if (el.tagName === 'A' && action !== 'close-modal') {
      // actions on anchors are not used; let the browser navigate
      return;
    }
    event.preventDefault();
    try {
      await handleAction(action, el);
    } catch (error) {
      showToast(error.message || '操作失败，请稍后重试', 'error');
      setLoading(el, false);
    }
  }

  async function handleSubmit(event) {
    const form = event.target;
    if (!form || !form.matches || !form.matches('form')) return;
    const formId = form.getAttribute('id');
    if (formId === 'release-search-form') {
      event.preventDefault();
      const input = form.querySelector('input[name="q"]');
      state.releases.q = input ? input.value : '';
      try {
        await renderRoute();
      } catch (error) {
        showToast(error.message || '搜索失败', 'error');
      }
      return;
    }
    if (formId === 'sub-form') {
      event.preventDefault();
      await saveSubscriptionForm(form);
      return;
    }
    if (formId === 'settings-form') {
      event.preventDefault();
      await saveSettingsForm(form);
      return;
    }
  }

  async function saveSettingsForm(form) {
    const errorBox = form.querySelector('#settings-error');
    const submitButtons = Array.from(document.querySelectorAll('button[type="submit"][form="settings-form"], #settings-form button[type="submit"]'));
    const buttonStates = submitButtons.map((button) => ({ button, disabled: button.disabled }));
    const showError = (message) => {
      if (errorBox) {
        errorBox.textContent = message;
        errorBox.classList.add('show');
      }
      showToast(message, 'error');
    };
    const getValue = (name) => {
      const el = form.querySelector(`[name="${esc(name)}"]`);
      return el ? el.value : '';
    };
    const isChecked = (name) => {
      const el = form.querySelector(`[name="${esc(name)}"]`);
      return Boolean(el && el.checked);
    };
    const enabledSources = Array.from(form.querySelectorAll('input[name="enabled_sources"]:checked')).map((input) => input.value);
    if (!enabledSources.length) return showError('至少保留一个启用的资源源');
    const poll = Number(getValue('poll_interval_minutes'));
    const feed = Number(getValue('feed_refresh_minutes'));
    const maxBackfill = Number(getValue('max_backfill_episodes'));
    if (!Number.isFinite(maxBackfill) || maxBackfill < 1 || maxBackfill > 200) return showError('补全剧集数量需在 1–200 之间');
    const proxyMode = getValue('proxy_mode');
    const proxyUrl = String(getValue('proxy_url') || '').trim();
    if (proxyMode === 'custom' && !proxyUrl) return showError('使用自定义代理时需要填写代理地址');
    if (errorBox) errorBox.classList.remove('show');
    const payload = {
      scheduler_enabled: isChecked('scheduler_enabled'),
      poll_interval_minutes: poll,
      feed_refresh_minutes: feed,
      auto_download: isChecked('auto_download'),
      bgm_enrich: isChecked('bgm_enrich'),
      enabled_sources: enabledSources,
      download_client: getValue('download_client') || 'auto',
      client_path: String(getValue('client_path') || '').trim(),
      max_backfill_episodes: maxBackfill,
      proxy_mode: proxyMode,
      proxy_url: proxyUrl,
    };
    submitButtons.forEach((button) => {
      button.classList.add('is-loading');
      button.disabled = true;
    });
    try {
      await api('/api/settings', { method: 'PUT', body: payload });
      state.settingsTestResults = null;
      await refreshShell({ silent: true, allowRerender: false });
      await renderRoute({ silent: true });
      showToast('设置已保存并生效。', 'success');
    } catch (error) {
      showError(error.message || '保存设置失败');
    } finally {
      buttonStates.forEach(({ button, disabled }) => {
        button.classList.remove('is-loading');
        button.disabled = disabled;
      });
    }
  }

  // ------------------------------------------------------------------ image events, inputs, keyboard
  function handleImageLoad(event) {
    const target = event.target;
    if (target && target.tagName === 'IMG' && target.closest && target.closest('.cover')) {
      target.classList.add('loaded');
    }
  }

  function handleImageError(event) {
    const target = event.target;
    if (target && target.tagName === 'IMG' && target.closest && target.closest('.cover')) {
      target.closest('.cover').classList.add('img-failed');
    }
  }

  async function handleInput(event) {
    const target = event.target;
    if (!target) return;
    if (target.id === 'anime-search') {
      state.anime.query = target.value;
      applyAnimeFilters();
    }
  }

  function handleChange(event) {
    const target = event.target;
    if (!target) return;
    if (target.matches && target.matches('select[name="proxy_mode"]')) {
      const form = target.form;
      const urlInput = form ? form.querySelector('input[name="proxy_url"]') : document.getElementById('proxy-url-input');
      if (urlInput) {
        urlInput.disabled = target.value !== 'custom';
        if (target.value === 'custom') setTimeout(() => urlInput.focus(), 40);
      }
    }
    if (target.matches && target.matches('select.episode-select')) {
      const row = target.closest('[data-episode-row]');
      const option = target.options[target.selectedIndex];
      if (!row || !option) return;
      const titleEl = row.querySelector('.episode-title');
      if (titleEl) {
        titleEl.textContent = option.dataset.title || '';
        titleEl.title = option.dataset.title || '';
      }
      const metaEl = row.querySelector('.episode-meta');
      if (metaEl) {
        const bits = [];
        if (option.dataset.subgroup) bits.push(`<span class="chip">${esc(option.dataset.subgroup)}</span>`);
        else bits.push(sourceBadge(option.dataset.source || ''));
        if (option.dataset.resolution) bits.push(`<span class="chip">${esc(option.dataset.resolution)}</span>`);
        if (option.dataset.languages) bits.push(`<span class="chip blue">${esc(option.dataset.languages)}</span>`);
        if (option.dataset.size) bits.push(`<span class="chip">${esc(option.dataset.size)}</span>`);
        metaEl.innerHTML = bits.join('');
      }
    }
  }

  function handleKeydown(event) {
    if (event.key === 'Escape' && state.modalOpen) {
      event.preventDefault();
      closeModal();
      return;
    }
    if (event.key === 'Tab') {
      trapModalFocus(event);
      return;
    }
    if (event.key === 'Enter' || event.key === ' ') {
      const target = event.target;
      if (!target || !target.matches) return;
      if (target.matches('[data-action="view-anime"], [data-action="open-episodes"]')) {
        event.preventDefault();
        target.click();
      }
    }
  }

  function bindEvents() {
    document.addEventListener('click', handleClick);
    document.addEventListener('submit', handleSubmit);
    document.addEventListener('input', handleInput);
    document.addEventListener('change', handleChange);
    document.addEventListener('keydown', handleKeydown);
    document.addEventListener('load', handleImageLoad, true);
    document.addEventListener('error', handleImageError, true);
    window.addEventListener('hashchange', onHashChange);
  }

  // ------------------------------------------------------------------ polling & boot
  function startPolling() {
    shellTimer = setInterval(() => {
      refreshShell({ silent: true });
    }, 9000);
  }

  function boot() {
    state.route = parseRoute();
    if (!location.hash) history.replaceState(null, '', '#/dashboard');
    hydrateIcons(document);
    applyTheme(preferredTheme());
    bindEvents();
    updateActiveNav();
    state.isBooted = true;
    refreshShell({ silent: true, allowRerender: false });
    renderRoute();
    startPolling();
  }

  boot();
})();
