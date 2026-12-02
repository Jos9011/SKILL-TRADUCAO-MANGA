// sftp.js - "Onde salvar as traduções": pasta, NebulaFTP/SFTP ou os dois (v0.8.10).
// A senha nunca é mostrada de volta: o campo fica vazio e, vazio, mantém a senha salva.

function _sftpEl(id) { return document.getElementById(id); }

function updateSftpFieldsVisibility() {
  const dest = (_sftpEl('cfg-save-destination') || {}).value || 'pasta';
  document.querySelectorAll('#set-destination .sftp-field').forEach(el => {
    el.style.display = dest === 'pasta' ? 'none' : '';
  });
}

function loadSftpSettings(cfg) {
  if (!_sftpEl('cfg-save-destination')) return;
  setSelectValueSafe('cfg-save-destination', cfg.save_destination, 'pasta');
  setSelectValueSafe('cfg-sftp-send', cfg.sftp_send, 'ambos');
  setSelectValueSafe('cfg-sftp-keep-local', cfg.sftp_keep_local === false ? 'false' : 'true', 'true');
  _sftpEl('cfg-sftp-host').value = cfg.sftp_host || '';
  _sftpEl('cfg-sftp-port').value = cfg.sftp_port || 2222;
  _sftpEl('cfg-sftp-user').value = cfg.sftp_user || '';
  _sftpEl('cfg-sftp-password').value = '';
  _sftpEl('cfg-sftp-password').placeholder = cfg.sftp_password ? '(senha salva; deixe vazio para manter)' : 'Senha do NebulaFTP';
  _sftpEl('cfg-sftp-remote-dir').value = cfg.sftp_remote_dir || '/MANGAS [PT-BR]';
  updateSftpFieldsVisibility();
}

function _sftpFormValues() {
  const port = parseInt(_sftpEl('cfg-sftp-port').value, 10);
  return {
    save_destination: _sftpEl('cfg-save-destination').value || 'pasta',
    sftp_send: _sftpEl('cfg-sftp-send').value || 'ambos',
    sftp_keep_local: _sftpEl('cfg-sftp-keep-local').value !== 'false',
    sftp_host: _sftpEl('cfg-sftp-host').value.trim(),
    sftp_port: Number.isFinite(port) ? port : 2222,
    sftp_user: _sftpEl('cfg-sftp-user').value.trim(),
    sftp_password: _sftpEl('cfg-sftp-password').value,
    sftp_remote_dir: _sftpEl('cfg-sftp-remote-dir').value.trim() || '/MANGAS [PT-BR]'
  };
}

function collectSftpSettings(cfg) {
  if (!_sftpEl('cfg-save-destination')) return;
  const v = _sftpFormValues();
  if (!v.sftp_password) delete v.sftp_password; // vazio = mantém a senha já salva
  Object.assign(cfg, v);
}

async function testSftpConnection() {
  const out = _sftpEl('sftp-test-result');
  out.innerHTML = '<span class="tag">Testando...</span>';
  try {
    const r = await fetch('/api/sftp/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(_sftpFormValues())
    });
    const d = await r.json();
    out.innerHTML = d.ok
      ? `<span class="tag ok">Ligado</span> ${escapeHtml(d.msg)}`
      : `<span class="tag err">Não conectou</span> ${escapeHtml(d.msg || 'Erro desconhecido.')}`;
  } catch (e) {
    out.innerHTML = `<span class="tag err">Erro de conexão</span> ${escapeHtml(String(e))}`;
  }
}

async function sendToSftp(path, name) {
  if (!confirm(`Enviar "${name}" para o servidor SFTP (NebulaFTP)?`)) return;
  try {
    const r = await fetch('/api/sftp/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: path })
    });
    const d = await r.json();
    alert(d.ok ? `Enviado: ${d.sent} arquivo(s) em ${d.remote}` : `Não foi enviado: ${d.msg}`);
  } catch (e) {
    alert('Erro de conexão ao enviar: ' + e);
  }
}
