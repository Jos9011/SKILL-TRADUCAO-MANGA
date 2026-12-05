"""
layout_guard.py - Conferência final da diagramação (v0.8.12): nenhuma linha encosta no contorno do balão
nem sai da página, e a letra não encolhe à toa.

Problema real (pág. 15 do ISEKAI MESHIAMA VII): a área do texto era calculada antes (cavidade do balão,
geometria aproximada ou caixa do OCR), mas nada conferia o resultado. "DA GENITÁLIA," e "O DOCUMENTO"
passavam do contorno de um balão duplo, e "É IGUAL AO QUE O DOCUMENTO DIZ." saía com 9 px porque o
terço de baixo do balão está coberto por outro balão e o bloco ficava centrado justamente ali.

O que faz:
- free_span(): mede, na página LIMPA, o trecho claro contínuo em volta do eixo do texto em cada linha;
- settle(): procura o menor deslocamento (dx, dy) do bloco para todas as linhas caberem nesse trecho e
  dentro da página; se não existir, devolve None e quem chamou refaz a quebra mais estreita;
- measured_profile(): perfil de largura medido nos pixels (para refazer a quebra com a largura real);
- best_center(): quando o perfil do balão obriga a letra a encolher, tenta outras alturas do balão.
Escrever não apaga nada, então aqui só se mede e desloca: o texto nunca muda.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import numpy as np

LIGHT_THR = 160      # interior do balão limpo é ~255; contorno e traços ficam bem abaixo disso
EDGE_MARGIN = 6      # distância mínima da borda da página
INK_MARGIN = 4       # respiro mínimo entre a letra e o contorno
GLYPH_FRAC = 0.40    # metade da altura útil da letra em relação à entrelinha (acentos incluídos)


def _row_runs(light_rows, cx_local):
    """Para cada linha de pixels: (esquerda, direita) do trecho claro que contém cx (ou o mais próximo)."""
    h, w = light_rows.shape
    lefts = np.empty(h)
    rights = np.empty(h)
    for r in range(h):
        row = light_rows[r]
        c = int(min(max(cx_local, 0), w - 1))
        if not row[c]:
            near = np.where(row[max(0, c - 6):min(w, c + 7)])[0]
            if near.size == 0:
                lefts[r], rights[r] = c, c
                continue
            c = max(0, c - 6) + int(near[np.argmin(np.abs(near - min(c, 6)))])
        dark_l = np.where(~row[:c])[0]
        dark_r = np.where(~row[c:])[0]
        lefts[r] = (dark_l[-1] + 1) if dark_l.size else 0
        rights[r] = (c + dark_r[0] - 1) if dark_r.size else w - 1
    return lefts, rights


def _clean_dark(dark):
    """Tira restos minúsculos da limpeza (pontinhos isolados) para não derrubarem a largura."""
    try:
        import cv2
        n, lbl, st, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), connectivity=8)
        small = np.zeros(n, bool)
        small[1:] = st[1:, cv2.CC_STAT_AREA] < 10
        return dark & ~small[lbl]
    except Exception:
        return dark


class _Page:
    """Recorte da página limpa em volta do bloco, já binarizado (claro/escuro)."""

    def __init__(self, gray, cx, y0, y1, half_w, thr=LIGHT_THR):
        ih, iw = gray.shape[:2]
        self.iw, self.ih = iw, ih
        self.x0 = int(max(0, cx - half_w))
        self.x1 = int(min(iw, cx + half_w))
        self.y0 = int(max(0, y0))
        self.y1 = int(min(ih, y1))
        roi = gray[self.y0:self.y1, self.x0:self.x1]
        self.light = ~_clean_dark(roi < thr) if roi.size else np.zeros((0, 0), bool)

    def span(self, cx, ya, yb):
        """(L, R) em coordenadas da página: trecho claro em volta de cx nas linhas ya..yb (robusto)."""
        a, b = int(max(self.y0, ya)) - self.y0, int(min(self.y1, yb)) - self.y0
        if b <= a or self.light.size == 0:
            return float(cx), float(cx)
        lefts, rights = _row_runs(self.light[a:b], cx - self.x0)
        return float(np.percentile(lefts, 90) + self.x0), float(np.percentile(rights, 10) + self.x0)


def free_span(gray, cx, ya, yb, half_w=400, thr=LIGHT_THR):
    """Trecho claro contínuo em volta de cx entre as linhas ya..yb da página limpa."""
    return _Page(gray, cx, ya, yb, half_w, thr).span(cx, ya, yb)


def settle(gray, widths, cx, start_y, line_h, check_ink=True, max_dx=None, max_dy=None, thr=LIGHT_THR):
    """Menor (dx, dy) que deixa todas as linhas no claro e dentro da página; None se não houver.

    widths: largura de cada linha (px, já com contorno). start_y: centro da 1ª linha. Linhas centradas em cx.
    """
    if not widths:
        return 0.0, 0.0
    ih, iw = gray.shape[:2]
    n = len(widths)
    wmax = float(max(widths))
    max_dx = float(max_dx if max_dx is not None else max(14.0, 0.35 * wmax))
    max_dy = float(max_dy if max_dy is not None else line_h)
    half = GLYPH_FRAC * line_h
    page = None
    if check_ink:
        page = _Page(gray, cx, start_y - half - max_dy - 2, start_y + (n - 1) * line_h + half + max_dy + 2,
                     wmax / 2.0 + max_dx + 80, thr)
    dys = [0.0]
    step = line_h / 2.0
    k = 1
    while k * step <= max_dy + 0.5:
        dys += [-k * step, k * step]
        k += 1
    for dy in dys:
        lo, hi = -max_dx, max_dx
        ok = True
        for i, w in enumerate(widths):
            yc = start_y + dy + i * line_h
            ya, yb = yc - half, yc + half
            if ya < EDGE_MARGIN or yb > ih - EDGE_MARGIN:
                ok = False
                break
            L, R = float(EDGE_MARGIN), float(iw - EDGE_MARGIN)
            if page is not None:
                fl, fr = page.span(cx, ya, yb)
                L, R = max(L, fl + INK_MARGIN), min(R, fr - INK_MARGIN)
            lo = max(lo, L - (cx - w / 2.0))
            hi = min(hi, R - (cx + w / 2.0))
            if lo > hi:
                ok = False
                break
        if ok:
            return float(min(max(0.0, lo), hi)), float(dy)
    return None


def _best_effort(gray, widths, cx, start_y, line_h):
    """Bloco grande demais para o trecho claro: centraliza no trecho comum a todas as linhas (sem dy)."""
    if not widths:
        return None
    wmax = float(max(widths))
    max_dx = max(14.0, 0.35 * wmax)
    half = GLYPH_FRAC * line_h
    page = _Page(gray, cx, start_y - half - 2, start_y + (len(widths) - 1) * line_h + half + 2,
                 wmax / 2.0 + max_dx + 80)
    L, R = -1e9, 1e9
    for i in range(len(widths)):
        yc = start_y + i * line_h
        fl, fr = page.span(cx, yc - half, yc + half)
        L, R = max(L, fl), min(R, fr)
    if R <= L:
        return None
    dx = float(np.clip((L + R) / 2.0 - cx, -max_dx, max_dx))
    pdx, pdy = page_only(gray, widths, cx + dx, start_y, line_h)
    return dx + pdx, pdy


def page_only(gray, widths, cx, start_y, line_h):
    """Último recurso: só garante que o bloco fique dentro da página (dx, dy)."""
    ih, iw = gray.shape[:2]
    wmax = float(max(widths)) if widths else 0.0
    dx = 0.0
    if cx - wmax / 2.0 < EDGE_MARGIN:
        dx = EDGE_MARGIN - (cx - wmax / 2.0)
    elif cx + wmax / 2.0 > iw - EDGE_MARGIN:
        dx = (iw - EDGE_MARGIN) - (cx + wmax / 2.0)
    half = GLYPH_FRAC * line_h
    top, bot = start_y - half, start_y + (len(widths) - 1) * line_h + half
    dy = 0.0
    if top < EDGE_MARGIN:
        dy = EDGE_MARGIN - top
    elif bot > ih - EDGE_MARGIN:
        dy = (ih - EDGE_MARGIN) - bot
    return dx, dy


def measured_profile(gray, cx, y_top, y_bot, samples=9, thr=LIGHT_THR, pad=INK_MARGIN + 2):
    """[(fração, largura simétrica livre)] medido nos pixels entre y_top e y_bot; e a maior largura."""
    if y_bot - y_top < 8:
        return None, 0.0
    page = _Page(gray, cx, y_top - 4, y_bot + 4, 500, thr)
    band = max(3.0, (y_bot - y_top) / (2.0 * samples))
    prof = []
    for k in range(samples):
        f = k / float(samples - 1)
        yc = y_top + f * (y_bot - y_top)
        L, R = page.span(cx, yc - band, yc + band)
        prof.append((f, max(0.0, 2.0 * min(cx - L, R - cx) - 2 * pad)))
    wmax = max(w for _, w in prof)
    return (prof if wmax > 0 else None), wmax


def guard_block(gray, cx, start_y, fitted, width_of, refit=None, check_ink=True, y_top=None, y_bot=None,
                min_size=10):
    """Confere o bloco já quebrado e devolve (cx, start_y, font, lines, line_h, estado).

    estado: "ok" (nada mudou), "moved" (deslocado), "refit" (quebra refeita com a largura medida ou mais
    estreita), "page" (não coube no claro: só foi mantido dentro da página).
    width_of(line, font) -> largura; refit(target_w, profile) -> (font, lines, line_h) ou None.
    """
    font, lines, line_h = fitted
    w = [float(width_of(ln, font)) for ln in lines]
    r = settle(gray, w, cx, start_y, line_h, check_ink)
    if r is not None:
        return cx + r[0], start_y + r[1], font, lines, line_h, ("ok" if r == (0.0, 0.0) else "moved")
    if check_ink and refit is not None and lines:
        mid_y = start_y + (len(lines) - 1) * line_h / 2.0
        tries = []
        if y_top is not None and y_bot is not None:
            prof, wmax = measured_profile(gray, cx, y_top, y_bot)
            if prof and wmax >= 26:
                tries.append((wmax, prof))
        for k in (0.9, 0.8, 0.7):
            tries.append((max(w) * k, None))
        # Letra bem menor fica pior que encostar de leve: a quebra nova precisa manter >= 80% do tamanho
        floor_size = max(min_size, int(round(0.8 * getattr(font, "size", min_size))))
        for tw, pf in tries:
            res = refit(tw, pf)
            if not res or not res[1] or getattr(res[0], "size", 0) < floor_size:
                continue
            f2, l2, lh2 = res
            sy = mid_y - (len(l2) - 1) * lh2 / 2.0
            w2 = [float(width_of(ln, f2)) for ln in l2]
            r = settle(gray, w2, cx, sy, lh2, True)
            if r is not None:
                return cx + r[0], sy + r[1], f2, l2, lh2, "refit"
        # Não cabe nem refazendo: pelo menos centraliza no trecho claro (encosta o mínimo possível)
        r = _best_effort(gray, w, cx, start_y, line_h)
        if r is not None:
            return cx + r[0], start_y + r[1], font, lines, line_h, "page"
    dx, dy = page_only(gray, w, cx, start_y, line_h)
    return cx + dx, start_y + dy, font, lines, line_h, "page"


def best_center(fit, band_center, ok_size, centers=(0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8)):
    """fit(center) -> (font, lines, line_h). Se a letra ficou abaixo de ok_size com o centro original,
    tenta outras alturas e devolve (font, lines, line_h, center) com a maior letra (empate: mais perto)."""
    first = fit(band_center)
    if first is None or getattr(first[0], "size", 0) >= ok_size:
        return (*first, band_center) if first else None
    best, best_c = first, band_center
    for c in centers:
        if abs(c - band_center) < 0.05:
            continue
        res = fit(c)
        if res and res[1] and getattr(res[0], "size", 0) > getattr(best[0], "size", 0):
            best, best_c = res, c
    return (*best, best_c)
