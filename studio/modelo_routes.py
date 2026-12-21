"""
modelo_routes.py - Rotas do modelo do modo "Sem cota" (tela Traduzir).

GET  /api/modelo_local/status  Ollama ligado? modelo instalado? memória livre? andamento do download.
POST /api/modelo_local/baixar  começa a baixar (só com o clique do usuário).
As duas passam pelo portão do server.py (token ou Host/origem local).
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

from flask import Blueprint, jsonify

import modelo_local


def make_blueprint(load_config):
    bp = Blueprint("modelo_routes", __name__)

    @bp.route("/api/modelo_local/status")
    def modelo_status():
        return jsonify(dict(modelo_local.status(load_config()), ram_minima_gb=modelo_local.MIN_FREE_RAM_GB))

    @bp.route("/api/modelo_local/baixar", methods=["POST"])
    def modelo_baixar():
        cfg = load_config()
        st = modelo_local.status(cfg)
        if not st["ollama"]:
            return jsonify({"ok": False, "error": "Abra o Ollama antes de baixar o modelo."}), 409
        if st["instalado"]:
            return jsonify({"ok": True, "msg": "O modelo já está instalado."})
        modelo_local.start_download(cfg)  # se já estiver baixando, só segue o andamento
        return jsonify({"ok": True})

    return bp
