"""
genero_fala.py - Quem está falando: homem, mulher ou não dá para saber? Só código, sem IA.

- speaker: pistas do texto original. Pista forte vale sozinha; fraca vale, mas a fala vai para conferência.
- varies/differs: a tradução tem palavra que muda com o gênero? as duas versões mudam mesmo?
- by_elimination: a página cita dois personagens e a fala chama um deles; quem fala deve ser o outro (fraca).
- suggest_names: nomes repetidos ao lado de さん, くん, 씨... Sugere o NOME, nunca o gênero.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import re
from collections import Counter

import ficha_obra

_END = r"(?=[\s!?.,…~、。！？♡♥]|$)"
# (padrão, gênero, forte)
_CLUES = [(re.compile(p, re.I), g, strong) for p, g, strong in (
    # Japonês: pronome de quem fala e fim de frase. 私 não diz nada; 僕 também é usado por mulheres
    (r"俺(?!様の|たち全員)", "M", True),
    (r"(?:^|[\s、。！？…])(?:わし|ワシ|儂)(?=[はがもにをの、])", "M", True),
    (r"あたし|アタシ", "F", True),
    (r"(?:わよ|わね|かしら)(?=[\s!?.…~、。！？♡♥]|$)", "F", True),
    (r"僕|ボク", "M", False),
    # Coreano: só quando chama a pessoa. "네 오빠" (seu irmão) pode ser dito por qualquer um
    (r"^(?:오빠|언니)" + _END, "F", True),
    (r"[,!?.…~]\s*(?:오빠|언니)[\s!?.…~]*$", "F", True),
    (r"^(?:형|누나)" + _END, "M", True),
    (r"[,!?.…~]\s*(?:형|누나)[\s!?.…~]*$", "M", True),
    # Chinês
    (r"老娘|本姑娘|本小姐", "F", True),
    (r"本少爷|本少爺|本大爷|本大爺", "M", True),
    # Inglês e espanhol: só o que a própria frase declara
    (r"\bi(?:'|’)?\s?a?m (?:a|the|your|her|his) (?:\w+ )?(?:man|guy|boy|husband|father|dad|brother|boyfriend|son|king|prince)\b", "M", True),
    (r"\bi(?:'|’)?\s?a?m (?:a|the|your|her|his) (?:\w+ )?(?:woman|girl|wife|mother|mom|sister|girlfriend|daughter|queen|princess)\b", "F", True),
    (r"\b(?:estoy|me siento|me qued[eé]|soy) (?:muy |tan |un poco |bien )?\w{2,}(?:ad|id|os)o\b", "M", True),
    (r"\b(?:estoy|me siento|me qued[eé]|soy) (?:muy |tan |un poco |bien )?\w{2,}(?:ad|id|os)a\b", "F", True),
)]
# "Do you think I'm a girl?" e "if I'm a man" não declaram nada
_DOUBT_RE = re.compile(r"\b(?:if|think|thought|like|not|as if|si|como si|no)\b[^.!]*\b(?:i\s?(?:'|’)?\s?a?m|estoy|soy)\b", re.I)

_WORD_RE = re.compile(r"[a-zà-öø-ÿ]+", re.I)
_VARIABLE_END_RE = re.compile(r"^\w{2,}(?:ad|id|os|iv|inh|ent|ern|ulh|ead)[oa]s?$", re.I)
_VARIABLE = {w for base in ("pront sozinh mesm cert lind bel bonit fei louc doid bêbad grávid mort viv nu nov velh burr bob "
                            "tol fraco frac quiet fart ric ment sér séri só solteir virge promíscu safad put gostos fals limp suj "
                            "molhad mans calm fof magr gord alt baix únic própri últim primeir segund outr fil filh menin garot "
                            "amig espos cunhad tí prim net exaust confus honest satisfeit tont atent maluc esquisit perfeit "
                            "intrus escrav loir moren ruiv adult médic assassin inteir").split() for w in (base + "o", base + "a")}
_SPECIAL = {"bom": "boa", "mau": "má", "nu": "nua", "cru": "crua", "um": "uma", "algum": "alguma", "nenhum": "nenhuma",
            "homem": "mulher", "rapaz": "moça", "rei": "rainha", "ator": "atriz", "herói": "heroína", "irmão": "irmã",
            "são": "sã", "cristão": "cristã", "campeão": "campeã", "chorão": "chorona", "bobão": "bobona", "ele": "ela"}
_FIXED = {"lado", "estado", "cuidado", "passado", "pedido", "sentido", "marido", "comida", "saída", "nada", "cada", "ainda",
          "entrada", "cidade", "partida", "chegada", "caso", "coisa", "risada", "espada", "escada", "estrada", "ouvido",
          "vestido", "tamanho", "resultado", "significado", "sábado", "feriado", "sobrinha", "cozinha", "minha", "tinha",
          "vinha", "inferno", "momento", "sentimento", "dentro", "centro", "vento", "tempo", "mundo", "medida", "subida"}


def speaker(text):
    """("M"/"F"/None, pista forte?). Duas pistas fortes contrárias: não dá para saber."""
    text = str(text or "").strip()
    strong, weak = set(), set()
    for rx, gender, is_strong in _CLUES:
        m = rx.search(text)
        if not m:
            continue
        if m.group(0)[:1].isascii() and ("?" in text or _DOUBT_RE.search(text)):
            continue
        (strong if is_strong else weak).add(gender)
    if strong:
        return (strong.pop(), True) if len(strong) == 1 else (None, False)
    return (weak.pop(), False) if len(weak) == 1 else (None, False)


def _words(text):
    return [w.lower() for w in _WORD_RE.findall(str(text or ""))]


def varies(translation):
    """A tradução tem palavra que PODE mudar com o gênero? Na dúvida, sim: só custa uma tradução a mais."""
    return any(w not in _FIXED and (w in _VARIABLE or w in _SPECIAL or w in _SPECIAL.values() or _VARIABLE_END_RE.match(w))
               for w in _words(translation))


def _feminine(word):
    if word in _SPECIAL:
        return _SPECIAL[word]
    for end, fem in (("os", "as"), ("o", "a"), ("ores", "oras"), ("or", "ora"), ("ês", "esa"), ("ão", "ona")):
        if word.endswith(end) and len(word) > len(end) + 1:
            return word[:-len(end)] + fem
    return None


def differs(masc, fem):
    """As duas versões mudam numa palavra de gênero ("cansado"/"cansada") ou trocam por outra que também
    varia ("morto de cansaço"/"exausta")? Trocar só a ordem ou um sinônimo sem gênero não conta."""
    a, b = set(_words(masc)), set(_words(fem))
    if any(_feminine(w) in b - a for w in a - b):
        return True
    return any(w.endswith(("o", "os")) and varies(w) for w in a - b) and any(w.endswith(("a", "as")) and varies(w) for w in b - a)


def by_elimination(text, page_texts, ficha):
    """Gênero do outro personagem quando a página cita só dois e esta fala chama um deles pelo nome. Pista fraca."""
    people = (ficha or {}).get("personagens") or []
    page = ficha_obra.normalize_key(" ".join(page_texts))
    here = ficha_obra.normalize_key(text)
    cited = [p for p in people if ficha_obra.mentions(ficha_obra.normalize_key(p["original"]), page)]
    called = [p for p in cited if ficha_obra.mentions(ficha_obra.normalize_key(p["original"]), here)]
    if len(cited) != 2 or len(called) != 1:
        return None
    other = next(p for p in cited if p is not called[0])
    return other["genero"] if other["genero"] in ("M", "F") else None


_NAME_RES = (re.compile(r"([ァ-ヶー]{2,8}|[一-龯]{1,4})(?:さん|くん|君|ちゃん|様|先輩)"),
             re.compile(r"(?<![가-힣])([가-힣]{2,3})\s?(?:씨|선배|님)(?![가-힣]{2})"),
             re.compile(r"\b([A-Z][A-Za-z]{2,14})-?(?:san|kun|chan|sama|senpai|SAN|KUN|CHAN|SAMA|SENPAI)\b"))
_NOT_NAMES = {"客", "皆", "神", "王", "姫", "奥", "旦那", "お母", "お父", "兄", "姉", "父", "母", "선생", "손님"}


def suggest_names(texts, ficha=None, minimum=3):
    """[(nome, vezes)] dos nomes repetidos que ainda não estão na ficha."""
    known = {ficha_obra.normalize_key(p["original"]) for p in (ficha or {}).get("personagens") or []}
    count = Counter(m.group(1) for t in texts for rx in _NAME_RES for m in rx.finditer(str(t or "")))
    return [(n, c) for n, c in count.most_common(12)
            if c >= minimum and n not in _NOT_NAMES and ficha_obra.normalize_key(n) not in known]
