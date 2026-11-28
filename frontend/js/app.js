fetch('/api/config').then(r => r.json()).then(cfg => {
  document.getElementById('folderInput').value = cfg.output_folder || '';
  document.getElementById('cookiesInput').value = cfg.cookies_from_browser || 'none';
}).catch(() => {});

const urlParams = new URLSearchParams(location.search);
if (urlParams.get('url')) {
  document.getElementById('urlInput').value = decodeURIComponent(urlParams.get('url'));
  history.replaceState(null, '', '/');
}

function saveConfig() {
  const folder = document.getElementById('folderInput').value.trim();
  const cookies = document.getElementById('cookiesInput').value;
  if (!folder) return toast('Please select an output folder first', 'error');
  fetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ output_folder: folder, cookies_from_browser: cookies })
  })
  .then(r => r.json())
  .then(() => toast('Settings saved successfully ✓', 'success'))
  .catch(() => toast('Failed to save settings', 'error'));
}

function browseFolder() {
  toast('Opening native macOS folder picker…', 'success');
  fetch('/api/browse-folder')
    .then(r => r.json())
    .then(d => {
      if (d.error) return toast('Could not open picker: ' + d.error, 'error');
      if (d.folder) {
        document.getElementById('folderInput').value = d.folder;
        saveConfig();
      }
    })
    .catch(() => toast('Could not open folder picker', 'error'));
}

function addToQueue() {
  const url = document.getElementById('urlInput').value.trim();
  const filename = document.getElementById('nameInput').value.trim();
  const quality = document.getElementById('qualityInput').value;
  if (!url) return toast('Please paste a video URL first!', 'error');

  fetch('/api/queue/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, filename, quality })
  })
  .then(r => r.json())
  .then(d => {
    if (d.error) return toast(d.error, 'error');
    document.getElementById('urlInput').value = '';
    document.getElementById('nameInput').value = '';
    toast('Added to queue ✓', 'success');
  })
  .catch(() => toast('Could not connect to server', 'error'));
}

document.getElementById('urlInput').addEventListener('keydown', e => { if (e.key === 'Enter') addToQueue(); });
document.getElementById('nameInput').addEventListener('keydown', e => { if (e.key === 'Enter') addToQueue(); });

function removeItem(id, btn) {
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
  }
  fetch(`/api/queue/${id}`, { method: 'DELETE' })
    .then(r => r.json())
    .then(d => {
      if (d.error) {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = '<i class="fa-solid fa-xmark"></i> Cancel';
        }
        return toast(d.error, 'error');
      }
      toast('Download cancelled', 'success');
    })
    .catch(() => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-xmark"></i> Cancel';
      }
      toast('Failed to cancel item', 'error');
    });
}

let logs = {};
function connectSSE() {
  const es = new EventSource('/api/events');
  es.onopen = () => {
    document.getElementById('connDot').style.background = '#28c840';
    document.getElementById('connStatus').textContent = 'ONLINE';
  };
  es.onerror = () => {
    document.getElementById('connDot').style.background = '#ff5f57';
    document.getElementById('connStatus').textContent = 'RECONNECTING…';
    setTimeout(connectSSE, 3000);
    es.close();
  };
  es.onmessage = e => {
    const data = JSON.parse(e.data);
    if (data.type === 'ping') return;
    if (data.type === 'queue_update') {
      renderQueue(data.queue || []);
      if (data.history) renderHistory(data.history || []);
    }
    if (data.type === 'progress') { updateProgress(data.id, data.progress, data.log); }
    if (data.type === 'log') { appendLog(data.id, data.log); }
    if (data.type === 'idle') {
      const badge = document.getElementById('queueBadge');
      badge.innerHTML = '<i class="fa-solid fa-circle-pause"></i> IDLE';
      badge.className = 'queue-status-badge';
      badge.style.background = 'var(--primary)';
    }
  };
}
connectSSE();

function renderQueue(queue) {
  const el = document.getElementById('queueList');
  const badge = document.getElementById('queueBadge');

  const downloading = queue.some(i => i.status === 'downloading');
  if (downloading) {
    badge.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> DOWNLOADING';
    badge.style.background = '#febc2e';
  } else if (queue.length > 0) {
    badge.innerHTML = `<i class="fa-solid fa-clock"></i> ${queue.length} PENDING`;
    badge.style.background = 'var(--sage)';
  } else {
    badge.innerHTML = '<i class="fa-solid fa-circle-pause"></i> IDLE';
    badge.style.background = 'var(--primary)';
  }

  if (!queue.length) {
    el.innerHTML = `
      <div class="queue-empty-neo">
        <i class="fa-solid fa-inbox"></i>
        <h4>NO ACTIVE DOWNLOADS</h4>
        <p>Paste a video URL on the left to start downloading.</p>
      </div>`;
    return;
  }

  el.innerHTML = queue.map(item => {
    const label = item.filename || shortUrl(item.url);
    const isDownloading = item.status === 'downloading';
    const isCancelling = item.status === 'cancelling';
    const isDone = item.status === 'done';
    const isError = item.status === 'error';
    const statusBadgeClass = isDone ? 'pill-tag-green' : ((isError || isCancelling) ? 'pill-tag-red' : (isDownloading ? 'pill-tag-yellow' : ''));
    const statusIcon = isDone ? 'fa-check' : (isError ? 'fa-xmark' : ((isDownloading || isCancelling) ? 'fa-spinner fa-spin' : 'fa-clock'));
    const pct = item.progress?.percent || 0;

    const progressHtml = (isDownloading || isCancelling || isDone) ? `
      <div class="neo-progress-wrap">
        <div class="neo-progress-track">
          <div class="neo-progress-bar ${isDone ? 'complete' : ''}" id="fill-${item.id}" style="width:${pct}%"></div>
        </div>
        <div class="progress-stats-neo" id="meta-${item.id}">
          ${item.progress?.percent != null ? `<span><i class="fa-solid fa-percent"></i> ${item.progress.percent.toFixed(1)}%</span>` : ''}
          ${item.progress?.speed ? `<span><i class="fa-solid fa-bolt"></i> ${item.progress.speed}</span>` : ''}
          ${item.progress?.eta ? `<span><i class="fa-regular fa-clock"></i> ETA ${item.progress.eta}</span>` : ''}
          ${item.progress?.size ? `<span><i class="fa-solid fa-hard-drive"></i> ${item.progress.size}</span>` : ''}
        </div>
        <div class="log-box-neo" id="log-${item.id}"></div>
      </div>` : '';

    const canCancel = item.status === 'pending' || isDownloading || isCancelling;
    const cancelBtn = canCancel ? `
      <button class="btn-neo btn-neo-red btn-neo-sm" style="padding:4px 10px;" title="Cancel download" ${isCancelling ? 'disabled' : ''} onclick="removeItem('${item.id}', this)">
        <i class="fa-solid ${isCancelling ? 'fa-spinner fa-spin' : 'fa-xmark'}"></i> ${isCancelling ? 'Cancelling' : 'Cancel'}
      </button>` : '';

    const qualityLabel = item.quality === 'best' ? 'BEST' : item.quality.toUpperCase();
    const badgeText = item.downloaded_resolution ? `${qualityLabel} (${item.downloaded_resolution})` : qualityLabel;
    const qualityBadge = `<span class="pill-tag pill-tag-yellow"><i class="fa-solid fa-sliders"></i> ${escHtml(badgeText)}</span>`;

    return `
      <div class="queue-item-neo ${item.status}" id="item-${item.id}">
        <div class="item-top">
          <div style="flex:1; min-width:0;">
            <div class="item-title" title="${escHtml(label)}">${escHtml(label)}</div>
            <div class="item-meta-row">
              ${qualityBadge}
              <span class="item-url-text" title="${escHtml(item.url)}">${escHtml(item.url)}</span>
            </div>
          </div>
          <div style="display:flex; align-items:center; gap:8px; flex-shrink:0;">
            <span class="pill-tag ${statusBadgeClass}"><i class="fa-solid ${statusIcon}"></i> ${item.status.toUpperCase()}</span>
            ${cancelBtn}
          </div>
        </div>
        ${progressHtml}
      </div>`;
  }).join('');

  Object.keys(logs).forEach(id => {
    const box = document.getElementById(`log-${id}`);
    if (box) box.textContent = logs[id];
  });
}

function updateProgress(id, prog, log) {
  const fill = document.getElementById(`fill-${id}`);
  const meta = document.getElementById(`meta-${id}`);
  if (fill) fill.style.width = (prog.percent || 0) + '%';
  if (meta) {
    meta.innerHTML = `
      ${prog.percent != null ? `<span><i class="fa-solid fa-percent"></i> ${prog.percent.toFixed(1)}%</span>` : ''}
      ${prog.speed ? `<span><i class="fa-solid fa-bolt"></i> ${prog.speed}</span>` : ''}
      ${prog.eta ? `<span><i class="fa-regular fa-clock"></i> ETA ${prog.eta}</span>` : ''}
      ${prog.size ? `<span><i class="fa-solid fa-hard-drive"></i> ${prog.size}</span>` : ''}`;
  }
  if (log) appendLog(id, log);
}

function appendLog(id, line) {
  if (!logs[id]) logs[id] = '';
  const lines = logs[id].split('\n').filter(Boolean);
  lines.push(line);
  logs[id] = lines.slice(-5).join('\n');
  const box = document.getElementById(`log-${id}`);
  if (box) { box.textContent = logs[id]; box.scrollTop = box.scrollHeight; }
}

function renderHistory(history) {
  if (!history.length) { document.getElementById('historyCard').style.display = 'none'; return; }
  document.getElementById('historyCard').style.display = 'block';
  document.getElementById('historyList').innerHTML = history.map(i => {
    const isDone = i.status === 'done';
    const isCancelled = i.status === 'cancelled';
    const icon = isDone
      ? '<i class="fa-solid fa-circle-check" style="color:var(--green)"></i>'
      : (isCancelled
        ? '<i class="fa-solid fa-ban" style="color:#d97706"></i>'
        : '<i class="fa-solid fa-circle-xmark" style="color:var(--red)"></i>');
    const statusBadge = isDone
      ? '<span class="pill-tag pill-tag-green" style="padding:1px 6px; font-size:0.68rem;">DONE</span>'
      : (isCancelled
        ? '<span class="pill-tag" style="padding:1px 6px; font-size:0.68rem; background:#fef3c7; color:#b45309; border:1px solid #b45309;">CANCELLED</span>'
        : '<span class="pill-tag" style="padding:1px 6px; font-size:0.68rem; background:#fee2e2; color:#b91c1c; border:1px solid #b91c1c;">FAILED</span>');
    const qualityLabel = i.quality === 'best' ? 'BEST' : i.quality.toUpperCase();
    const badgeText = i.downloaded_resolution ? `${qualityLabel} (${i.downloaded_resolution})` : qualityLabel;
    const qualityBadge = `<span class="pill-tag pill-tag-yellow" style="padding:1px 6px; font-size:0.68rem;">${escHtml(badgeText)}</span>`;
    const errorHtml = (!isDone && !isCancelled && i.error) ? `<div style="font-size:0.75rem; color:#b91c1c; font-family:monospace; margin-top:4px; word-break:break-all;">⚠️ ${escHtml(i.error)}</div>` : '';
    return `
      <div class="history-item-neo">
        <div class="history-top-row">
          <div class="history-title-group">
            ${icon}
            <span class="history-title-text" title="${escHtml(i.filename || '(Auto Name)')}">${escHtml(i.filename || '(Auto Name)')}</span>
          </div>
          <div style="display:flex; align-items:center; gap:6px; flex-shrink:0;">
            ${qualityBadge}
            ${statusBadge}
          </div>
        </div>
        <span class="history-url-text" title="${escHtml(i.url)}">${escHtml(i.url)}</span>
        ${errorHtml}
      </div>`;
  }).join('');
}

function browseCombVideo() {
  fetch('/api/browse-file?prompt=Select+Video+File')
    .then(r => r.json())
    .then(d => {
      if (d.filepath) document.getElementById('combVideoInput').value = d.filepath;
    })
    .catch(() => toast('Could not select video file', 'error'));
}

function browseCombAudio() {
  fetch('/api/browse-file?prompt=Select+Audio+File')
    .then(r => r.json())
    .then(d => {
      if (d.filepath) document.getElementById('combAudioInput').value = d.filepath;
    })
    .catch(() => toast('Could not select audio file', 'error'));
}

function combineMedia() {
  const video_path = document.getElementById('combVideoInput').value.trim();
  const audio_path = document.getElementById('combAudioInput').value.trim();
  const output_name = document.getElementById('combNameInput').value.trim();

  if (!video_path) return toast('Please select a video file first', 'error');
  if (!audio_path) return toast('Please select an audio file first', 'error');

  const btn = document.getElementById('btnCombine');
  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> MERGING STREAMS…';
  toast('Merging video & audio instantly with 0 CPU heat…', 'success');

  fetch('/api/combine-media', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ video_path, audio_path, output_name })
  })
  .then(r => r.json())
  .then(d => {
    btn.disabled = false;
    btn.innerHTML = '<i class="fa-solid fa-bolt"></i> MERGE VIDEO & AUDIO INSTANTLY';
    if (d.error) return toast(d.error, 'error');
    document.getElementById('combVideoInput').value = '';
    document.getElementById('combAudioInput').value = '';
    document.getElementById('combNameInput').value = '';
    toast('Combined successfully! File saved to output folder ✓', 'success');
  })
  .catch(err => {
    btn.disabled = false;
    btn.innerHTML = '<i class="fa-solid fa-bolt"></i> MERGE VIDEO & AUDIO INSTANTLY';
    toast('Merge error: ' + err, 'error');
  });
}

function shortUrl(u) {
  try {
    const x = new URL(u);
    return x.hostname + (x.pathname.length > 25 ? x.pathname.slice(0, 25) + '…' : x.pathname);
  } catch {
    return u.slice(0, 50);
  }
}

function escHtml(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

let toastTimer;
function toast(msg, type = 'success') {
  document.querySelectorAll('.toast-neo').forEach(t => t.remove());
  const t = document.createElement('div');
  t.className = `toast-neo ${type}`;
  t.innerHTML = `<i class="fa-solid fa-${type === 'success' ? 'check' : 'circle-exclamation'}"></i> ${msg}`;
  document.body.appendChild(t);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.remove(), 3200);
}
