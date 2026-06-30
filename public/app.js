/* ═══════════════════════════════════════════════════════
   Eightfold Transformer — Client JS v2
   Connects to FastAPI backend at http://localhost:3000
═══════════════════════════════════════════════════════ */

const API_BASE = 'http://localhost:3000';

// ── DOM refs ──────────────────────────────────────────
const dropzone    = document.getElementById('dropzone');
const browseBtn   = document.getElementById('browse-btn');
const fileInput   = document.getElementById('file-input');
const fileListEl  = document.getElementById('file-list');
const form        = document.getElementById('upload-form');
const processBtn  = document.getElementById('process-btn');
const spinner     = document.getElementById('spinner');
const githubInput = document.getElementById('github-input');
const emptyState  = document.getElementById('empty-state');
const visualView  = document.getElementById('visual-view');
const jsonView    = document.getElementById('json-view');
const traceView   = document.getElementById('trace-view');
const jsonCode    = document.getElementById('json-code');
const traceBody   = document.getElementById('trace-body');
const tooltip     = document.getElementById('prov-tooltip');
const ttMethod    = document.getElementById('tt-method');
const ttSource    = document.getElementById('tt-source');
const copyBtn     = document.getElementById('copy-json-btn');

let selectedFiles = [];
let provenanceMap = {};   // field -> { source, method }

// ── File handling ─────────────────────────────────────

browseBtn.addEventListener('click', () => fileInput.click());
dropzone.addEventListener('click', (e) => { if (e.target !== browseBtn) fileInput.click(); });

dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('dragover'); });
dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
dropzone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropzone.classList.remove('dragover');
  addFiles(e.dataTransfer.files);
});
fileInput.addEventListener('change', () => addFiles(fileInput.files));
githubInput.addEventListener('input', syncBtn);

function addFiles(files) {
  for (const file of files) {
    if (!selectedFiles.some(f => f.name === file.name && f.size === file.size)) {
      selectedFiles.push(file);
    }
  }
  renderFileList();
  fileInput.value = '';
}

window.removeFile = function(idx) {
  selectedFiles.splice(idx, 1);
  renderFileList();
};

function renderFileList() {
  fileListEl.innerHTML = '';
  selectedFiles.forEach((file, i) => {
    const ext = file.name.split('.').pop().toLowerCase();
    const extClass = ['pdf','json','csv','txt'].includes(ext) ? `ext-${ext}` : 'ext-other';
    const div = document.createElement('div');
    div.className = 'file-item';
    div.innerHTML = `
      <div class="file-ext ${extClass}">${ext}</div>
      <span class="file-name" title="${file.name}">${file.name}</span>
      <button class="file-remove" onclick="removeFile(${i})" title="Remove">×</button>
    `;
    fileListEl.appendChild(div);
  });
  syncBtn();
}

function syncBtn() {
  processBtn.disabled = selectedFiles.length === 0 && !githubInput.value.trim();
}

// ── Tabs ──────────────────────────────────────────────

document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    if (emptyState.style.display !== 'none' && !visualView.classList.contains('hidden')) return;
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    [visualView, jsonView, traceView].forEach(v => v.classList.add('hidden'));
    document.getElementById(`${tab.dataset.tab}-view`).classList.remove('hidden');
  });
});

// ── Form submit ───────────────────────────────────────

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (processBtn.disabled) return;

  processBtn.classList.add('loading');
  processBtn.disabled = true;

  const formData = new FormData();
  selectedFiles.forEach(f => formData.append('files', f));
  const github = githubInput.value.trim();
  if (github) formData.append('github', github);

  try {
    const res = await fetch(`${API_BASE}/api/process`, { method: 'POST', body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'API Error');
    renderProfile(data);
  } catch (err) {
    showError(err.message);
  } finally {
    processBtn.classList.remove('loading');
    processBtn.disabled = false;
  }
});

// ── Copy JSON ─────────────────────────────────────────
copyBtn.addEventListener('click', () => {
  navigator.clipboard.writeText(jsonCode.textContent).then(() => {
    copyBtn.textContent = '✓ Copied!';
    setTimeout(() => copyBtn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg> Copy', 1500);
  });
});

// ── Main render ───────────────────────────────────────

function renderProfile(data) {
  // Build provenance lookup
  provenanceMap = {};
  (data.provenance || []).forEach(p => {
    if (!provenanceMap[p.field]) {
      provenanceMap[p.field] = { source: p.source, method: p.method };
    } else {
      // Multiple sources — join them
      if (!provenanceMap[p.field].source.includes(p.source)) {
        provenanceMap[p.field].source += ` & ${p.source}`;
      }
    }
  });

  // Show visual tab, hide empty state
  emptyState.style.display = 'none';
  [visualView, jsonView, traceView].forEach(v => v.classList.add('hidden'));
  visualView.classList.remove('hidden');
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelector('.tab[data-tab="visual"]').classList.add('active');

  // JSON view
  jsonCode.textContent = JSON.stringify(data, null, 2);

  // Pipeline trace
  renderTrace(data.provenance || []);

  // ── Profile header ──
  const name = data.full_name || 'Unknown';
  setText('p-name', name);
  setText('p-avatar', getInitials(name));
  setText('p-headline', data.headline || 'No headline available');
  bindHover(document.getElementById('p-name'), 'full_name');
  bindHover(document.getElementById('p-headline'), 'headline');

  // Location chip
  if (data.location && (data.location.city || data.location.country)) {
    const locText = [data.location.city, data.location.region, data.location.country].filter(Boolean).join(', ');
    setText('p-location-text', locText);
    document.getElementById('p-location').classList.remove('hidden');
    bindHover(document.getElementById('p-location'), 'location');
  }

  // Years of experience chip
  if (data.years_experience != null) {
    setText('p-yoe-text', `${data.years_experience} yrs exp`);
    document.getElementById('p-yoe').classList.remove('hidden');
  }

  // Confidence
  const conf = data.overall_confidence || 0;
  const confPct = Math.round(conf * 100);
  setText('p-conf-text', `${confPct}% confidence`);
  setText('conf-pct', `${confPct}%`);
  document.getElementById('conf-fill').style.width = `${confPct}%`;

  // Links
  const linksEl = document.getElementById('p-links');
  linksEl.innerHTML = '';
  if (data.links) {
    if (data.links.github) {
      linksEl.appendChild(makeLinkIcon(data.links.github, 'github'));
    }
    if (data.links.linkedin) {
      linksEl.appendChild(makeLinkIcon(data.links.linkedin, 'linkedin'));
    }
    if (data.links.portfolio) {
      linksEl.appendChild(makeLinkIcon(data.links.portfolio, 'web'));
    }
  }

  // ── Contact ──
  const contactEl = document.getElementById('p-contact');
  contactEl.innerHTML = '';
  const emails = data.emails || (data.primary_email ? [data.primary_email] : []);
  const phones = data.phones || (data.phone ? [data.phone] : []);
  emails.forEach((email, i) => {
    const el = makeContactItem('email', email, `emails[${i}]`);
    contactEl.appendChild(el);
  });
  phones.forEach((phone, i) => {
    const el = makeContactItem('phone', phone, `phones[${i}]`);
    contactEl.appendChild(el);
  });

  // ── Skills ──
  const skillsEl = document.getElementById('p-skills');
  skillsEl.innerHTML = '';
  const skills = data.skills || [];
  skills.forEach((skill, i) => {
    const name_s = typeof skill === 'string' ? skill : skill.name;
    const conf_s = typeof skill === 'object' ? skill.confidence : 1;
    const confClass = conf_s >= 0.8 ? 'high' : conf_s >= 0.5 ? 'medium' : 'low';
    const tag = document.createElement('div');
    tag.className = 'skill-tag hoverable';
    tag.setAttribute('data-field', `skills[${i}]`);
    tag.innerHTML = `<div class="skill-conf ${confClass}"></div>${name_s}`;
    bindHover(tag, `skills[${i}]`);
    skillsEl.appendChild(tag);
  });

  // ── Experience timeline ──
  const expEl = document.getElementById('p-experience');
  expEl.innerHTML = '';
  const experience = data.experience || [];
  document.getElementById('exp-block').style.display = experience.length ? 'flex' : 'none';
  experience.forEach((exp, i) => {
    const dates = [exp.start, exp.end].filter(Boolean).join(' – ');
    const item = document.createElement('div');
    item.className = 'timeline-item';
    item.innerHTML = `
      <div class="timeline-dot-col">
        <div class="timeline-dot"></div>
        <div class="timeline-line"></div>
      </div>
      <div class="timeline-content">
        <div class="timeline-title">${exp.title || '—'}</div>
        <div class="timeline-company">${exp.company || '—'}</div>
        <div class="timeline-dates">${dates || 'Dates unknown'}</div>
        ${exp.summary ? `<div class="timeline-summary">${exp.summary}</div>` : ''}
      </div>
    `;
    expEl.appendChild(item);
  });

  // ── Education ──
  const eduEl = document.getElementById('p-education');
  eduEl.innerHTML = '';
  const education = data.education || [];
  document.getElementById('edu-block').style.display = education.length ? 'flex' : 'none';
  education.forEach((edu, i) => {
    const item = document.createElement('div');
    item.className = 'edu-item';
    item.innerHTML = `
      <div class="edu-badge">🎓</div>
      <div class="edu-info">
        <div class="edu-degree">${edu.degree || 'Degree'} ${edu.field ? '— ' + edu.field : ''}</div>
        <div class="edu-institution">${edu.institution || '—'}</div>
        ${edu.end_year ? `<div class="edu-year">Graduated ${edu.end_year}</div>` : ''}
      </div>
    `;
    eduEl.appendChild(item);
  });
}

// ── Pipeline trace renderer ────────────────────────────

function renderTrace(provenance) {
  traceBody.innerHTML = '';
  provenance.forEach(p => {
    const sourceClass = getSourceClass(p.source);
    const row = document.createElement('tr');
    row.innerHTML = `
      <td class="trace-field">${p.field}</td>
      <td class="trace-source ${sourceClass}">${p.source}</td>
      <td class="trace-method">${p.method.replace(/_/g,' ')}</td>
    `;
    traceBody.appendChild(row);
  });
}

function getSourceClass(source) {
  const s = source.toLowerCase();
  if (s.includes('ats')) return 'source-ats';
  if (s.includes('csv')) return 'source-csv';
  if (s.includes('pdf')) return 'source-pdf';
  if (s.includes('notes')) return 'source-notes';
  if (s.includes('github')) return 'source-github';
  return 'source-computed';
}

// ── Helpers ───────────────────────────────────────────

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

function getInitials(name) {
  return (name || '?').split(' ').slice(0,2).map(w => w[0]).join('').toUpperCase();
}

function makeContactItem(type, value, field) {
  const icons = {
    email: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>',
    phone: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
  };
  const el = document.createElement('div');
  el.className = 'contact-item hoverable';
  el.setAttribute('data-field', field);
  el.innerHTML = `${icons[type]}<span>${value}</span>`;
  bindHover(el, field);
  return el;
}

function makeLinkIcon(url, type) {
  const icons = {
    github: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12z"/></svg>',
    linkedin: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>',
    web: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
  };
  const a = document.createElement('a');
  a.className = 'link-icon-btn';
  a.href = url.startsWith('http') ? url : `https://${url}`;
  a.target = '_blank';
  a.rel = 'noopener';
  a.title = url;
  a.innerHTML = icons[type] || icons.web;
  return a;
}

// ── Provenance hover ──────────────────────────────────

function bindHover(el, field) {
  el.addEventListener('mouseenter', (e) => {
    const prov = provenanceMap[field];
    if (!prov) return;
    ttSource.textContent = prov.source;
    ttMethod.textContent = prov.method.replace(/_/g, ' ');
    const rect = el.getBoundingClientRect();
    let left = rect.left + rect.width / 2;
    left = Math.min(left, window.innerWidth - 100);
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${rect.top - 56}px`;
    tooltip.classList.add('visible');
  });
  el.addEventListener('mouseleave', () => tooltip.classList.remove('visible'));
}

function showError(msg) {
  alert(`Error: ${msg}`);
}
