/* ═══════════════════════════════════════════════════════════
   SymptomAI · PLP22106 · Frontend JS
   ═══════════════════════════════════════════════════════════ */

'use strict';

// ── State ──────────────────────────────────────────────────
let currentSymptoms = '';
let currentEntities = [];
let currentResult   = null;
let isAnalysing     = false;

// ── DOM refs ───────────────────────────────────────────────
const symptomInput   = document.getElementById('symptomInput');
const analyseBtn     = document.getElementById('analyseBtn');
const charCount      = document.getElementById('charCount');
const entitiesSection= document.getElementById('entitiesSection');
const entitiesGrid   = document.getElementById('entitiesGrid');
const resultsSection = document.getElementById('resultsSection');
const errorPanel     = document.getElementById('errorPanel');
const streamBtn      = document.getElementById('streamBtn');
const explanationBody= document.getElementById('explanationBody');
const apiBadge       = document.getElementById('apiBadge');
const badgeText      = document.getElementById('badgeText');
const resetBtn       = document.getElementById('resetBtn');

// ── Pipe steps ─────────────────────────────────────────────
const pipes = [1,2,3,4,5].map(n => document.getElementById(`pipe-${n}`));
const connectors = document.querySelectorAll('.pipe-connector');

// ── Init ───────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
  checkApiStatus();
  bindEvents();
});

function bindEvents() {
  symptomInput.addEventListener('input', () => {
    charCount.textContent = symptomInput.value.length;
  });

  symptomInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.ctrlKey) analyse();
  });

  document.querySelectorAll('.q-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      symptomInput.value = btn.dataset.symptoms;
      charCount.textContent = symptomInput.value.length;
      symptomInput.focus();
    });
  });

  analyseBtn.addEventListener('click', analyse);
  streamBtn.addEventListener('click', streamExplanation);
  resetBtn.addEventListener('click', resetAll);
}

// ── API health check ───────────────────────────────────────
async function checkApiStatus() {
  try {
    const res = await fetch('/api/nlp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symptoms: 'test' })
    });
    if (res.ok) {
      apiBadge.classList.add('connected');
      badgeText.textContent = 'SymptomAI Ready';
      // Check if demo mode
      const data = await res.json();
    }
  } catch {
    apiBadge.classList.add('error');
    badgeText.textContent = 'SymptomAI Offline';
  }
}

// ── Pipeline animation ─────────────────────────────────────
function resetPipeline() {
  pipes.forEach(p => {
    p.classList.remove('active','done','inactive');
    p.classList.add('inactive');
  });
  connectors.forEach(c => c.classList.remove('active'));
}

function activatePipe(idx) {
  pipes.forEach((p, i) => {
    p.classList.remove('active','done','inactive');
    if (i < idx) {
      p.classList.add('done');
      if (connectors[i]) connectors[i].classList.add('active');
    } else if (i === idx) {
      p.classList.add('active');
    } else {
      p.classList.add('inactive');
    }
  });
  // Special colours
  if (idx === 3) pipes[3].classList.add('step-amber');
  if (idx === 4) pipes[4].classList.add('step-green');
}

function allDone() {
  pipes.forEach((p, i) => {
    p.classList.remove('active','inactive');
    p.classList.add('done');
    if (connectors[i]) connectors[i].classList.add('active');
  });
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// ── Main analysis flow ─────────────────────────────────────
async function analyse() {
  const symptoms = symptomInput.value.trim();
  if (!symptoms || isAnalysing) return;

  currentSymptoms = symptoms;
  isAnalysing = true;
  analyseBtn.disabled = true;
  analyseBtn.querySelector('.btn-text').textContent = 'Analysing…';

  // Hide old results
  entitiesSection.style.display = 'none';
  resultsSection.style.display  = 'none';
  errorPanel.style.display      = 'none';
  explanationBody.innerHTML     = '<span class="explanation-placeholder">Click "Generate explanation" to get a detailed plain-English analysis from SymptomAI.</span>';
  streamBtn.disabled = false;
  streamBtn.textContent = 'Generate explanation';

  resetPipeline();

  try {
    // STEP 1 – Input captured
    activatePipe(0);
    await sleep(400);

    // STEP 2 – NLP
    activatePipe(1);
    const nlpRes = await fetch('/api/nlp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symptoms })
    });
    if (!nlpRes.ok) throw new Error('NLP service error');
    const nlpData = await nlpRes.json();
    currentEntities = nlpData.entities || [];

    renderEntities(currentEntities);
    await sleep(300);

    // STEP 3 – ML Classifier
    activatePipe(2);
    await sleep(600);

    // STEP 4 – Risk Scoring + AI call
    activatePipe(3);
    const analyseRes = await fetch('/api/analyse', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symptoms, entities: currentEntities })
    });

    if (!analyseRes.ok) {
      const err = await analyseRes.json();
      throw new Error(err.error || 'Analysis failed');
    }
    currentResult = await analyseRes.json();
    await sleep(300);

    // STEP 5 – Output
    activatePipe(4);
    await sleep(400);
    allDone();

    renderResults(currentResult);

    // Check if demo mode
    if (currentResult.powered_by === 'demo-mode') {
      apiBadge.classList.remove('connected');
      apiBadge.classList.add('demo');
      badgeText.textContent = 'SymptomAI Demo';
    } else {
      apiBadge.classList.add('connected');
      badgeText.textContent = 'SymptomAI Live';
    }

  } catch (err) {
    resetPipeline();
    errorPanel.style.display = 'block';
    document.getElementById('errorMsg').textContent = err.message || 'Something went wrong. Please try again.';
    apiBadge.classList.add('error');
    badgeText.textContent = 'Error';
  } finally {
    isAnalysing = false;
    analyseBtn.disabled = false;
    analyseBtn.querySelector('.btn-text').textContent = 'Analyse Symptoms';
  }
}

// ── Render: NLP Entities ───────────────────────────────────
function renderEntities(entities) {
  if (!entities.length) return;

  entitiesGrid.innerHTML = entities.map(e => `
    <div class="entity-card animate-in">
      <div class="entity-term">${escHtml(e.text)}</div>
      <div class="entity-mapped">${escHtml(e.entity)}</div>
      <span class="entity-code">${escHtml(e.icd10)}</span>
      <span class="entity-conf">${Math.round(e.confidence * 100)}%</span>
    </div>
  `).join('');

  entitiesSection.style.display = 'block';
}

// ── Render: Main Results ───────────────────────────────────
function renderResults(result) {
  renderRiskBanner(result);
  renderConditions(result.conditions || []);
  renderTriage(result);

  resultsSection.style.display = 'block';
  resultsSection.classList.add('animate-in');

  // Animate confidence bars after paint
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      document.querySelectorAll('.condition-fill').forEach(bar => {
        bar.style.width = bar.dataset.width + '%';
      });
    });
  });
}

function renderRiskBanner(result) {
  const banner = document.getElementById('riskBanner');
  const risk = result.risk_level || 'UNKNOWN';
  banner.className = 'risk-banner ' + risk;

  const icons = { HIGH: '⚠️', MODERATE: '🔶', LOW: '✅', CRITICAL: '🚨', UNKNOWN: '❓' };
  document.getElementById('riskIcon').textContent = icons[risk] || '❓';
  document.getElementById('riskLevelText').textContent = risk;
  document.getElementById('riskReasoning').textContent = result.risk_reasoning || '';

  const action = document.getElementById('riskAction');
  if (result.emergency_999) {
    action.innerHTML = `<span class="risk-action-badge badge-999">Call 999 NOW</span>`;
  } else if (risk === 'HIGH' || risk === 'CRITICAL') {
    action.innerHTML = `<span class="risk-action-badge badge-ae">Go to A&amp;E</span>`;
  } else if (result.gp_recommended) {
    action.innerHTML = `<span class="risk-action-badge badge-gp">See your GP</span>`;
  } else {
    action.innerHTML = `<span class="risk-action-badge badge-self">Self-care</span>`;
  }
}

function renderConditions(conditions) {
  const list = document.getElementById('conditionsList');
  list.innerHTML = conditions.map((c, i) => `
    <div class="condition-row condition-rank-${i+1}">
      <div class="condition-top">
        <div class="condition-name">${escHtml(c.name)}</div>
        <div class="condition-pct">${c.confidence}%</div>
      </div>
      <div class="condition-meta">
        <span class="icd-code">ICD-10: ${escHtml(c.icd10)}</span>
        <span class="duration-tag">${escHtml(c.typical_duration || '')}</span>
      </div>
      <div class="condition-bar">
        <div class="condition-fill" data-width="${c.confidence}" style="width:0%"></div>
      </div>
      <div class="condition-desc">${escHtml(c.description)}</div>
    </div>
  `).join('');

  const modelTag = document.getElementById('modelTag');
  const powered = currentResult?.powered_by || '';
  modelTag.textContent = powered === 'demo-mode'
    ? 'Engine: SymptomAI Demo'
    : 'Engine: SymptomAI Live';
}

function renderTriage(result) {
  document.getElementById('triageAdvice').textContent = result.triage_advice || '';

  const flags = result.red_flags || [];
  document.getElementById('flagList').innerHTML = flags
    .map(f => `<li>${escHtml(f)}</li>`).join('');

  const care = result.self_care || [];
  document.getElementById('selfCareList').innerHTML = care
    .map(c => `<li>${escHtml(c)}</li>`).join('');
}

// ── Streaming explanation ──────────────────────────────────
async function streamExplanation() {
  if (!currentResult || !currentSymptoms) return;

  streamBtn.disabled = true;
  streamBtn.textContent = 'Generating…';
  explanationBody.innerHTML = '<span class="cursor-blink"></span>';

  let text = '';

  try {
    const res = await fetch('/api/explain', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symptoms: currentSymptoms, result: currentResult })
    });

    if (!res.ok) throw new Error('Explanation failed');

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const chunk = line.slice(6);
        if (chunk === '[DONE]') {
          explanationBody.innerHTML = `<p style="white-space:pre-wrap">${escHtml(text)}</p>`;
          streamBtn.textContent = 'Regenerate';
          streamBtn.disabled = false;
          return;
        }
        text += normalizeMojibake(chunk);
        explanationBody.innerHTML = `<span style="white-space:pre-wrap">${escHtml(text)}</span><span class="cursor-blink"></span>`;
      }
    }

    explanationBody.innerHTML = `<p style="white-space:pre-wrap">${escHtml(text)}</p>`;

  } catch (err) {
    explanationBody.innerHTML = `<span style="color:var(--red)">Error: ${escHtml(err.message)}</span>`;
  }

  streamBtn.textContent = 'Regenerate';
  streamBtn.disabled = false;
}

// ── Reset ──────────────────────────────────────────────────
function resetAll() {
  currentSymptoms = '';
  currentEntities = [];
  currentResult   = null;

  symptomInput.value = '';
  charCount.textContent = '0';

  entitiesSection.style.display = 'none';
  resultsSection.style.display  = 'none';
  errorPanel.style.display      = 'none';
  explanationBody.innerHTML     = '<span class="explanation-placeholder">Click "Generate explanation" to get a detailed plain-English analysis from SymptomAI.</span>';

  resetPipeline();
  pipes.forEach(p => p.classList.remove('inactive'));

  symptomInput.focus();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ── Utils ──────────────────────────────────────────────────
function escHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function normalizeMojibake(str) {
  if (!str) return '';

  return String(str)
    .replaceAll('â€™', "'")
    .replaceAll('â€˜', "'")
    .replaceAll('â€œ', '"')
    .replaceAll('â€�', '"')
    .replaceAll('â€“', '-')
    .replaceAll('â€”', '-')
    .replaceAll('â€‘', '-')
    .replaceAll('Â ', ' ')
    .replaceAll('Â', '');
}
