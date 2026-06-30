const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');
const uploadForm = document.getElementById('upload-form');
const processBtn = document.getElementById('process-btn');

let selectedFiles = [];

// --- File Upload Logic ---
dropzone.addEventListener('click', () => fileInput.click());

dropzone.addEventListener('dragover', (e) => {
  e.preventDefault();
  dropzone.classList.add('dragover');
});

dropzone.addEventListener('dragleave', () => {
  dropzone.classList.remove('dragover');
});

dropzone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropzone.classList.remove('dragover');
  handleFiles(e.dataTransfer.files);
});

fileInput.addEventListener('change', () => {
  handleFiles(fileInput.files);
});

function handleFiles(files) {
  for (let file of files) {
    if (!selectedFiles.some(f => f.name === file.name)) {
      selectedFiles.push(file);
    }
  }
  updateFileList();
}

function removeFile(index) {
  selectedFiles.splice(index, 1);
  updateFileList();
}

function updateFileList() {
  fileList.innerHTML = '';
  selectedFiles.forEach((file, index) => {
    const el = document.createElement('div');
    el.className = 'file-item';
    el.innerHTML = `
      <span>📄 ${file.name}</span>
      <button type="button" class="remove-file" onclick="removeFile(${index})">×</button>
    `;
    fileList.appendChild(el);
  });
  
  processBtn.disabled = selectedFiles.length === 0;
}

// --- Tabs Logic ---
const tabs = document.querySelectorAll('.tab');
const tabViews = document.querySelectorAll('.tab-view');

tabs.forEach(tab => {
  tab.addEventListener('click', () => {
    if (document.getElementById('empty-state').classList.contains('active')) return;

    tabs.forEach(t => t.classList.remove('active'));
    tab.classList.add('active');

    const target = tab.getAttribute('data-tab');
    tabViews.forEach(view => view.classList.add('hidden'));
    document.getElementById(`${target}-view`).classList.remove('hidden');
  });
});

// --- API & Rendering Logic ---
uploadForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (selectedFiles.length === 0) return;

  processBtn.classList.add('loading');
  processBtn.disabled = true;

  const formData = new FormData();
  selectedFiles.forEach(file => formData.append('files', file));

  try {
    const res = await fetch('http://localhost:3000/api/process', {
      method: 'POST',
      body: formData
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Failed to process files');

    renderResults(data);
  } catch (err) {
    alert('Error: ' + err.message);
  } finally {
    processBtn.classList.remove('loading');
    processBtn.disabled = false;
  }
});

let currentProvenanceMap = {};

function renderResults(data) {
  // Hide empty state, show visual view
  document.getElementById('empty-state').classList.remove('active');
  document.getElementById('visual-view').classList.remove('hidden');
  document.querySelector('.tab[data-tab="visual"]').classList.add('active');
  document.querySelector('.tab[data-tab="json"]').classList.remove('active');
  document.getElementById('json-view').classList.add('hidden');

  // Render JSON
  document.getElementById('json-code').textContent = JSON.stringify(data, null, 2);

  // Render Visual Card
  const name = data.full_name || 'Unknown';
  document.getElementById('display-name').textContent = name;
  document.getElementById('avatar-initials').textContent = name.substring(0,2).toUpperCase();
  
  document.getElementById('display-headline').textContent = data.headline || 'No headline available';
  
  // Render Contact Info dynamically to show multiple merged emails/phones
  const contactGrid = document.querySelector('.contact-grid');
  contactGrid.innerHTML = ''; // Clear default

  if (data.primary_email || (data.emails && data.emails.length > 0)) {
    const emailsToDisplay = data.primary_email ? [data.primary_email] : data.emails;
    emailsToDisplay.forEach((email, index) => {
      const emailEl = document.createElement('div');
      emailEl.className = 'contact-item hoverable';
      emailEl.innerHTML = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"></path><polyline points="22,6 12,13 2,6"></polyline></svg>
        <span>${email}</span>
      `;
      // We attribute provenance to emails[index] (or primary_email usually maps to emails[0])
      emailEl.setAttribute('data-field', data.primary_email ? `emails[0]` : `emails[${index}]`);
      contactGrid.appendChild(emailEl);
    });
  } else {
    contactGrid.innerHTML += `<div class="contact-item"><span>No email provided</span></div>`;
  }

  if (data.phone || (data.phones && data.phones.length > 0)) {
    const phonesToDisplay = data.phone ? [data.phone] : data.phones;
    phonesToDisplay.forEach((phone, index) => {
      const phoneEl = document.createElement('div');
      phoneEl.className = 'contact-item hoverable';
      phoneEl.innerHTML = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"></path></svg>
        <span>${phone}</span>
      `;
      phoneEl.setAttribute('data-field', data.phone ? `phones[0]` : `phones[${index}]`);
      contactGrid.appendChild(phoneEl);
    });
  }

  const confScore = Math.round((data.overall_confidence || 0) * 100);
  document.getElementById('confidence-score').textContent = `${confScore}% Confidence`;

  // Render Skills
  const skillsContainer = document.getElementById('display-skills');
  skillsContainer.innerHTML = '';
  if (data.skills) {
    data.skills.forEach((skill, index) => {
      const el = document.createElement('div');
      el.className = 'skill-tag hoverable';
      // The API might return objects if no config is used, or strings if projected
      el.textContent = typeof skill === 'string' ? skill : skill.name;
      el.setAttribute('data-field', `skills[${index}]`);
      skillsContainer.appendChild(el);
    });
  }

  // --- Provenance Hover Logic ---
  // Build a lookup map: field_path -> { source, method }
  currentProvenanceMap = {};
  if (data.provenance) {
    data.provenance.forEach(prov => {
      // For arrays, if multiple sources provided it, we just keep the highest weight one (first one)
      // or join them. Let's join them if there are multiple.
      if (currentProvenanceMap[prov.field]) {
        if (!currentProvenanceMap[prov.field].source.includes(prov.source)) {
          currentProvenanceMap[prov.field].source += ` & ${prov.source}`;
        }
      } else {
        currentProvenanceMap[prov.field] = { source: prov.source, method: prov.method };
      }
    });
  }

  // Bind hover events
  bindProvenanceHover(document.getElementById('display-name'), 'full_name');
  bindProvenanceHover(document.getElementById('display-headline'), 'headline');
  
  document.querySelectorAll('.contact-item.hoverable').forEach(tag => {
    bindProvenanceHover(tag, tag.getAttribute('data-field'));
  });
  
  document.querySelectorAll('.skill-tag').forEach(tag => {
    bindProvenanceHover(tag, tag.getAttribute('data-field'));
  });
}

// --- Tooltip System ---
const tooltip = document.getElementById('provenance-tooltip');
const ttSource = document.getElementById('tt-source');
const ttMethod = document.getElementById('tt-method');

function bindProvenanceHover(element, fieldPath) {
  element.addEventListener('mouseenter', (e) => {
    const prov = currentProvenanceMap[fieldPath];
    if (prov) {
      ttSource.textContent = prov.source;
      ttMethod.textContent = prov.method.replace(/_/g, ' ');
      
      const rect = element.getBoundingClientRect();
      let left = rect.left + (rect.width / 2);
      
      // Prevent offscreen tooltips
      const tooltipWidth = tooltip.offsetWidth || 150;
      if (left + (tooltipWidth / 2) > window.innerWidth) {
        left = window.innerWidth - (tooltipWidth / 2) - 10;
      }
      
      tooltip.style.left = `${left}px`;
      tooltip.style.top = `${rect.top - tooltip.offsetHeight - 10}px`;
      tooltip.classList.add('visible');
    }
  });

  element.addEventListener('mouseleave', () => {
    tooltip.classList.remove('visible');
  });
}
