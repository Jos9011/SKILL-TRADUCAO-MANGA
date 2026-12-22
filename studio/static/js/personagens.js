// REVISAR FALAS E PERSONAGENS (modo Sem cota): quem fala em cada balão e o gênero de cada personagem
let falasState = null;

async function openFalasModal(path, name) {
  falasState = { path, name, falas: [], personagens: [], sugestoes: [], todas: false, v: Date.now(), ocupado: '' };
  document.getElementById('falas-modal-title').textContent = 'Revisar falas: ' + name;
  document.getElementById('falas-modal').classList.add('open');
  const box = document.getElementById('falas-lista');
  document.getElementById('falas-personagens').innerHTML = '';
  document.getElementById('falas-status').textContent = '';
  box.innerHTML = '<p class="option-hint">Carregando...</p>';
  try {
    const res = await fetch('/api/falas_genero?path=' + encodeURIComponent(path));
    const data = await res.json();
    if (!data.ok) { box.innerHTML = `<p class="option-hint">${escapeHtml(data.error)}</p>`; return; }
    Object.assign(falasState, { falas: data.falas, personagens: data.personagens, sugestoes: data.sugestoes });
    falasState.todas = !data.falas.some(f => f.revisar);
    renderPersonagens();
    renderFalas();
  } catch (e) {
    box.innerHTML = '<p class="option-hint">Não foi possível carregar as falas.</p>';
  }
}

function closeFalasModal() {
  document.getElementById('falas-modal').classList.remove('open');
}

function setFalasFiltro(todas) {
  falasState.todas = todas;
  renderFalas();
}

function renderFalas() {
  const s = falasState;
  const pend = s.falas.filter(f => f.revisar).length;
  const list = s.todas ? s.falas : s.falas.filter(f => f.revisar);
  document.getElementById('falas-filtro').innerHTML = `
    <div class="pill-btn ${s.todas ? '' : 'active'}" onclick="setFalasFiltro(false)">Para conferir (${pend})</div>
    <div class="pill-btn ${s.todas ? 'active' : ''}" onclick="setFalasFiltro(true)">Todas que mudam (${s.falas.length})</div>`;
  const box = document.getElementById('falas-lista');
  if (!list.length) {
    box.innerHTML = `<p class="option-hint">${s.falas.length ? 'Tudo conferido.' : 'Nenhuma fala deste capítulo muda com o gênero de quem fala.'}</p>`;
    return;
  }
  const pages = {};
  list.forEach(f => (pages[f.pagina] = pages[f.pagina] || []).push(f));
  const top = box.scrollTop;
  box.innerHTML = Object.keys(pages).sort((a, b) => a - b).map(pg => {
    const src = `/api/falas_genero/pagina?path=${encodeURIComponent(s.path)}&pagina=${pg}&v=${s.v}`;
    return `<section class="falas-pagina">
      <a href="${src}" target="_blank" rel="noopener" title="Abrir a página inteira"><img src="${src}" loading="lazy" alt="Página ${pg}"></a>
      <div><h4>Página ${pg}</h4>${pages[pg].map(falaRow).join('')}</div>
    </section>`;
  }).join('');
  box.scrollTop = top;
}

function falaRow(f) {
  const s = falasState, id = escapeQuotes(f.id), off = s.ocupado ? 'disabled' : '';
  const btn = (g, label) => `<button type="button" class="${f.quem === g ? 'btn-spotify' : 'btn-secondary'}" ${off}
    onclick="escolherFala('${id}', '${g}')">${label}</button>`;
  const who = s.personagens.map((p, i) => p.genero === '?' ? '' :
    `<option value="${i}" ${f.personagem === p.original ? 'selected' : ''}>${escapeHtml(p.pt)}</option>`).join('');
  return `<div class="fala-item">
    <p class="fala-texto">${escapeHtml(f[f.quem] || '')}</p>
    <p class="option-hint">${escapeHtml(f.orig)}</p>
    <div class="fala-acoes"><span>Quem fala:</span>${btn('M', 'Homem')}${btn('F', 'Mulher')}
      ${who ? `<select ${off} aria-label="Personagem" onchange="escolherPersonagem('${id}', this.value)"><option value="">Personagem</option>${who}</select>` : ''}
      ${s.ocupado === f.id ? '<span class="option-hint">Refazendo a página...</span>' : ''}</div>
  </div>`;
}

function escolherPersonagem(id, index) {
  const p = falasState.personagens[index];
  if (p) escolherFala(id, p.genero, p.original);
}

async function escolherFala(id, quem, personagem = '') {
  const s = falasState, f = s.falas.find(x => x.id === id);
  if (!f || s.ocupado) return;
  s.ocupado = id;
  document.getElementById('falas-status').textContent = '';
  renderFalas();
  try {
    const res = await fetch('/api/falas_genero', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: s.path, id, quem, personagem }) });
    const data = await res.json();
    if (data.ok) {
      Object.assign(f, { quem, personagem, revisar: false, M: data.M, F: data.F });
      s.v = Date.now();
    } else {
      document.getElementById('falas-status').textContent = data.error;
    }
  } catch (e) {
    document.getElementById('falas-status').textContent = 'Não foi possível trocar a fala.';
  }
  s.ocupado = '';
  if (falasState === s) renderFalas();
}

// Personagens da obra (a ficha vale para todos os capítulos)
function renderPersonagens() {
  const s = falasState;
  const rows = s.personagens.map((p, i) => `<div class="personagem-item">
    <input type="text" value="${escapeHtml(p.original)}" maxlength="40" aria-label="Nome original" placeholder="Nome original" oninput="falasState.personagens[${i}].original = this.value">
    <input type="text" value="${escapeHtml(p.pt)}" maxlength="40" aria-label="Nome em português" placeholder="Nome em português" oninput="falasState.personagens[${i}].pt = this.value">
    <select aria-label="Gênero" onchange="falasState.personagens[${i}].genero = this.value">
      ${[['?', 'Não sei'], ['M', 'Homem'], ['F', 'Mulher']].map(([v, l]) => `<option value="${v}" ${p.genero === v ? 'selected' : ''}>${l}</option>`).join('')}
    </select>
    <button type="button" class="btn-quiet" onclick="removerPersonagem(${i})" aria-label="Remover personagem">&times;</button>
  </div>`).join('');
  const sug = s.sugestoes.map((x, i) => `<button type="button" class="btn-quiet" onclick="adicionarPersonagem(${i})">${escapeHtml(x[0])} (${Number(x[1])} vezes)</button>`).join('');
  document.getElementById('falas-personagens').innerHTML = `${rows}
    ${sug ? `<p class="option-hint">Nomes que se repetem no capítulo: ${sug}</p>` : ''}
    <div class="fala-acoes"><button type="button" class="btn-secondary" onclick="adicionarPersonagem(-1)">Adicionar</button>
      <button type="button" class="btn-spotify" onclick="salvarPersonagens()">Salvar personagens</button></div>`;
}

function adicionarPersonagem(sugestao) {
  const s = falasState, name = sugestao >= 0 ? s.sugestoes.splice(sugestao, 1)[0][0] : '';
  s.personagens.push({ original: name, pt: name, genero: '?', nota: '' });
  renderPersonagens();
}

function removerPersonagem(i) {
  falasState.personagens.splice(i, 1);
  renderPersonagens();
}

async function salvarPersonagens() {
  const s = falasState, status = document.getElementById('falas-status');
  try {
    const res = await fetch('/api/personagens', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: s.path, personagens: s.personagens }) });
    const data = await res.json();
    status.textContent = data.ok ? 'Personagens salvos. Valem para as próximas traduções desta obra.' : data.error;
    if (data.ok) { s.personagens = data.personagens; renderPersonagens(); renderFalas(); }
  } catch (e) {
    status.textContent = 'Não foi possível salvar os personagens.';
  }
}
