"""
sftp_routes.py - Rotas do envio para SFTP/NebulaFTP (v0.8.10).

POST /api/sftp/test    testa a conexão com os dados do formulário (senha vazia = usa a salva).
POST /api/sftp/upload  envia uma obra já traduzida da Biblioteca (pasta "<nome> [PT-BR]" + CBZ ao lado).
As duas passam pelo portão do server.py (token ou Host/origem local) e a de envio confere
is_path_allowed. A senha nunca volta nas respostas.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os

from flask import Blueprint, jsonify, request

import remote_storage

FORM_KEYS = ("save_destination", "sftp_host", "sftp_port", "sftp_user", "sftp_password",
             "sftp_remote_dir", "sftp_send", "sftp_keep_local")


def make_blueprint(load_config, is_path_allowed, data_dir):
    bp = Blueprint("sftp_routes", __name__)

    def _merged_cfg(body):
        cfg = dict(load_config() or {})
        for k in FORM_KEYS:
            if k in body and not (k == "sftp_password" and not body.get(k)):
                cfg[k] = body[k]
        return cfg

    @bp.route("/api/sftp/test", methods=["POST"])
    def sftp_test():
        res = remote_storage.test_connection(_merged_cfg(request.get_json(silent=True) or {}), data_dir)
        return jsonify(res)

    @bp.route("/api/sftp/upload", methods=["POST"])
    def sftp_upload():
        path = str((request.get_json(silent=True) or {}).get("path") or "")
        if not path or not os.path.isdir(path):
            return jsonify({"ok": False, "msg": "Pasta da obra não encontrada."}), 404
        if not is_path_allowed(path):
            return jsonify({"ok": False, "msg": "Caminho fora das pastas de mangás permitidas."}), 403
        cfg = load_config() or {}
        if not remote_storage.settings(cfg)["host"]:
            return jsonify({"ok": False, "msg": "Configure o servidor SFTP em Configurações > Onde salvar."}), 400
        folder = os.path.abspath(path).rstrip("\\/")
        cbz = folder + ".cbz"
        logs = []
        res = remote_storage.publish(cfg, folder, cbz if os.path.isfile(cbz) else None, data_dir, log=logs.append)
        res["log"] = logs[-5:]
        return jsonify(res), (200 if res.get("ok") else 502)

    return bp
