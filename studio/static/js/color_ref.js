// v0.8.13: botão "Escolher imagem de referência" (antes era preciso digitar o caminho)
function chooseColorReference() {
  const input = document.getElementById('color-reference-file');
  if (input) input.click();
}

async function uploadColorReference(input) {
  const file = input && input.files && input.files[0];
  const status = document.getElementById('color-reference-status');
  if (!file) return;
  if (status) status.textContent = `Enviando ${file.name}...`;
  const form = new FormData();
  form.append('file', file);
  try {
    const res = await fetch('/api/color_reference/upload', { method: 'POST', body: form });
    const data = await res.json();
    if (!data.success) throw new Error(data.error || 'Falha ao enviar a imagem.');
    const pathEl = document.getElementById('color-reference-path');
    if (pathEl) pathEl.value = data.path;
    if (status) status.textContent = `Referência pronta: ${file.name} (${data.width}x${data.height}). As cores dela serão usadas por parte.`;
  } catch (e) {
    if (status) status.textContent = `Não foi possível usar a imagem: ${e.message}`;
  } finally {
    input.value = '';
  }
}
