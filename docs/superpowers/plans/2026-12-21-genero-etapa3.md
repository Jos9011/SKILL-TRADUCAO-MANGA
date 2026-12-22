# Gênero de quem fala: plano da etapa 3 (e o núcleo da etapa 4)

**Desenho:** `docs/superpowers/specs/2026-12-21-modo-sem-cota-design.md` (seções 4 a 6).
**Objetivo:** no modo Sem cota, acertar "cansado/cansada" por balão e deixar o usuário corrigir com um clique.
**Portão:** o usuário aprovou a qualidade do 7B num capítulo real de 51 páginas (21/12/2026).

**Por que juntar o clique:** as obras do usuário são quase todas em inglês, que quase não dá pistas de quem fala.
Sem a tela de conferência, a etapa 3 sozinha mudaria pouco.

1. **`genero_fala.py`** (só código): `speaker(texto) -> (M/F/None, forte)`, `varies(pt)`, `differs(m, f)`,
   `by_elimination(texto, página, ficha)`, `suggest_names(textos)`. Testes por idioma, com os casos "Não sei".
2. **`tradutor_local.py`**: `build_prompt(..., speaker=None)` e `translate_as(...)` (uma tentativa, sem Google).
3. **`escolhas_genero.py`**: `cache/generos.json` por página e balão; `run` (passada depois da tradução), `apply`
   (antes de diagramar), `choose` (clique) e `redo_page`. A escolha do usuário sobrevive à retradução.
4. **`auto_translate.py`**: três encaixes (passada, aplicação, `_so_paginas`) e a memória global sem falas que variam.
5. **`studio/ficha_routes.py`** + `personagens.js` + janela em `modals.html`; "Revisar falas" na Biblioteca.
6. Tradução real, versão, documentos.

**Fica para depois:** ajuste de quem ouve e a regra dos balões ligados (os dados de ligação não chegam à tradução).

**Casos que os testes precisam cobrir:** mesma fala em dois balões com gêneros diferentes; clique sem chamar o modelo
quando as duas versões existem; refazer uma página não mexe nas outras; Ollama caído no meio não perde escolhas;
capítulo traduzido em outro modo não usa escolhas antigas; tradução em andamento recusa o clique.
