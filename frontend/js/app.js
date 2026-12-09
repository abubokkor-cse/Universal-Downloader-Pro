fetch('/api/config').then(r => r.json()).then(cfg => {
  document.getElementById('folderInput').value = cfg.output_folder || '';
  document.getElementById('cookiesInput').value = cfg.cookies_from_browser || 'none';
}).catch(() => { });

function loadSystemStatus() {
  fetch('/api/system-status').then(r => r.json()).then(s => {
    const bar = document.getElementById('sysStatusBar');
    if (!bar) return;
    const pill = (label, ok) => `<span class="pill-tag ${ok ? 'pill-tag-green' : 'pill-tag-red'}" style="font-size:0.65rem; padding:1px 6px;">${escHtml(label)} ${ok ? '✓' : '✕'}</span>`;
    bar.innerHTML = `
      <span class="pill-tag pill-tag-yellow" style="font-size:0.65rem; padding:1px 6px;">yt-dlp ${escHtml(s.ytdlp_version || '?')}</span>
      ${pill('FFmpeg', s.ffmpeg)}
      ${pill('Deno', s.deno)}
      ${pill('Chrome TLS', s.curl_cffi)}`;
  }).catch(() => { });
}
loadSystemStatus();

function updateYtdlp(btn) {
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Updating…';
  }
  fetch('/api/update-ytdlp', { method: 'POST' })
    .then(r => r.json())
    .then(d => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-rotate"></i> Update yt-dlp';
      }
      if (d.error) return toast('Update failed: ' + d.error, 'error');
      toast(`yt-dlp updated to ${d.version || 'latest'} ✓`, 'success');
      loadSystemStatus();
    })
    .catch(() => {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-rotate"></i> Update yt-dlp';
      }
      toast('Could not update yt-dlp', 'error');
    });
}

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

let extractedCache = { url: '', data: null };
let isExtracting = false;

function isInspectorMode() {
  const q = document.getElementById('qualityInput').value;
  return q === 'dub_audio' || q === 'subtitles';
}

function updatePrimaryButton() {
  const q = document.getElementById('qualityInput').value;
  const btn = document.getElementById('addQueueBtn');
  if (q === 'dub_audio') {
    btn.innerHTML = '<i class="fa-solid fa-headphones"></i> LOAD DUBBED AUDIO TRACKS';
  } else if (q === 'subtitles') {
    btn.innerHTML = '<i class="fa-solid fa-closed-captioning"></i> LOAD SUBTITLES';
  } else {
    btn.innerHTML = '<i class="fa-solid fa-arrow-down-to-bracket"></i> ADD VIDEO TO QUEUE';
  }
}

function onQualityChange() {
  updatePrimaryButton();
  const inspector = document.getElementById('trackInspector');
  if (!isInspectorMode()) {
    inspector.hidden = true;
    return;
  }
  inspector.hidden = false;
  const url = document.getElementById('urlInput').value.trim();
  if (url) {
    extractTracksForUrl();
  } else {
    setInspectorStatus('Paste a video URL above to load available tracks.');
    document.getElementById('inspectorVideoCard').hidden = true;
    document.getElementById('inspectorAudioList').hidden = true;
    document.getElementById('inspectorSubWrap').hidden = true;
  }
}

function handlePrimaryAction() {
  if (isInspectorMode()) {
    extractTracksForUrl();
  } else {
    addToQueue();
  }
}

function setInspectorStatus(msg, isError = false) {
  const el = document.getElementById('inspectorStatus');
  el.textContent = msg || '';
  el.className = isError ? 'inspector-status-neo error' : 'inspector-status-neo';
}

function formatDuration(secs) {
  if (!secs) return '';
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}

function formatBytes(bytes) {
  if (!bytes) return '';
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

function extractTracksForUrl() {
  const url = document.getElementById('urlInput').value.trim();
  if (!url) {
    setInspectorStatus('Please paste a video URL first.', true);
    return;
  }
  if (extractedCache.url === url && extractedCache.data) {
    renderInspectorResults(extractedCache.data);
    return;
  }
  if (isExtracting) return;
  isExtracting = true;
  const btn = document.getElementById('addQueueBtn');
  btn.disabled = true;
  setInspectorStatus('Scanning available audio tracks & subtitles (Chrome impersonation)…');
  document.getElementById('inspectorVideoCard').hidden = true;
  document.getElementById('inspectorAudioList').hidden = true;
  document.getElementById('inspectorSubWrap').hidden = true;

  fetch('/api/extract', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url })
  })
    .then(r => r.json())
    .then(d => {
      isExtracting = false;
      btn.disabled = false;
      if (!d.success) {
        setInspectorStatus(d.error || 'Could not extract tracks for this URL.', true);
        return;
      }
      extractedCache = { url, data: d.data };
      setInspectorStatus('');
      renderInspectorResults(d.data);
    })
    .catch(() => {
      isExtracting = false;
      btn.disabled = false;
      setInspectorStatus('Network error while scanning tracks.', true);
    });
}

function renderInspectorResults(data) {
  const v = data.video || {};
  const vCard = document.getElementById('inspectorVideoCard');
  vCard.hidden = false;
  vCard.innerHTML = `
    ${v.thumbnail ? `<img class="inspector-thumb" src="${escHtml(v.thumbnail)}" alt="">` : ''}
    <div style="flex:1; min-inline-size:0;">
      <div class="track-name-neo" title="${escHtml(v.title || '')}">${escHtml(v.title || 'Unknown Title')}</div>
      <div class="track-sub-neo">
        <span>${escHtml(v.uploader || '')}</span>
        ${v.duration ? `<span>• ${formatDuration(v.duration)}</span>` : ''}
      </div>
    </div>`;

  const mode = document.getElementById('qualityInput').value;
  if (mode === 'dub_audio') {
    document.getElementById('inspectorSubWrap').hidden = true;
    renderAudioTracksList(data.audioTracks || []);
  } else if (mode === 'subtitles') {
    document.getElementById('inspectorAudioList').hidden = true;
    document.getElementById('inspectorSubWrap').hidden = false;
    renderSubtitlesList();
  }
}

function renderAudioTracksList(tracks) {
  const el = document.getElementById('inspectorAudioList');
  el.hidden = false;
  if (!tracks.length) {
    el.innerHTML = '<div class="inspector-status-neo">No separate audio tracks found for this link.</div>';
    return;
  }
  el.innerHTML = tracks.map((t, idx) => {
    const tag = t.isOriginal
      ? '<span class="pill-tag pill-tag-green" style="font-size:0.65rem; padding:1px 6px;">ORIGINAL</span>'
      : ((t.isDubbed || tracks.length > 1)
        ? '<span class="pill-tag pill-tag-yellow" style="font-size:0.65rem; padding:1px 6px;">DUBBED</span>'
        : '<span class="pill-tag" style="font-size:0.65rem; padding:1px 6px;">AUDIO</span>');
    const details = [
      t.ext ? t.ext.toUpperCase() : '',
      t.bitrate ? `${t.bitrate} kbps` : '',
      formatBytes(t.filesize)
    ].filter(Boolean).join(' • ');
    return `
      <div class="track-row-neo">
        <div class="track-info-neo">
          <div class="track-name-neo">${escHtml(t.langName)}</div>
          <div class="track-sub-neo">${tag} <span>${escHtml(details)}</span></div>
        </div>
        <div class="track-actions-neo">
          <button type="button" class="btn-neo btn-neo-white btn-neo-xs" onclick="queueDubbedTrack(${idx}, 'dub_m4a')">${escHtml((t.ext || 'm4a').toUpperCase())}</button>
          <button type="button" class="btn-neo btn-neo-yellow btn-neo-xs" onclick="queueDubbedTrack(${idx}, 'dub_mp3')">MP3</button>
          <button type="button" class="btn-neo btn-neo-xs" onclick="queueDubbedTrack(${idx}, 'dub_video')" title="Download Best Video + this audio">+ Video</button>
        </div>
      </div>`;
  }).join('');
}

function renderSubtitlesList() {
  const el = document.getElementById('inspectorSubList');
  const subs = extractedCache.data?.subtitles || [];
  const q = (document.getElementById('subSearchInput').value || '').trim().toLowerCase();
  const filtered = q ? subs.filter(s => s.langName.toLowerCase().includes(q) || s.langCode.toLowerCase().includes(q)) : subs;
  if (!filtered.length) {
    el.innerHTML = '<div class="inspector-status-neo">No matching subtitles found for this video.</div>';
    return;
  }
  el.innerHTML = filtered.map(s => {
    const tag = s.isAutoGenerated
      ? '<span class="pill-tag" style="font-size:0.65rem; padding:1px 6px;">AUTO</span>'
      : '<span class="pill-tag pill-tag-green" style="font-size:0.65rem; padding:1px 6px;">MANUAL</span>';
    const safeCode = escHtml(s.langCode);
    return `
      <div class="track-row-neo">
        <div class="track-info-neo">
          <div class="track-name-neo">${escHtml(s.langName)} <span style="font-weight:600; color:#6b7280;">(${safeCode})</span></div>
          <div class="track-sub-neo">${tag}</div>
        </div>
        <div class="track-actions-neo">
          <button type="button" class="btn-neo btn-neo-yellow btn-neo-xs" onclick="downloadSubtitle('${safeCode}', 'srt', this)">SRT</button>
          <button type="button" class="btn-neo btn-neo-white btn-neo-xs" onclick="downloadSubtitle('${safeCode}', 'vtt', this)">VTT</button>
          <button type="button" class="btn-neo btn-neo-sage btn-neo-xs" onclick="downloadSubtitle('${safeCode}', 'txt', this)">TXT</button>
        </div>
      </div>`;
  }).join('');
}

function queueDubbedTrack(trackIdx, mode) {
  const track = extractedCache.data?.audioTracks?.[trackIdx];
  const url = document.getElementById('urlInput').value.trim();
  if (!track || !url) return;
  const baseName = document.getElementById('nameInput').value.trim() || extractedCache.data?.video?.title || '';
  const filename = baseName ? `${baseName} [${track.langName}]` : '';

  fetch('/api/queue/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      url,
      filename,
      quality: mode,
      format_id: track.formatId,
      lang_label: track.langName,
    })
  })
    .then(r => r.json())
    .then(d => {
      if (d.error) return toast(d.error, 'error');
      toast(`Queued ${track.langName} ✓`, 'success');
    })
    .catch(() => toast('Could not connect to server', 'error'));
}

function downloadSubtitle(langCode, fmt, btn) {
  const url = document.getElementById('urlInput').value.trim();
  const filename = document.getElementById('nameInput').value.trim();
  if (!url) return;
  const origText = btn ? btn.textContent : '';
  if (btn) { btn.disabled = true; btn.textContent = '…'; }

  fetch('/api/subtitles/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, lang: langCode, fmt, filename })
  })
    .then(r => r.json())
    .then(d => {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
      if (d.error) return toast(d.error, 'error');
      toast(`Saved ${d.filename} ✓`, 'success');
    })
    .catch(() => {
      if (btn) { btn.disabled = false; btn.textContent = origText; }
      toast('Subtitle download failed', 'error');
    });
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

document.getElementById('urlInput').addEventListener('keydown', e => { if (e.key === 'Enter') handlePrimaryAction(); });
document.getElementById('nameInput').addEventListener('keydown', e => { if (e.key === 'Enter') handlePrimaryAction(); });
document.getElementById('urlInput').addEventListener('input', () => {
  if (isInspectorMode()) extractedCache = { url: '', data: null };
});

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

function formatQualityLabel(q) {
  if (q === 'best') return 'BEST';
  if (q === 'dub_m4a') return 'DUB M4A';
  if (q === 'dub_mp3') return 'DUB MP3';
  if (q === 'dub_video') return 'VIDEO + DUB';
  return (q || 'best').toUpperCase();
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

    const qualityLabel = formatQualityLabel(item.quality);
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

let logRafPending = false;
function appendLog(id, line) {
  if (!logs[id]) logs[id] = '';
  const lines = logs[id].split('\n').filter(Boolean);
  lines.push(line);
  logs[id] = lines.slice(-5).join('\n');
  if (logRafPending) return;
  logRafPending = true;
  requestAnimationFrame(() => {
    logRafPending = false;
    const box = document.getElementById(`log-${id}`);
    if (box) { box.textContent = logs[id]; box.scrollTop = box.scrollHeight; }
  });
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
    const qualityLabel = formatQualityLabel(i.quality);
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
      const savedName = d.output_path ? d.output_path.split(/[\\/]/).pop() : 'file';
      toast(`Combined successfully! Saved ${savedName} ✓`, 'success');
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
