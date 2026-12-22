"""
ficha_routes.py - Rotas de "Revisar falas" e "Personagens" (modo "Sem cota").

GET  /api/falas_genero?path=  falas que mudam com quem fala, personagens da obra e nomes sugeridos.
GET  /api/falas_genero/pagina a página pronta, para ver no desenho quem está falando.
POST /api/falas_genero        {path, id, quem, personagem}: troca a versão e refaz só aquela página.
POST /api/personagens         {path, personagens}: salva nomes e gêneros na ficha da obra.
Só aceitam capítulos dentro das pastas permitidas e passam pelo portão do server.py.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import threading

from flask import Blueprint, jsonify, request, send_file

import auto_translate
import escolhas_genero
import ficha_obra
import modelo_local
import modo_local
import tradutor_local

_redo_lock = threading.Lock()


def busy():
    """Uma página está sendo refeita? Quem começa uma tradução precisa esperar."""
    return _redo_lock.locked()


def _translate_now(cfg, data_dir, out_dir):
    """Traduz na hora a versão que falta (pista forte guarda só uma)."""
    def translate(text, gender):
        ok, msg = modelo_local.check_ready(cfg, data_dir)
        if not ok:
            raise RuntimeError(msg)
        opts = tradutor_local.make_engine(cfg, data_dir)[2]
        origem = escolhas_genero.load(os.path.join(out_dir, "cache"))["origem"]
        ficha = ficha_obra.load_ficha(ficha_obra.resolve_ficha_path(origem)) if origem else None
        try:
            with modo_local.only_local(allow_google=False):
                return tradutor_local.translate_as(text, gender, opts, auto_translate, ficha=ficha)
        finally:
            modelo_local.unload(cfg)
    return translate


def make_blueprint(load_config, is_path_allowed, data_dir, job_running):
    bp = Blueprint("ficha_routes", __name__)

    def chapter(path):
        """(pasta, dados do capítulo, erro)."""
        path = str(path or "").strip('"\' ')
        if not path or not is_path_allowed(path):
            return None, None, (jsonify({"ok": False, "error": "Caminho fora das pastas de mangás permitidas."}), 403)
        data = escolhas_genero.load(os.path.join(path, "cache"))
        if not data["origem"]:
            return None, None, (jsonify({"ok": False, "error": "Este capítulo ainda não foi traduzido no modo Sem cota "
                                         "da v0.10. Traduza de novo com Sem cota para revisar as falas."}), 404)
        return os.path.abspath(path), data, None

    def ficha_of(data):
        path = ficha_obra.resolve_ficha_path(data["origem"])
        return path, ficha_obra.load_ficha(path, obra=os.path.basename(data["origem"]))

    @bp.route("/api/falas_genero")
    def falas():
        _, data, err = chapter(request.args.get("path"))
        if err:
            return err
        _, ficha = ficha_of(data)
        known = {ficha_obra.normalize_key(p["original"]) for p in ficha["personagens"]}
        items = [dict({k: v.get(k, "") for k in ("pagina", "orig", "M", "F", "quem", "personagem")}, id=key,
                      revisar=escolhas_genero.needs_review(v)) for key, v in data["falas"].items()]
        return jsonify({"ok": True, "falas": items, "personagens": ficha["personagens"],
                        "sugestoes": [s for s in data.get("sugestoes") or [] if ficha_obra.normalize_key(s[0]) not in known]})

    @bp.route("/api/falas_genero/pagina")
    def pagina():
        out_dir, _, err = chapter(request.args.get("path"))
        path = None if err else escolhas_genero.page_file(out_dir, request.args.get("pagina"))
        return err or (send_file(path, max_age=0) if path else ("", 404))

    @bp.route("/api/falas_genero", methods=["POST"])
    def escolher():
        body = request.get_json(silent=True) or {}
        out_dir, _, err = chapter(body.get("path"))
        if err:
            return err
        if job_running():
            return jsonify({"ok": False, "error": "Há uma tradução em andamento. Espere terminar para trocar falas."}), 409
        cfg = load_config()
        with _redo_lock:
            try:
                item = escolhas_genero.choose(os.path.join(out_dir, "cache"), str(body.get("id") or ""), body.get("quem"),
                                              body.get("personagem"), translate=_translate_now(cfg, data_dir, out_dir))
                escolhas_genero.redo_page(auto_translate.process_manga, cfg, out_dir, item["pagina"])
            except KeyError as e:
                return jsonify({"ok": False, "error": str(e.args[0])}), 404
            except (RuntimeError, OSError) as e:
                return jsonify({"ok": False, "error": str(e)}), 500
        return jsonify({"ok": True, "texto": item[item["quem"]], "M": item.get("M", ""), "F": item.get("F", "")})

    @bp.route("/api/personagens", methods=["POST"])
    def personagens():
        body = request.get_json(silent=True) or {}
        _, data, err = chapter(body.get("path"))
        if err:
            return err
        if job_running():
            return jsonify({"ok": False, "error": "Há uma tradução em andamento. Espere terminar para salvar."}), 409
        path, ficha = ficha_of(data)
        cleaned = [p for p in map(ficha_obra.clean_personagem, body.get("personagens") or []) if p]
        ficha["personagens"] = cleaned[:ficha_obra.MAX_PERSONAGENS]
        if not ficha_obra.save_ficha(ficha, path):
            return jsonify({"ok": False, "error": "Não foi possível salvar a ficha."}), 500
        return jsonify({"ok": True, "personagens": ficha["personagens"]})

    return bp
