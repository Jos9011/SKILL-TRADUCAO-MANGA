// MODO SEM COTA: situação do modelo no PC, download e reserva pelo Google
let semCotaTimer = null;

function semCotaGoogle() {
  return localStorage.getItem('semCotaGoogle') !== '0';
}

function setSemCotaGoogle(on) {
  localStorage.setItem('semCotaGoogle', on ? '1' : '0');
}

function toggleSemCota(provider) {
  const box = document.getElementById('semcota-box');
  if (!box) return;
  clearTimeout(semCotaTimer);
  box.style.display = provider === 'sem_cota' ? 'block' : 'none';
  if (provider !== 'sem_cota') return;
  document.getElementById('semcota-google').checked = semCotaGoogle();
  refreshSemCota();
}

function semCotaText(st) {
  if (!st.ollama) return 'O Ollama está desligado. Abra o Ollama no PC para usar este modo.';
  if (st.baixando) return `Baixando ${st.modelo}: ${st.pct}%`;
  if (st.erro) return st.erro;
  if (!st.instalado) return `Modelo ${st.modelo}: ainda não instalado.`;
  if (st.ram_livre_gb !== null && st.ram_livre_gb < st.ram_minima_gb) {
    return `Modelo ${st.modelo}: instalado. Só há ${st.ram_livre_gb} GB de memória livre; o ideal são ${st.ram_minima_gb} GB. Feche programas pesados.`;
  }
  return `Modelo ${st.modelo}: instalado.`;
}

async function refreshSemCota() {
  clearTimeout(semCotaTimer);
  const text = document.getElementById('semcota-status');
  const btn = document.getElementById('semcota-download');
  const bar = document.getElementById('semcota-progress');
  try {
    const st = await (await fetch('/api/modelo_local/status')).json();
    text.textContent = semCotaText(st);
    btn.style.display = st.ollama && !st.instalado && !st.baixando ? 'inline-flex' : 'none';
    btn.textContent = `Baixar modelo (${String(st.tamanho_gb).replace('.', ',')} GB)`;
    bar.style.display = st.baixando ? 'block' : 'none';
    bar.value = st.pct || 0;
    if (selectedOptions.provider === 'sem_cota' && (st.baixando || !st.ollama)) {
      semCotaTimer = setTimeout(refreshSemCota, st.baixando ? 2000 : 6000);
    }
  } catch (e) {
    text.textContent = 'Não foi possível consultar o modelo.';
  }
}

async function downloadSemCota() {
  const btn = document.getElementById('semcota-download');
  btn.disabled = true;
  try {
    const data = await (await fetch('/api/modelo_local/baixar', { method: 'POST' })).json();
    if (!data.ok) alert(data.error || 'Não foi possível baixar o modelo.');
  } catch (e) {
    alert('Erro de conexão ao baixar o modelo.');
  }
  btn.disabled = false;
  refreshSemCota();
}
