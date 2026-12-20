"""
color_ref_routes.py - Envio da imagem de referência de cores (v0.8.13).

POST /api/color_reference/upload  recebe a imagem escolhida no botão "Escolher imagem de referência",
confere que é mesmo uma imagem e salva em <dados>/referencias_cor/. Devolve o caminho, que vai para o campo
de referência. Antes era preciso digitar o caminho; um caminho errado era ignorado sem aviso.
Passa pelo portão do server.py (token ou Host/origem local). Regra de Ouro: estritamente < 300 linhas.
"""

import os
import re
import time

from flask import Blueprint, jsonify, request

import color_reference

MAX_BYTES = 25 * 1024 * 1024
ALLOWED_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".avif")


def safe_name(filename):
    """Nome de arquivo seguro (sem pastas, sem '..', só caracteres comuns) com extensão de imagem."""
    base = os.path.basename(str(filename or "").replace("\\", "/"))
    stem, ext = os.path.splitext(base)
    ext = ext.lower() if ext.lower() in ALLOWED_EXTS else ".png"
    stem = re.sub(r"[^\w\- ]+", "_", stem).strip(" ._") or "referencia"
    return f"{stem[:60]}_{int(time.time())}{ext}"


def make_blueprint(data_dir):
    bp = Blueprint("color_ref_routes", __name__)
    target_dir = os.path.join(data_dir, "referencias_cor")

    @bp.route("/api/color_reference/upload", methods=["POST"])
    def upload_reference():
        f = request.files.get("file")
        if f is None:
            return jsonify({"success": False, "error": "Nenhuma imagem enviada."}), 400
        data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            return jsonify({"success": False, "error": "Imagem grande demais (máximo 25 MB)."}), 400
        img = color_reference.decode_image(data)
        if img is None:
            return jsonify({"success": False, "error": "O arquivo não é uma imagem que o sistema consiga abrir."}), 400
        os.makedirs(target_dir, exist_ok=True)
        path = os.path.join(target_dir, safe_name(f.filename))
        with open(path, "wb") as out:
            out.write(data)
        h, w = img.shape[:2]
        return jsonify({"success": True, "path": path, "name": os.path.basename(path), "width": w, "height": h})

    return bp
