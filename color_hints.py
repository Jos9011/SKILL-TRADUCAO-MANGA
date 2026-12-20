"""
color_hints.py - Referência de cores POR PARTE (v0.8.13): cabelo, olhos, pele e roupa com a cor da referência.

Antes (color_reference.py) só a média de cor da referência inteira puxava a página toda; a cor de cada parte
continuava escolhida pelo modelo (referência de cabelo loiro -> página com cabelo branco).
1. build_palette: a IA Vision aponta as partes na referência; a cor é medida nos PIXELS (não é palpite da IA).
2. page_hints: em cada página P&B a IA aponta as partes; a área fechada pelo traço em volta de cada ponto vira
   uma região com a cor da parte.
3. hint_tensor: regiões nos canais de dica do modelo (RGB em [-1, 1] + máscara); apply_hint_colors leva o tom
   (a*, b*) de cada região até a cor da referência, mantendo a sombra. Falha da IA = página colorida como antes.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import base64
import json

import cv2
import numpy as np

MAX_PARTS = 12
MAX_POINTS = 3
MAX_REGION_FRAC = 0.22   # região maior que isso vazou pelo traço (fundo): vira um disco pequeno
MIN_REGION_FRAC = 0.0004
LINE_GRAY = 70           # abaixo disso é traço/nanquim: nunca recebe cor de dica
HINT_STRENGTH = 0.95
MAX_MISSES = 3          # páginas seguidas sem dicas antes de desistir no capítulo

REF_PROMPT = (
    "Esta é uma imagem COLORIDA de referência de um mangá. Liste as partes coloridas importantes de cada "
    "personagem (cabelo, olhos, pele, roupa, acessórios) e objetos marcantes, no máximo 12. Para cada parte dê "
    "UM ponto [y, x] (escala 0-1000) bem no meio de uma área dessa parte com a cor típica, longe de linhas "
    "pretas, sombras fortes e brilhos. 'personagem' deve descrever a pessoa de forma reconhecível em outras "
    "páginas (ex.: 'mulher de cabelo longo e óculos na cabeça').\n"
    'Responda APENAS JSON: {"partes":[{"personagem":"...","parte":"cabelo","ponto":[500,500]}]}'
)
PAGE_PROMPT = (
    "Esta é uma página de mangá em PRETO E BRANCO. Partes conhecidas, vindas de uma referência de cores:\n{lista}\n"
    "Para cada parte que APARECE nesta página, dê até 3 pontos [y, x] (escala 0-1000) dentro da área dela, longe "
    "das linhas pretas e do texto dos balões. Não marque partes que não aparecem.\n"
    'Responda APENAS JSON: {{"pontos":[{{"id":1,"pontos":[[500,500]]}}]}}'
)


def encode_jpeg_b64(img_bgr, max_side=1280):
    h, w = img_bgr.shape[:2]
    s = min(1.0, max_side / float(max(h, w)))
    if s < 1.0:
        img_bgr = cv2.resize(img_bgr, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    ok, enc = cv2.imencode(".jpg", img_bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return base64.b64encode(enc.tobytes()).decode("ascii") if ok else ""


def parse_json(text):
    s = str(text or "").strip()
    if "</think>" in s:
        s = s.split("</think>")[-1]
    start = min([i for i in (s.find("{"), s.find("[")) if i >= 0] or [-1])
    if start < 0:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(s[start:])
        return data
    except ValueError:
        return None


def _point(p, h, w):
    """[y, x] em 0-1000 -> (x, y) em pixels, ou None."""
    try:
        y, x = float(p[0]), float(p[1])
    except (TypeError, ValueError, IndexError):
        return None
    if not (0 <= y <= 1000 and 0 <= x <= 1000):
        return None
    return int(round(x / 1000.0 * (w - 1))), int(round(y / 1000.0 * (h - 1)))


def sample_color(ref_bgr, xy, win=None):
    """Cor típica em volta do ponto (mediana, sem traço preto). Devolve (B, G, R) ou None."""
    h, w = ref_bgr.shape[:2]
    win = win or max(5, int(min(h, w) * 0.015))
    x, y = xy
    patch = ref_bgr[max(0, y - win):y + win + 1, max(0, x - win):x + win + 1].reshape(-1, 3)
    if patch.size == 0:
        return None
    keep = patch[patch.mean(axis=1) >= LINE_GRAY]
    if len(keep) < max(4, len(patch) // 5):
        return None
    return tuple(int(v) for v in np.median(keep, axis=0))


def build_palette(ref_bgr, vision_fn, log=print):
    """[{"id", "personagem", "parte", "bgr"}] a partir da referência colorida. [] se não deu."""
    if ref_bgr is None or vision_fn is None:
        return []
    try:
        data = parse_json(vision_fn(encode_jpeg_b64(ref_bgr), REF_PROMPT))
    except Exception as e:  # noqa: BLE001
        log(f"[!] Referência por partes: a IA não leu a referência ({type(e).__name__}: {str(e)[:120]}).")
        return []
    items = data.get("partes") if isinstance(data, dict) else data
    h, w = ref_bgr.shape[:2]
    palette = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or len(palette) >= MAX_PARTS:
            continue
        xy = _point(it.get("ponto") or [], h, w)
        bgr = sample_color(ref_bgr, xy) if xy else None
        parte = str(it.get("parte") or "").strip()[:40]
        if bgr is None or not parte:
            continue
        palette.append({"id": len(palette) + 1, "personagem": str(it.get("personagem") or "").strip()[:80],
                        "parte": parte, "bgr": bgr})
    if palette:
        log(f"[+] Referência por partes: {len(palette)} parte(s) com cor medida na referência "
            f"({', '.join((p['personagem'] + ' - ' if p['personagem'] else '') + p['parte'] for p in palette[:6])}).")
    else:
        log("[!] Referência por partes: nenhuma parte reconhecida; usando só o tom geral da referência.")
    return palette


GAP_STEPS = (2, 4, 7, 11)  # quanto o traço é engrossado para fechar pontas abertas (mechas de cabelo)


class LineRegions:
    """Áreas fechadas pelo traço, calculadas sob demanda com traço cada vez mais grosso."""

    def __init__(self, gray):
        sm = cv2.medianBlur(gray, 3)
        lines = cv2.adaptiveThreshold(sm, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 14) > 0
        self.lines = (lines | (sm < LINE_GRAY)).astype(np.uint8)
        self.cache = {}

    def labels(self, k):
        if k not in self.cache:
            thick = cv2.dilate(self.lines, np.ones((k, k), np.uint8)) > 0
            _n, lab = cv2.connectedComponents((~thick).astype(np.uint8), connectivity=4)
            lab[thick] = 0
            self.cache[k] = lab
        return self.cache[k]


def _label_at(labels, x, y, r):
    lab = int(labels[y, x])
    if lab:
        return lab
    win = labels[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]  # ponto num traço: área mais próxima
    vals, counts = np.unique(win[win > 0], return_counts=True)
    return int(vals[np.argmax(counts)]) if vals.size else 0


def region_from_point(gray, xy, regions=None):
    """Área fechada pelo traço em volta do ponto (bool HxW) ou None. Usa o traço mais fino que não vaza."""
    h, w = gray.shape[:2]
    x, y = xy
    if not (0 <= x < w and 0 <= y < h):
        return None
    regions = regions or LineRegions(gray)
    total = float(h * w)
    for k in GAP_STEPS:
        labels = regions.labels(k)
        lab = _label_at(labels, x, y, max(3, k + 2))
        if not lab:
            continue
        reg = labels == lab
        frac = float(reg.sum()) / total
        if frac < MIN_REGION_FRAC:
            break
        if frac <= MAX_REGION_FRAC:
            reg = cv2.dilate(reg.astype(np.uint8), np.ones((k + 2, k + 2), np.uint8)) > 0  # volta até o traço
            return reg & (regions.lines == 0) & (gray >= LINE_GRAY)
    # vazou para o fundo mesmo fechando as pontas, ou caiu numa área minúscula: disco pequeno em volta do ponto
    disk = np.zeros((h, w), np.uint8)
    cv2.circle(disk, (int(x), int(y)), max(4, int(min(h, w) * 0.02)), 1, -1)
    return (disk > 0) & (gray >= LINE_GRAY)


def page_hints(img_bgr, palette, vision_fn, log=print):
    """[(máscara bool HxW, (B, G, R))] para a página P&B. [] se não há paleta ou a IA falhou."""
    if not palette or vision_fn is None or img_bgr is None:
        return []
    lista = "\n".join(f"{p['id']}. {p['personagem'] + ' - ' if p['personagem'] else ''}{p['parte']}" for p in palette)
    try:
        data = parse_json(vision_fn(encode_jpeg_b64(img_bgr), PAGE_PROMPT.format(lista=lista)))
    except Exception as e:  # noqa: BLE001
        log(f"    [!] Referência por partes: página sem dicas ({type(e).__name__}); colorindo normalmente.")
        return []
    items = data.get("pontos") if isinstance(data, dict) else data
    by_id = {p["id"]: p for p in palette}
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if img_bgr.ndim == 3 else img_bgr
    h, w = gray.shape[:2]
    regions = LineRegions(gray)
    hints = []
    for it in items if isinstance(items, list) else []:
        try:
            part = by_id.get(int(it.get("id")))
        except (TypeError, ValueError, AttributeError):
            continue
        if not part:
            continue
        union = None
        for pt in (it.get("pontos") or [])[:MAX_POINTS]:
            xy = _point(pt, h, w)
            reg = region_from_point(gray, xy, regions) if xy else None
            if reg is not None and reg.any():
                union = reg if union is None else (union | reg)
        if union is not None:
            hints.append((union, part["bgr"]))
    return hints


def hint_tensor(hints, shape):
    """Canais de dica do modelo (4 x h x w): RGB em [-1, 1] nas regiões + máscara (1 onde há dica)."""
    h, w = shape
    out = np.zeros((4, h, w), np.float32)
    for mask, bgr in hints:
        m = cv2.resize(mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
        rgb = np.array([bgr[2], bgr[1], bgr[0]], np.float32) / 255.0 * 2.0 - 1.0
        for c in range(3):
            out[c][m] = rgb[c]
        out[3][m] = 1.0
    return out


def apply_hint_colors(color_bgr, hints, strength=HINT_STRENGTH):
    """Leva o tom de cada região até a cor da referência (a*, b* do Lab), mantendo a luz/sombra do modelo."""
    if not hints:
        return color_bgr
    h, w = color_bgr.shape[:2]
    lab = cv2.cvtColor(color_bgr, cv2.COLOR_BGR2Lab).astype(np.float32)
    for mask, bgr in hints:
        m = mask if mask.shape == (h, w) else cv2.resize(mask.astype(np.uint8), (w, h),
                                                          interpolation=cv2.INTER_NEAREST) > 0
        alpha = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5) * float(strength)
        target = cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2Lab)[0, 0].astype(np.float32)
        shade = np.minimum(lab[:, :, 0] / max(1.0, float(target[0])), 1.0)  # sombra escura = cor mais contida
        for c in (1, 2):
            want = 128.0 + (target[c] - 128.0) * shade
            lab[:, :, c] = lab[:, :, c] * (1.0 - alpha) + want * alpha
        # cor clara (cabelo branco/loiro) não pode ficar escura só porque o modelo escureceu a área
        lift = alpha * 0.5 * (target[0] > lab[:, :, 0])
        lab[:, :, 0] = lab[:, :, 0] * (1.0 - lift) + target[0] * lift
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_Lab2BGR)


def make_vision_fn(cfg, engine_opts=None):
    """Chamada de Vision do sistema (Gemini -> Groq -> OpenRouter) com assinatura fn(b64, prompt) -> texto."""
    import auto_translate as at
    opts = engine_opts if engine_opts is not None else {}

    def call(b64, prompt):
        errors = []
        for fn, kw in ((at.query_gemini_vision, {}), (at.query_groq_vision, {"max_tokens": 900}),
                       (at.query_openrouter_vision, {})):
            try:
                txt = fn(b64, prompt, cfg, engine_opts=opts, **kw)
                if txt and parse_json(txt) is not None:
                    return txt
            except Exception as e:  # noqa: BLE001
                errors.append(f"{fn.__name__}: {str(e)[:80]}")
        raise RuntimeError(" | ".join(errors) or "nenhuma IA Vision respondeu")
    return call


def prepare(reference, cfg=None, engine_opts=None, log=print):
    """Prepara a referência do capítulo: (perfil de tom geral, função de dicas por página ou None).
    Escreve no log por que a referência não pôde ser usada, em vez de ignorar calado."""
    if not reference:
        return None, None
    import color_reference
    ref_img, problem = color_reference.first_reference_image(reference)
    if problem:
        log(f"[!] Referência de cores NÃO usada: {problem}")
        return None, None
    profile = color_reference.extract_reference_profile(reference)
    log(f"[+] Referência de cores lida: {getattr(reference, 'strip', lambda: 'imagem')()}")
    if cfg is None or cfg.get("color_reference_parts", True) is False:
        return profile, None
    vision = make_vision_fn(cfg, engine_opts)
    palette = build_palette(ref_img, vision, log=log)
    if not palette:
        return profile, None
    st = {"pages": 0, "with_hints": 0, "misses": 0}

    def hints_for(img_bgr):
        if st["misses"] >= MAX_MISSES:  # IA recusando/sem resposta: não gasta mais tempo nem cota no capítulo
            return []
        st["pages"] += 1
        found = page_hints(img_bgr, palette, vision, log=log)
        st["with_hints"] += bool(found)
        st["misses"] = 0 if found else st["misses"] + 1
        if st["misses"] == MAX_MISSES:
            log(f"[!] Referência por partes: {MAX_MISSES} páginas seguidas sem dicas; o resto do capítulo usa a "
                "colorização normal.")
        if st["pages"] % 10 == 0 or st["misses"] == MAX_MISSES:
            log(f"[*] Referência por partes: dicas de cor em {st['with_hints']} de {st['pages']} página(s).")
        return found
    hints_for.stats = st
    return profile, hints_for
