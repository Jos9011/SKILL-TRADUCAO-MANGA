# Modo "Sem cota", etapa 1: plano de implementação

> **Para agentes:** usar superpowers:executing-plans, tarefa por tarefa.

**Objetivo:** traduzir um capítulo inteiro no PC com o Hy-MT2 7B, sem nenhum pedido às IAs de nuvem.

**Arquitetura:** `provider: "sem_cota"` faz o `process_manga` rodar com as chaves removidas e com uma trava global ligada. A tradução de cada página desvia para `tradutor_local.py`, que manda uma fala por vez ao Ollama pelo modo direto. O Google só entra por fala, como reserva.

**Tecnologias:** Python 3.12, Flask, Ollama (`/api/generate`, `raw: true`), JS clássico, `unittest`/`pytest`.

**Desenho:** `docs/superpowers/specs/2026-12-21-modo-sem-cota-design.md`. Esta etapa cobre os itens 1 e 2 da seção 8. Gênero e telas de personagens são as etapas 3 e 4, com plano próprio depois do teste com páginas reais.

## Restrições gerais

- Módulo novo com menos de 300 linhas; nenhuma chave no Git; textos de tela em português.
- Modelo `hf.co/unsloth/Hy-MT2-7B-GGUF:Q4_K_M`; temperatura 0; `repeat_penalty` 1.05; `num_ctx` 4096.
- Servidor próprio do modo: `modelo_local_host`, padrão `http://127.0.0.1:11434` (o `ollama_host` pode apontar para o Colab).
- O download só começa com clique. Os modos atuais não mudam.
- Versão 0.9.0 (`python version.py bump medio`).

## Foco de revisão

1. Chaves de nuvem configuradas ou em variável de ambiente: nenhum pedido sai.
2. "Avaliar tradução" num capítulo feito Sem cota: refaz Sem cota.
3. Ollama cai no meio do capítulo: as falas restantes não vão todas em silêncio para o Google; o trabalho para com aviso e o cache fica salvo.
4. Botão Parar durante o capítulo: responde entre uma fala e outra.
5. Leitura "IA Vision" escolhida junto com Sem cota: usa a leitura automática local.

## Tarefa 1: trava da nuvem (`modo_local.py`)

- Testes: `tests/test_modo_local.py`
- Produz: `PROVIDER = "sem_cota"`, `is_on(cfg) -> bool`, `sanitize(cfg) -> dict`, `only_local(allow_google=True)` (contexto), `active() -> bool`, `guard(nome)` (levanta `NuvemBloqueada`), `google_allowed() -> bool`, `mark(cache_dir, on)`, `marked(cache_dir) -> bool`.
- [ ] Testes: `sanitize` zera as 6 opções de chave, liga `gemini_chapter`/`revisor` em falso e não altera o original; `guard` só levanta dentro de `only_local`; cada `query_*` de Groq, OpenRouter e Gemini, `query_ollama_vision`, `gemini_text.chat` e `execute_translation_request` levanta `NuvemBloqueada` sem abrir conexão; Google bloqueado devolve o original.
- [ ] Implementar e pôr `modo_local.guard(...)` na primeira linha dessas funções.

## Tarefa 2: modelo no PC (`modelo_local.py`)

- Testes: `tests/test_modelo_local.py`
- Produz: `MODEL`, `host_from(cfg)`, `status(cfg) -> {ollama, instalado, ram_livre_gb, baixando, pct, erro}`, `check_ready(cfg) -> (ok, mensagem)`, `start_download(cfg)`, `best_options(cfg, data_dir) -> {"num_gpu": 0} | {}`, `unload(cfg)`.
- [ ] Testes: Ollama desligado, modelo ausente e RAM abaixo de 5 GB dão mensagens diferentes; modelo já carregado dispensa a RAM; o download lê o andamento em partes e guarda erro; a medição escolhe o mais rápido, é feita uma vez e, se a placa falhar, fica no processador.

## Tarefa 3: tradutor (`tradutor_local.py`)

- Testes: `tests/test_tradutor_local.py`
- Consome: tarefas 1 e 2.
- Produz: `build_prompt(texto, anteriores, ficha, glossario) -> str`, `translate_line(...) -> str`, `translate_page(falas, engine_opts, at, ...) -> dict`.
- [ ] Testes: o pedido usa `raw: true` e o molde `<|startoftext|>…<|extra_0|>`; leva só nomes e termos que aparecem na fala, gênero da ficha e 3 falas anteriores; marcadores do molde dentro da fala são removidos; resposta inválida tenta de novo uma vez e depois vai ao Google, entrando em `_fallback_originals`; queda de conexão levanta `OllamaParou`; o aviso de progresso é chamado a cada fala.

## Tarefa 4: encaixe no `auto_translate.py`

- Testes: `tests/test_sem_cota_fluxo.py` (com `process_manga` de verdade, OCR e modelo simulados, chaves configuradas e rede proibida).
- [ ] `init_ai_translation_engine` devolve o motor `hy_mt`; `translate_page_dialogue` e `translate_single_dialogue` desviam para o tradutor local; Líder e revisor rodam sem IA; `retranslate_with_audit_fixes` respeita a marca do capítulo.

## Tarefa 5: tela e rotas

- Criar `studio/modelo_routes.py` (`GET /api/modelo_local/status`, `POST /api/modelo_local/baixar`) e `studio/static/js/semcota.js`; alterar `translate.html`, `select.js`, `progress.js`, `job.js`, `index.html`, `server.py`, `manga_studio.spec`.
- [ ] `/api/start` recusa com mensagem clara (409) se `check_ready` falhar. Opção "Usar o Google se uma fala falhar" fica salva no navegador.

## Tarefa 6: conferência

- [ ] Todos os testes; uma página de verdade do OCR à imagem final; tela aberta no navegador; versão e `CONTEXTO_PROJETO.md`.
