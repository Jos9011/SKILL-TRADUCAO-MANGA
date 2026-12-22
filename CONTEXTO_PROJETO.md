# 📖 Manga Studio — Documento de Contexto do Projeto (Handoff para IA)

> **Finalidade deste documento:** Permitir que qualquer Inteligência Artificial (Claude, ChatGPT, Gemini, Cursor ou Antigravity em nova sessão) compreenda imediatamente todo o escopo, arquitetura técnica, regras mandatórias do projeto, histórico recente e o estado operacional atual do **Manga Studio**.

---

## 1. Identificação Geral do Projeto

* **Nome do Sistema:** **Manga Studio (PT-BR)**
* **Versão Oficial Atual:** **`v0.10.1 Beta` (`0.10.1-beta`)** / APK Android: **`v1.0.14-mobile` (versionCode 15)**
* **Autor / Proprietário:** **Jos9011**
* **Objetivo:** Plataforma completa de scanlation automatizado de alta fidelidade para mangás (japonês), manhwas (coreano), manhuas (chinês) e quadrinhos em inglês/espanhol com destino em **Português do Brasil (PT-BR)**.
* **Repositórios Oficiais no GitHub:**
  1. **`https://github.com/Jos9011/SKILL-TRADUCAO-MANGA`** (Versão PC Desktop e Google Colab Cloud com WebUI).
  2. **`https://github.com/Jos9011/MANGA-STUDIO-ANDROID`** (Aplicativo Nativo Android APK com backend Python embutido via Chaquopy).

---

## 2. Regras de Ouro do Projeto (MANDATÓRIAS PARA QUALQUER IA)

Qualquer IA que atuar neste projeto **DEVE OBEDECER RIGOROSAMENTE** às seguintes regras:

1. **A Regra das 300 Linhas (300-Line Rule):**
   * Nenhum arquivo de código novo ou refatorado deve ultrapassar **300 linhas**.
   * Módulos devem ser pequenos, coesos e desacoplados. Se um módulo crescer, divida-o (ex: separação entre rotas, limpeza de cavidade, diagramação, checagem de cotas).
2. **Regra de Versionamento SemVer Oficial:**
   * **Toda alteração publicada no sistema DEVE atualizar a versão** (`python version.py bump pequeno | medio | grande`).
   * A versão deve ser sincronizada em: `version.py`, `README.md`, `Colab_Manga_WebUI.ipynb`, `studio/server.py`, `studio/templates/index.html` e, no Android, `app/build.gradle`, `mobile_server.py`, `mobile_routes_translation.py`, `.github/workflows/build-apk.yml`.
3. **Zero Secrets no Git:**
   * **NUNCA** commitar chaves de API, tokens ou caminhos com senhas no GitHub.
   * O arquivo `config.json`, pastas de `uploads/`, caches e logs são estritamente cobertos pelo `.gitignore`.
4. **Isolamento de Repositórios:**
   * Manter `SKILL-TRADUCAO-MANGA` (PC/Colab) e `MANGA-STUDIO-ANDROID` (APK) como projetos independentes, porém com suas lógicas de negócio e versões perfeitamente alinhadas.
5. **Links Clicáveis no Chat:**
   * Sempre referenciar arquivos com formato markdown `[arquivo](file:///caminho/com/barras/normais)`.

---

## 3. Arquitetura e Pilares Técnicos do Sistema

O sistema é dividido em submódulos cooperativos:

### A. Arquitetura Cooperativa de Duas IAs (Dual Engine)
* **Agente 1 — Cartógrafo Espacial:**
  * Detecta a disposição geométrica de todos os balões da página.
  * Define a ordem de leitura correta (RTL - Direita para Esquerda / Cima para Baixo para mangás orientais).
  * Calcula o **orçamento de caracteres** de cada balão para impedir que o texto em português transborde a área útil.
* **Agente 2 — Sintetizador Literário / Contextualizador:**
  * Recebe o dossiê da página inteira de uma vez.
  * Compreende gênero dos personagens, duplo sentido, tom emocional e gírias de scanlation em PT-BR sem censura (+18).
  * Gera a tradução de todas as falas em bloco com coerência de cena.
* **Líder do Capítulo + Ficha da Obra (Fase 1, `lider_capitulo.py` / `ficha_obra.py`):**
  * Roda uma vez por capítulo, depois do OCR e antes do laço de tradução do `process_manga`.
  * Lê as falas do capítulo inteiro (sem repetição, cortadas e em partes para caber no limite de ~8k tokens por chamada do Groq) e devolve só novidades: personagens (nome PT-BR, gênero, nota) e termos fixos.
  * Onde grava (`ficha_caminho.py`): pastas soltas por capítulo ("Obra Ch.1", "Obra Ch.2") compartilham `.fichas_obra/<obra>.json` na pasta que as contém (nome da obra = nome da pasta sem "Ch.1", "Lesson 10", "Vol. 3", números e tags); com `Obra/Cap 1`, grava em `Obra/ficha_obra.json`; uma `ficha_obra.json` antiga na pasta do capítulo continua valendo. Só acrescenta; nunca sobrescreve; divergências vão para `"conflitos"`.
  * O Líder registra nomes completos ("Manabu Tokito"), põe apelidos na nota de quem os recebe e descarta palpites ("possível", "talvez").
  * Atenção: a lista do WebUI mostra a pasta da obra, não as subpastas de capítulo; por isso o padrão recomendado é pastas soltas por capítulo.
* **Correções de OCR (`ocr_text_fix.py`):** ordem das linhas por sobreposição vertical real (não mais faixas fixas de 22 px), caixa alta ("OTAKu" -> "OTAKU"), filtro de lixo ("h3") e rejeição de inglês residual em `is_valid_translation`. Também: U lido como L ("QLITE"), "2?" -> "...?", parênteses sem par, e proteção de nomes romanizados contra o wordninja ("TOKITO").
* **Texto sobre o desenho (v0.7.10, `is_text_over_art` / `clean_speech_bubble(..., in_balloon=)`):** fora de balão detectado e com menos de 50% de entorno claro, a limpeza recompõe o desenho por inpainting (em vez de pintar de branco) e o texto é desenhado no lugar da caixa OCR com contorno branco. Créditos ocidentais (`ocr_text_fix.is_credit_text`) não são traduzidos nem apagados.
* **Balão de cada fala (v0.7.12, `balloon_assign.py` / `balloon_color.py`):** a Trava 5 compara o balão com a união de todas as falas dele, com limites folgados para balões ovais altos (as Travas 1-4 do mapa continuam). Balão colorido claro (luma >= 135, não branco) é achado a partir da cor entre as letras: mancha fechada, compacta, borda diferente e sem furos longe do texto; a limpeza recompõe os furos por inpainting. Balão com fala mantida no original não é varrido inteiro. Antes da varredura, "..." numa linha só (o OCR não lê) é recolocado no começo/fim do texto. Sombra clara (cinza 200-249) perto do texto em balão branco é limpa.
* **Posição real das linhas (v0.7.12):** `wrap_balanced_ptbr` mede a largura de cada linha na altura onde ela fica (bloco centrado em `band_center`, preso ao topo/base) e respeita degraus internos do perfil; `compute_safe_text_region` mede larguras simétricas em volta do eixo do texto (quadros em "L"); em balão com degrau o texto fica na altura do original; quando o texto é recentrado na caixa OCR, vale a largura livre nas linhas originais (`free_width_around`).
* **Tipografia de quadros estreitos (`typography_ptbr.py`):** `wrap_balanced_ptbr` aceita mais de 8 linhas quando o quadro é alto e estreito (altura útil >= 1,8x a largura); o último recurso usa `wrap_hard_ptbr`, que nunca passa da largura (antes devolvia o texto numa linha só).
  * A ficha entra no prompt de cada lote do Agente 2 (antes do bloco do RAG). A chamada do Líder usa uma cópia do estado do motor, então nunca esgota nem troca o modelo do tradutor.
  * Config: `"ficha_obra"`, `"lider_capitulo"`, `"lider_model"` (padrão `openai/gpt-oss-120b`); variável `MANGA_FICHA=0` desliga tudo.
  * Ainda não portado para o `MANGA-STUDIO-ANDROID`.

### A2. Interface (v0.8.0) e versão Windows (.exe)
* **Interface:** `studio/templates/index.html` só monta a página; as telas ficam em `studio/templates/partials/*.html`, o estilo em `studio/static/css/*.css` (cores em `base.css`, modo escuro por `data-theme`/sistema) e a lógica em `studio/static/js/*.js` (scripts clássicos, funções globais, carregados em ordem no fim do `<body>`). Todo ID usado pelo JS precisa existir no HTML (`tests/test_library_search.py` confere). Fonte dos títulos: `studio/static/fonts/animeace2_reg.ttf` (sem Google Fonts: o .exe roda sem internet).
* **Pastas (`app_paths.py`):** `CODE_DIR` (código e recursos) e `DATA_DIR` (config, memória, regras, glossário, envios, caches, `models/`). Pelo código as duas são a pasta do projeto; no .exe, `DATA_DIR = %APPDATA%\MangaStudio` (ou `MANGA_STUDIO_DATA`) e a 1ª execução copia os dados de uma instalação antiga ("SISTEMA DE TRADUÇÃO"/"SKILL-TRADUCAO-MANGA" em Documentos) sem sobrescrever nada.
* **.exe:** `manga_studio_app.py` (entrada; `--pick-folder` abre o seletor de pastas, `--self-test` confere o pacote), `manga_studio.spec` (PyInstaller, pasta com o .exe), `requirements-desktop.txt` (RapidOCR fixo em 1.2.3) e `.github/workflows/build-exe.yml` (windows-latest: monta, roda o autoteste e publica `MangaStudio-vX.Y.Z-windows.zip` em Releases a cada push no `main`). `POST /api/shutdown` encerra o servidor (só local, sem tradução rodando).

### A3. Tradução sem depender das cotas (v0.8.1)
* **`quota_wait.py`:** com `"quota_fallback": "wait"` (padrão), quando todas as IAs ficam sem cota o roteador (`execute_translation_request`) espera 10 min e tenta de novo, até 12 h. O aviso passa pelo `progress_cb`, então Parar e Pausar continuam valendo. Com `"google"`, mantém o comportamento antigo (Google literal).
* **`chapter_context.py`:** cada lote do Agente 2 recebe as últimas falas traduzidas (original => tradução) das `context_pages` páginas anteriores (padrão 2) e dos lotes anteriores da mesma página, com no máximo 1.400 caracteres.
* **`gemini_text.py` e `chapter_translator.py`:**
  * O Gemini virou provedor de texto no roteador, depois do OpenRouter e antes do Ollama. Uma recusa por conteúdo não queima a chave.
  * Com `gemini_chapter` (padrão ligado) e uma chave Gemini, o capítulo inteiro vai em lotes de até 120 balões (sem cortar página), cada balão com o campo `pag`, e o resultado preenche o cache antes do laço por página.
* **`ollama_client.py`:**
  * Os pedidos levam `num_ctx` (`ollama_num_ctx`, padrão 16384), `think: false` e espera `ollama_timeout` (padrão 240 s).
  * O estado do servidor fica em cache por 5 min.
  * Escolha de modelo: qwen3 > translategemma > gemma3 > qwen2.5 > … O `dolphin-llama3:latest` antigo vale como automático.
  * `POST /api/test_ollama` mede tokens/s.
* **Provedor `auto`** (padrão na tela Traduzir): o Ollama vem primeiro se o servidor já responder, sem iniciar o servidor sozinho.
* **Notebook `Colab_IA_Local.ipynb`:** roda no Colab e no Kaggle, com `OLLAMA_CONTEXT_LENGTH`, teste PT-BR e URL do túnel em destaque.

### A4. Instalador da IA local no PC (v0.8.2)
* **Arquivos:** `Instalar_IA_Local.bat` chama `instalar_ia_local.ps1` (PowerShell 5.1, UTF-8 com BOM, CRLF).
* **O que o script faz:**
  * detecta a placa de vídeo dedicada e a VRAM (pelo registro);
  * escolhe o plano: 14 GB ou mais = qwen3:14b/16k/first; 10 GB = qwen3:8b/16k/first; 6 GB com 12 GB ou mais de RAM = qwen3:8b/8k/fallback; abaixo disso = gemma3:4b/8k/fallback (reserva dos planos 8b também é gemma3:4b; v0.8.3);
  * instala o Ollama (winget ou OllamaSetup.exe);
  * em AMD, liga `OLLAMA_VULKAN=1` e `GGML_VK_VISIBLE_DEVICES` com a GPU dedicada (via vulkaninfo);
  * baixa o modelo, mede tokens/s e troca para o modelo reserva abaixo de 6 tok/s;
  * grava `ollama_host`, `ollama_model`, `ollama_num_ctx`, `ollama_priority` e `ollama_timeout` no config.json, sem BOM.
* **Onde grava:** no config da pasta do projeto, se houver. No `%APPDATA%\MangaStudio\config.json` só se ele já existir ou se o script estiver junto do .exe, para não atrapalhar a migração da 1ª execução.
* **`-Simular`:** só detecta e mostra o plano. O GitHub Actions roda esse modo no Windows.
* **`ollama_priority`:** `"first"` (padrão) põe a IA local antes da nuvem no modo Automático. `"fallback"` deixa a nuvem primeiro, e o roteador tenta o Ollama antes de esperar a cota.

### A5. Andamento da IA local (v0.8.3)
* **Sintoma:** com a cota da nuvem esgotada, o registro parava em "Modelo 'qwen3:4b' ativo com sucesso!" e parecia travado.
* **Causa:** o pedido ao Ollama era sem streaming e sem nenhum log até a resposta. Num modelo parcial na CPU, uma página leva minutos.
* **`ollama_client.chat(..., label=modelo)`:**
  * usa streaming; o timeout vale por trecho recebido;
  * escreve "traduzindo...", um aviso a cada `HEARTBEAT_SECS` (30 s) e um resumo no fim (segundos, `prompt_eval_count`, `eval_count`, tokens/s);
  * um `{"error": ...}` no meio do stream vira RuntimeError.
* **`gpu_share()` + `describe_placement()`:** lê `/api/ps` (`size_vram`/`size`) depois do aquecimento e avisa quanto do modelo ficou no processador.
* **Cache de status:** com `ollama_model` fixo, ignora o modo adulto na chave, para não aquecer duas vezes.
* **Lote fora do formato JSON:** `translate_page_dialogue` avisa no registro antes de traduzir balão por balão.
* **Qwen3 pensando em voz alta:** confirmado no PC do usuário (Ollama ignorava `"think": false`). Cada balão batia nos 350 tokens de raciocínio (~64 s a 5,4 tok/s), a tradução saía cortada e era refeita.
  * `_no_think()` acrescenta `/no_think` (chave oficial do Qwen3) à mensagem de sistema, ou à última do usuário, só em modelos qwen3, sem alterar a lista original.
  * `clean_answer()` remove `<think>…</think>` e descarta raciocínio sem fechamento.
  * O `qwen3:4b` atual do Ollama é o Qwen3-4B-Thinking-2507 (context length 262144, `thinking default true`): nem `think: false` nem `/no_think` desligam. O instalador agora usa `gemma3:4b`, e `pick_model` só escolhe `qwen3:4b`/`*-thinking*` se não houver outro modelo (a escolha do usuário em Configurações sempre vence).

### A15. Modo "Sem cota" (v0.9.0, etapa 1 do desenho em `docs/superpowers/specs/2026-12-21-modo-sem-cota-design.md`)
* **Para quê:** traduzir capítulos inteiros no PC, sem gastar crédito, com o Hy-MT2 7B pelo Ollama.
* **`modo_local.py`:** `provider: "sem_cota"` roda o `process_manga` sem chaves (`sanitize`) e com uma trava (`only_local`/`guard`). Toda função que fala com Groq, OpenRouter, Gemini ou IA de visão recusa o pedido. **Função nova que chame IA de nuvem precisa de `modo_local.guard(...)` na primeira linha.** A marca `cache/sem_cota.flag` faz o "Avaliar tradução" refazer o capítulo no mesmo modo.
* **`modelo_local.py`:** avisa antes de começar (Ollama desligado, modelo ausente, menos de 5 GB livres), baixa o modelo com clique e mede uma vez por dia as divisões entre placa e processador (`modelo_local.json` na pasta de dados). Usa `modelo_local_host`, não `ollama_host`.
* **`tradutor_local.py`:** uma fala por pedido, em `/api/generate` com `raw: true` e o molde oficial; o molde deduzido pelo Ollama descartou a fala no 1.8B. Falha: tenta sem contexto, depois Google (`sem_cota_google`). Se o Ollama cair, o capítulo para e o cache fica salvo.
* **Medição da placa (corrigida na v0.9.1):** a v0.9.0 mandava a 2ª medição sem `num_gpu`, o Ollama reaproveitava o modelo já carregado e o processador era medido duas vezes. **Sempre mandar `num_gpu` explícito.** Na RX 5600 XT (6 GB): 7,6 tokens/s no processador, 16,1 com 24 camadas na placa, 9,8 com todas.
* **Gênero de quem fala (v0.10.0, plano em `docs/superpowers/plans/2026-12-21-genero-etapa3.md`):** `escolhas_genero.run` roda depois do laço de tradução e grava `cache/generos.json` por página e balão (`"1:2"`), com as versões M e F, quem fala e a origem da decisão (`voce`, `pista`, `pista_fraca`, `nao_sei`). `apply` troca o `translated_text` antes de diagramar. Pista forte guarda uma versão só; a outra é traduzida no clique.
* **Refazer uma página:** `redo_page` chama `process_manga` com `_so_paginas: [n]`, que pula a verificação do modelo, a tradução, o leitor, os avisos e o SFTP, e troca só a página e o CBZ. Tradução em andamento recusa o clique (409), e o clique em andamento recusa `/api/start`.
* **Memória global:** fala que varia com o gênero nunca entra nela (`varying_texts`).
* **Ainda não feito do desenho:** ajuste de quem ouve ("você está cansado/cansada") e herança entre balões ligados.
* **Automático (v0.10.1, `auto_local.py`):** o passo 3 do roteador e a escolha inicial do motor usam o Hy-MT2 quando `provider == "auto"` e `check_ready` passa; vem antes do Ollama de conversa e da espera de cota. Só atende pedidos de falas (`dialogue_map` ou o prefixo de fala única). `OllamaParou` não derruba o capítulo: segue o caminho antigo. No meio do capítulo não roda a passada de gênero; falas que variam ficam fora da memória global. `ollama_priority: first` com Ollama ligado (Colab/Kaggle) não muda.
* **Placa AMD no Windows:** o Ollama precisa da variável de ambiente `GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM=1` (e ser reiniciado). Sem ela o Vulkan deixa os pesos na memória do PC: um modelo de 1,8B fez 11 tokens/s em vez de 113.
* **Líder e revisor** rodam sem IA: a ficha existente é usada e o revisor só avisa.
* **Pendente:** opção de instalar o Hy-MT2 7B no `instalar_ia_local.ps1`; portar para o Android.

### A14. Diagramação sem texto fora do balão (v0.8.12, `layout_guard.py`)
* **Sintoma** (pág. 15 do ISEKAI MESHIAMA VII Kouhen, chinês):
  * "DA GENITÁLIA," e "O DOCUMENTO" passavam do contorno de um balão grande;
  * "É IGUAL AO QUE O DOCUMENTO DIZ." saía com 9 px, embora o balão tivesse espaço;
  * "É ISSO AÍ..." (texto sobre o desenho) saía com 14 px.
* **Causa:**
  * o balão grande é duplo (dois lobos) com uma fala só. `balloon_merge.main_lobe_info` escolhia o lobo certo, mas a regra de "balão desalinhado" (~9239) trocava `safe_cx` pelo centro da caixa do OCR, que cobre os dois lobos e cai no pescoço entre eles;
  * o terço de baixo do balão pequeno está coberto por outro balão (perfil 110 px no meio, 24 px embaixo). O bloco ficava centrado em 0.5 e as linhas de baixo só cabiam com 9 px;
  * coluna vertical fina sobre o desenho: a largura vinha da coluna (x1.35);
  * nada conferia o resultado final na página.
* **Solução:**
  * `lobe_cut` em `process_manga`: com lobo escolhido, a regra de desalinhamento não roda;
  * `layout_guard.best_center`: com perfil de balão, se a letra fica abaixo do mínimo da página, tenta outras alturas (0.4, 0.6, 0.3...) e fica com a maior letra;
  * `_over_art` com caixa alta e estreita (altura > 2.5x largura): largura até 55% da altura (máx. 12% da página);
  * `layout_guard.guard_block` depois do posicionamento: mede em `cleaned_gray` (limiar 160, pontinhos < 10 px ignorados) o trecho claro em volta do eixo de cada linha e procura o menor deslocamento (até 35% da largura em x, uma entrelinha em y). Sem saída: refaz a quebra com o perfil medido nos pixels ou 90/80/70% da largura, só se a letra ficar em pelo menos 80% do tamanho; senão centraliza no trecho claro comum. Texto sobre o desenho e balão escuro só conferem a borda da página. Erro na conferência mantém o cálculo antigo.
* **Validação:** capítulo inteiro refeito com OCR e tradução do cache (reprodução idêntica pixel a pixel antes da mudança); ~70 falas deslocadas em 24 de 35 páginas, páginas 11, 14, 15, 19 e 20 conferidas à mão. `tests/test_layout_guard.py` (12 testes).
* **Pendente:** "AHH..." do balão estreito da pág. 14 ainda passa um pouco do contorno; balão duplo poderia dividir a fala entre os dois lobos como o original.

### A13. Revisor da tradução: Fase 3 da arquitetura multiagente (v0.8.11, `revisor_regras.py` + `revisor_llm.py`)
* **Sintoma:** erros que passavam até a página pronta:
  * fala longa demais, que saía miúda no balão;
  * nome diferente do que está na ficha ("SENHORITA" em vez de "KAEDE");
  * artigo do gênero errado ("o Kaede");
  * recusa do modelo no lugar da fala.

  O "Avaliar tradução" só pega esses erros quando o usuário roda à mão, depois que o capítulo está pronto.
* **Causa:** não havia revisão entre a tradução e a diagramação. As Fases 1 (ficha e líder, v0.7.6) e 2 (contexto entre páginas, v0.8.1) estavam feitas; faltava a Fase 3 do plano.
* **Solução:**
  * **Onde roda:** em `process_manga`, dentro do `try` da tradução, depois do laço de páginas. Assim vale também para o que o Gemini traduziu de uma vez e para o que veio do cache. O cache salvo no `finally` já leva as correções.
  * **`revisor_regras.py`** (só código, sem cota). Critérios:
    * `longa`: mais de 30% acima e mais de 10 caracteres acima do `max_chars` do Agente 1, recalculado por `build_page_spatial_dossier`;
    * `cjk`: sobrou japonês, chinês ou coreano;
    * `recusa`: `REFUSAL_RE`;
    * `sem_traducao`: o balão ficou sem tradução válida;
    * `nome`: o original cita um personagem da ficha (`ficha_obra.mentions`) e nenhuma parte do nome PT aparece (honoríficos ignorados). Nome de **1 ideograma** (楓, 優, 空) também é palavra comum (優しい = gentil): só conta com honorífico logo depois (さん, くん, 君, ちゃん, 様, 先輩, 先生, 殿, 씨, 님) ou quando o balão é só o nome;
    * `genero`: artigo ou tratamento do gênero contrário logo antes do nome PT, comparado sem acento.
  * `nome` e `genero` vão ao revisor como **"possível: ..."**, para manter a fala atual continuar sendo uma opção real.
  * **Ordem e limite:** os marcados são ordenados por gravidade (recusa, cjk, longa, nome, genero, sem_traducao) antes do corte de `revisor_max_baloes`. `sem_traducao` é ignorado em balão curto só com letras latinas ("KIRARA!", "OK", até 12 caracteres e 2 palavras), que fica igual de propósito.
  * **`revisor_llm.py`:**
    * o **revisor** usa o `revisor_model` (ou o `lider_model`, `gpt-oss-120b`), com cópia isolada do motor (`lider_capitulo.make_call_fn`). Contexto limpo: vê só original, tradução, `max_chars` e problemas, sem a ficha;
    * a **ponte**: o **escritor** (o motor normal) recebe a sugestão com o bloco da ficha e decide o `final`;
    * a versão nova só entra depois de `clean_ai_translation` mais `is_valid_translation` e de `revisor_regras.is_improvement` (não cria problema novo e resolve pelo menos um);
    * resposta do Google de emergência é descartada;
    * lotes de 8 balões, no máximo `revisor_max_baloes` (30) por capítulo;
    * `cache/revisor_estado.json` guarda a tradução já revisada de cada balão, para não revisar de novo. Só entra no estado o que o revisor de fato respondeu; se a cota falhar, o balão volta na próxima vez.
  * **Desligar:** `"revisor": false` ou `MANGA_REVISOR=0`. Sem IA (`engine_type is None`), só registra o aviso no log.
* **Testes:** `tests/test_revisor.py` cobre:
  * cada critério e as tolerâncias;
  * nome de 1 ideograma só com honorífico (優しいね e 空が青い não são marcados);
  * balão latino curto ignorado e ordem por gravidade;
  * a ponte aceita só melhorias;
  * o revisor não recebe a ficha e o escritor recebe;
  * falha de cota não marca o balão como revisado;
  * o estado evita revisar duas vezes;
  * desligado, sem IA e com limite zero;
  * resposta do Google descartada.
* **Pendente:** a Fase 4 (várias chaves em paralelo, um capítulo por chave, com os capítulos da mesma obra em sequência por causa da ficha).

### A12. Destino das traduções: pasta, NebulaFTP/SFTP ou os dois (v0.8.10, `remote_storage.py`)
* **Sintoma:** o Google Drive do usuário encheu e as traduções do Colab (gravadas em `MyDrive/MANGAS [PT-BR]`) não tinham outro lugar para ir.
* **Causa:** `process_manga` só gravava em pasta local/Drive (`base_drive_dir`). Não havia destino remoto.
* **Solução:**
  * **NebulaFTP** (github.com/samucamg/NebulaFTP): guarda os arquivos num canal do Telegram e fala **SFTP** (asyncssh, porta 2222, só senha, chave ssh-ed25519). Não é FTP, então `ftplib` não serve: usamos `paramiko` (import tardio, com mensagem amigável se faltar).
  * **Comportamento do NebulaFTP conferido no código dele:** `mkdir` não cria pastas intermediárias e dá erro se a pasta já existe (`ensure_remote_dirs` cria nível por nível). Depois do `close`, o `stat` devolve o tamanho real mesmo antes de o arquivo chegar ao Telegram (o `put` com confirmação funciona). O usuário comum vê `/` como `/<login>`. Enviar com o mesmo nome substitui o arquivo. Nomes com espaço, colchetes e acento são aceitos.
  * **Config** (`config.json`, fora do Git): `save_destination` (`pasta`/`nebula`/`ambos`), `sftp_host`, `sftp_port` (2222), `sftp_user`, `sftp_password`, `sftp_remote_dir` (`/MANGAS [PT-BR]`), `sftp_send` (`ambos`/`cbz`/`pasta`), `sftp_keep_local`.
  * **`process_manga`:** com `nebula`, `base_drive_dir` vira `remote_storage.staging_dir()` (`/content/MANGAS [PT-BR] (envio SFTP)` no Colab, `DATA_DIR/...` no PC). Depois do CBZ, `after_translation` envia as páginas e o `leitor.html` (sem `cache/`) para `<remote_dir>/<nome> [PT-BR]/` e o CBZ para `<remote_dir>/`. O resultado vai em `result["upload"]`. Falha nunca derruba a tradução e a cópia local fica. Com `sftp_keep_local=false`, apaga só o que foi enviado e mantém o cache.
  * **Segurança:** a chave do servidor é aceita na primeira conexão e guardada em `DATA_DIR/.sftp_known_hosts`; se mudar, a conexão é recusada (`_TOFU`, nada de `AutoAddPolicy` puro). Erros viram mensagens em português sem credenciais. A senha não volta em `/api/sftp/test` e o campo da UI fica vazio (vazio = mantém a salva).
  * **Rotas** (`studio/sftp_routes.py`, Blueprint): `POST /api/sftp/test` e `POST /api/sftp/upload` (obra da Biblioteca, com `is_path_allowed`). As duas passam pelo portão da v0.8.9. A pasta de envio entra em `_allowed_roots` e na varredura da Biblioteca.
  * **UI:** seção "Onde salvar" em Configurações (`static/js/sftp.js`) e "Mais > Enviar ao NebulaFTP" nos cards traduzidos.
  * **Dependência:** `paramiko` em `requirements-desktop.txt`, no `pip install` do Colab e em `hiddenimports` do spec.
* **Testes:** `tests/test_remote_storage.py` sobe um servidor SFTP de verdade (paramiko) que, como o NebulaFTP, não cria pastas intermediárias. Cobre envio completo, `cache/` ignorado, só CBZ, senha errada, troca da chave do servidor, servidor desligado, apagar a cópia local só depois de um envio confirmado, e as rotas.
* **Limite:** no Colab, `127.0.0.1` é o próprio Colab. O NebulaFTP no PC de casa só é alcançado com porta liberada mais DNS dinâmico, Tailscale, ou NebulaFTP numa VPS.

### A11. Proteções da auditoria de segurança (v0.8.9, `studio/security_guard.py`)
* **Sintoma:** a auditoria (skill security-audit, perfil quick, commit `8dee259`) confirmou cinco problemas. Quase todos terminavam no mesmo ponto: alguém de fora conseguia ler as chaves de `/api/config`.
  * HTML ou SVG de dentro de um CBZ baixado era servido no endereço do app.
  * Nome de arquivo com `&#39;` escapava do `onclick` dos cards.
  * Upload com nome `..` extraía na pasta de dados.
  * `open_reader` e `thumb` driblavam `is_path_allowed`.
  * No modo PC, o servidor não conferia Host nem origem (CSRF e DNS rebinding).
* **Causa:**
  * No modo sem token, a confiança vinha só do IP `127.0.0.1`.
  * `extractall` extraía todo tipo de arquivo.
  * `/read` servia qualquer arquivo que tivesse a marca `manga-studio-reader-v2`, e essa marca pode ser copiada.
  * `escapeQuotes` não codificava para HTML.
  * O filtro do nome de upload mantinha `..`.
* **Solução:**
  * **Portão do modo PC (`before_request` e `_is_local_request`):** o Host tem que ser `127.0.0.1`, `localhost` ou `[::1]`. Em métodos que alteram dados, `Sec-Fetch-Site` tem que ser `same-origin`/`none`, e `Origin` (se vier) tem que ter o mesmo host:porta. Pedidos sem esses cabeçalhos (curl, testes) continuam passando. O modo com token (Colab) não muda: o host do túnel é outro, e a proteção ali é o token com cookie `SameSite=Strict`.
  * **Arquivos:** `extract_images_only` extrai só imagens. Em `/read`, `leitor.html` é apagado e gerado de novo a cada abertura (se não houver imagem, a resposta é 404). Fora o leitor, só imagens são servidas, com `nosniff` e `CSP sandbox`. A pasta também precisa passar por `is_path_allowed`.
  * **Uploads:** `safe_child_dir` exige que o destino seja uma pasta filha direta de `UPLOAD_DIR`. Nomes vazios ou só com pontos viram `Manga_Upload`. O arquivo temporário recebe um nome com uuid. A pasta continua sem sufixo, para o envio em lotes cair sempre na mesma pasta.
  * **Caminhos:** `open_reader`, `open_folder` (só pasta) e `open_cbz` (só `.cbz`) exigem `is_path_allowed`. `thumb` confere o arquivo que será aberto (`split_archive_path`, que recusa `..` e caminho absoluto depois de `::`).
  * **JS (`core.js`):** `escapeHtml` também codifica aspas. `escapeQuotes` escapa para JS (inclusive quebras de linha e U+2028/2029) e depois para HTML.
  * **Chaves:** `/api/status` devolve `key` mascarada. `GET /api/config` continua devolvendo as chaves completas, de propósito: a UI testa, salva e restaura o perfil de chaves no navegador (`profile.js`). Com o portão de Host/origem e o XSS fechados, só a própria página do Studio lê essa rota.
* **Testes:** `tests/test_security_v089.py` (portão, uploads, CBZ, leitor, caminhos, miniatura, chave mascarada e `escapeQuotes` via node).
* **Pendente (reforços, não falhas):**
  * limite de tamanho dos uploads;
  * cookie `Secure` atrás do túnel;
  * `is_path_allowed` em `inspect_folder`, `drive/extract_all`, `rate_manga` e `audit_manga`;
  * actions do CI fixadas por SHA;
  * túnel do Ollama no Colab sem autenticação;
  * área ainda não auditada: conteúdo de arquivo e OCR entrando nos prompts e na memória da IA.

### A10. Ajustes medidos nas páginas originais (v0.8.8, `ocr_recover.py`)
* **Método:** o usuário mandou as págs. 11-15 originais (japonês) e a tradução dele (v0.8.6). Rodamos `process_manga` com o OCR real (PP-OCRv6_manga) e tradução fixa, comparando original x antes x agora.
* **"HUG!!" laranja sobre a janela** virava retângulo branco (v0.8.6) e, depois, letra meio apagada com mancha. `ocr_text_fix.is_latin_display`: em obra ja/ko/zh, texto só em letras latinas com até 2 palavras sai de `pages_data` (nem traduz, nem apaga).
* **`is_text_over_art`:** além de "entorno claro", exige papel liso. Arte = desvio do claro em volta > 9 e < 45% de branco puro (>= 245) dentro da caixa. Medido: HUG 10,8 / 33%; falas em balão 0-11,6 / 56-91%. Só o HUG mudou de categoria nas 5 páginas.
* **"どーしても" sem caixa:** o detector achou só "見たいの!!". `ocr_recover.find_uncovered_columns`: em balão fechado que já tem fala, tinta (cinza < 150 ou cor saturada) fora das caixas, longe do contorno, em forma de coluna, vai só para o reconhecedor (rot90). Aceita com confiança >= 0,80 e 2+ caracteres japoneses. Nas 5 páginas: 1 coluna achada, 0 falso positivo. Só no OCR japonês.
* **Nuvem com duas frases (pág 13):** a costura de fragmentos verticais (`_extract_page_blocks_tuned`) emendava "楓さんみたいな人が" com "マイケル君との" (mesmo x, vão branco). Agora não emenda quando colunas vizinhas terminam antes do vão E outras começam depois (dois blocos). `balloon_merge.order_columns`: colunas que se sobrepõem na vertical formam faixas; faixas de cima para baixo, colunas da direita para a esquerda (usado em `smart_group_bubbles` e `merge_group`).
* **Gotinhas de suor:** `is_noise_text` marca "っっ"/"つつ" (2-3 marcas, sem pontuação) e kana + letra latina de 2 caracteres ("いc"). "ッ!!", "っ…" e "っ" sozinho continuam sendo fala.
* **"SÉRIO... TÁ TUDO BEM...?" com 9 px:** `free_width_around` (menor largura livre nas linhas) caía para 30 px por um resto de traço; a largura agora tem piso de 95% da largura do texto original (fonte 14).
* **`balloon_merge.main_lobe_info`:** balão em "8" com uma fala só escreve no lobo que tem a maior parte do texto original. Busca numa cópia de 96 px (na resolução real a diagramação ficava 7x mais lenta).
* **Precisa de "forçar OCR" em capítulo já lido:** costura, resgate de coluna e ordem das colunas (rodam na hora do OCR). O resto vale na retradução normal.
* **Pendente:** "...SIM, ATÉ ENTÃO..." (pág 13, balão sobreposto por outro) e "A VOZ... SEGURA UM POUCO..." (pág 14, balão duplo de pescoço largo) ainda saem com 11 px; texto longo em nuvem pode encostar no contorno.

### A9. Fala inteira no balão certo (v0.8.7, `balloon_merge.py`)
* **Sintoma (págs. 11-15 de um capítulo japonês):** falas em pedaços ("KAEDE" / "ESSA AQUI É", "MAS" fora da frase, "I" solto, "ES...?" / "ISSO É..."), cada pedaço miúdo no lugar da sua coluna; sussurro pequeno num balão grande escrito com 9-11 px ("EU TAMBÉM, IGUAL, W").
* **Causa:**
  * `smart_group_bubbles` usava `find_box_balloon_id` com a Trava 5 em CADA linha. Uma coluna vertical japonesa é estreita, o balão é > 2,5x mais largo e era recusado; as colunas viravam falas separadas. A limpeza (`balloon_assign`, v0.7.12) já comparava com a união das falas, mas o agrupamento não.
  * Na diagramação, balão com mais de uma fala (`bid_usage_count > 1`) não usa a cavidade: vale a caixa OCR de cada pedaço.
  * `balloon_fits_text` recusa balão muito maior que o texto (área > 90 mil px², 2,5x mais largo); sem balão, `fit_text_ptbr` cai no último recurso (11 -> 9 px).
* **Solução:**
  * `smart_group_bubbles` usa `balloon_assign.assign_balloon_ids` (união das linhas).
  * `balloon_merge.merge_same_balloon` roda em `process_manga` antes da tradução (também corrige o OCR em cache): junta os pedaços do mesmo balão na ordem de leitura (colunas verticais da direita para a esquerda; japonês/chinês sem espaço, coreano com espaço).
  * `balloon_merge.lobe_clusters`: balão duplo ligado ("8") é afinado aos poucos (erosão); falas que caem em lobos diferentes não são juntadas (nem no OCR, nem na tradução).
  * `balloon_assign.layout_balloon_ids`: balão só para ESCREVER quando a fala está dentro dele, perto do centro (30%), e ele tem até 6% da página. Não varre (a Trava 5 continua valendo para a limpeza); a limpeza da caixa usa o modo de balão (não recompõe desenho).
  * Teste completo (`process_manga` com OCR e tradução simulados) reproduziu "MAS" / "KAEDE" / sussurro miúdo e confirmou a correção.
* **Pendente:** resolvido na v0.8.8 (A10) o "HUG" e o "どーしても". Balões de fala pequena não são varridos: restos cinza do texto antigo podem sobrar.

### A8. Falha passageira não marca a chave como sem cota (v0.8.6, `key_health.py`)
* **Sintoma:** chaves Groq (cada uma de uma conta diferente) "esgotavam" rápido e o capítulo ia para o Google, mas a tela de Cotas mostrava saldo.
* **Causa (reproduzida):**
  * O `except Exception` do roteador (`execute_translation_request`) punha a chave em `exhausted_groq_keys` em qualquer erro: timeout, 503, 400. `query_groq_chat` repassava o erro cru (`raise last_err`) e marcava o modelo esgotado em códigos inesperados e em qualquer 400.
  * Simulação: timeout em 2 chaves = 2/2 marcadas e 13 pedidos; 503 em 3 chaves = 3/3 marcadas e 19 pedidos, para um lote só.
  * `gemini_text.chat` marcava a chave em 5xx ("model overloaded") e em falha de rede.
  * Agravantes de gasto: o Groq Vision revezava a chave a cada pedido (as imagens gastavam todas juntas); `translate_single_dialogue` fazia 2 pedidos quando a IA devolvia a fala igual (nome, "OK"); o teste de chave da tela usava `probe_groq_page_capacity(force=True)` (~2 mil tokens por clique).
  * A tela mostra "Pedidos hoje" (RPD) e "Por minuto" (TPM), os únicos limites que o Groq manda nos cabeçalhos. O TPD só é conhecido depois do primeiro 429.
* **`key_health.py`:** `GroqTransientError`, `is_transient`, `is_timeout`, `is_model_gone` (só 404 ou mensagem clara de modelo inexistente/desativado), descanso por chave (`bench_key`, 20 s; a chave vai para o fim da fila) e a espera curta (`SHORT_WAIT` = 60 s, no máximo `MAX_SHORT_WAITS` = 3 seguidas).
  * `query_groq_chat`: timeout não repete no mesmo modelo (o Groq pode ter cobrado); 5xx/códigos inesperados/400 comum dão `MODEL_COOLDOWN`; depois de 2 modelos com falha passageira, levanta `GroqTransientError`.
  * Roteador: só 429 diário e 401/403 marcam a chave. Se o Groq só estava instável e nenhuma outra IA respondeu, `quota_wait.wait_for_quota(..., transient=True)` espera 1 min sem contar para `MAX_HOURS` e sem apagar as marcas de cota real.
  * `gemini_text.GeminiTransient`: 5xx e rede não marcam a chave.
  * Groq Vision fica na mesma chave até ela cansar; `needs_neutral_retry` só refaz com o prompt neutro quando a IA respondeu algo diferente da fala; a tela de Cotas avisa sobre o TPD desconhecido.
* **Pendente:** piso de 1.100 tokens de resposta do gpt-oss; OpenRouter ainda trata erro genérico como esgotado; portar para o `MANGA-STUDIO-ANDROID`.

### A7. Chaves sem cota voltam a ser tentadas (v0.8.5)
* **Sintoma:** "Todas as 3 chaves do Groq atingiram as cotas diárias", mas a tela de Cotas mostrava bastante cota.
* **Causa:**
  * TPD do Groq é janela móvel. Um pedido maior que o restante leva 429 "try again in 2m10s".
  * `query_groq_chat` marcava `chave:modelo` em `exhausted_groq_models` e o roteador marcava a chave em `exhausted_groq_keys` até o fim da tarefa.
  * Só `quota_wait.wait_for_quota` limpava as marcas, e ela nunca rodava com o Ollama ligado, que vem antes da espera: o resto do capítulo ia para a IA local.
* **`quota_wait.maybe_recheck(engine_opts)`** (início de `execute_translation_request`):
  * conta o tempo desde a primeira marca (`_exhausted_since`);
  * depois de `RECHECK_SECS` = 300, chama `reset_engines(forget_local=False)`;
  * chaves com 401/403 (`groq_auth_failed`) voltam para `exhausted_groq_keys`.
* **APK:** não tem o problema; `mobile_vision_api` tenta todas as chaves de novo em cada página.

### A6. Colorização: mescla do traço (v0.8.4)
* **Antes:** `colorize_cv2` trocava o Y (YCrCb) da cor pelo cinza da página. Papel branco (pele no mangá) = Y 255 e a cor estourava para amarelo pálido com manchas rosa nas retículas.
* **`merge_lineart(color, gray)` (Lab):**
  * `L = min(L_cor * (1 - PAPER_BLEND) + L_original * PAPER_BLEND, L_original)`;
  * a/b escalados por `min(L_novo / L_cor, 1) * COLOR_SATURATION`, para o traço preto não ficar marrom;
  * `PAPER_BLEND = 0.5` e `COLOR_SATURATION = 0.7` foram ajustados comparando com a colorização oficial da personagem loira. Com saturação 1, o loiro sai laranja; com 0.35/1.0, a pele fica forte demais.
* **`color_merge.py`:** reúne `merge_lineart`, `descreen` e as constantes. O `manga_colorizer` reexporta.
  * `descreen()`: Gaussian com `sigma = 1.5 × maior_lado / 1500`; mantém o original só onde é traço (`gray < 110` e a média em volta `< 150`).
  * Corrige as manchas de pele molhada (retícula cinza) que viravam hematoma e o granulado do céu de chuva.
* **`consolidate_colors()`:** roda na saída do modelo, antes de aumentar a imagem.
  * Faz k-means com `PALETTE_SIZE = 8` em a/b e puxa cada pixel 70% para uma média das cores principais, ponderada por `exp(-d²/2·10²)`; o L (sombras) fica.
  * Na página de teste, a faixa rosa→roxo do moletom caiu de 28 para 19 e o desvio de a/b caiu 20 a 27%.
  * O que não funcionou: mean shift (quase sem efeito); regiões pelas linhas (o traço do mangá não fecha, e pele e roupa viravam uma região só); K=6 ou atribuição dura (manchas brancas na pele).
* **Saída do modelo ONNX:** já vem em [0,1] (entrada cinza [0,1], 4 canais de dica zerados). Normalizar para [-1,1] deixa tudo cinza.
* **Download:** vai para `.part` e só é renomeado se tiver mais de 10 MB; a falha apaga o `.part`.
* **Pendente:** DirectML para AMD/Intel no Windows (o `onnxruntime-directml` conflita com o `onnxruntime` exigido pelo rapidocr; precisa de teste em máquina real).

### B. OCR IA Vision Híbrido
* Combina um **detector geométrico local (RapidOCR / PP-OCR)** para traçar as caixas com uma **IA Vision Multimodal** para transcrever o texto original direto da imagem (reconhecendo fontes estilizadas e onomatopeias).
* Suporta **Google Gemini**, **Groq Vision**, **OpenRouter Vision** e **Ollama Vision**.
* **Fallback Automático e Silencioso:** Se a visão na nuvem sofrer bloqueio de segurança (+18) ou esgotamento de cota, o sistema recua imediatamente para o OCR clássico sem travar a tradução.

### C. Limpeza de Cavidade do Balão & Proteção Anti-Vazamento P&B
* Módulos: `balloon_cavity.py` (PC) e `mobile_balloon_cleaner.py` (Android).
* Varre 100% da cavidade interna fechada de balões brancos, apagando letras órfãs, "I" solto e ruídos de escaneamento sem danificar o contorno preto.
* **5 Travas Matemáticas Anti-Vazamento:** Impede que balões abertos/nuvem em mangás preto e branco vazem flood-fill branco para pele e cabelo claro dos personagens. Em caso de vazamento detectado (`open_sides >= 2`, `holes_ratio > 0.26`, `fill_ratio > 0.72`), aborta a expansão e aplica limpeza cirúrgica restrita à caixa do texto.

### D. Tipografia PT-BR e Diagramação Responsiva
* Módulos: `typography_ptbr.py` (PC) e `mobile_typesetter.py` (Android).
* Fontes embutidas: `Anime Ace`, `Komika Axis`, `Shout` e `Dialogue`.
* Calibração fina de entrelinha (`1.22` normal, `1.15` apertado), medição real de altura de acentos maiúsculos em português (`ÁÇÃÊÓÚg`) e filtro anti-hifenização em palavras curtas (`min_len=8`).

### E. Colorização Automática por IA (ONNX)
* Módulo: `studio/colorizer_engine.py` (PC/Colab).
* Utiliza modelo leve de rede neural em ONNX para colorir páginas P&B automaticamente em segundos, com suporte a imagem de referência para ancorar as cores dos personagens.

### F. Leitor Web Offline e Exportação CBZ
* Ao término da tradução, gera um leitor interativo HTML standalone (`leitor.html`) e um arquivo compactado `.cbz` com as páginas tratadas e traduzidas.

---

## 4. Onde Ficam as Configurações e Chaves de API

* **Local do Perfil Persistente:** `G:\Meu Drive\.manga_studio\config.json`
  * Este arquivo é compartilhado entre PC, Google Colab e celular via Google Drive.
* **Chaves e Provedores Configurados Atualmente:**
  1. **Google Gemini (Vision & Tradução):**
     * Modelo Ativo: **`gemini-3.1-flash-lite`** (Ultra-rápido, gratuito, sem limites de TPM severos).
     * Chave Configurada: Chave oficial Google AI Studio com prefixo `AQ.` ativa e operacional.
  2. **Groq Cloud:**
     * Modelo Padrão: **`qwen/qwen3.8-27b`** (Fallback: `openai/gpt-oss-120b`).
     * Chaves Cadastradas: 5 chaves (observação: chaves de uma mesma organização compartilham a cota diária de 200k tokens).
  3. **OpenRouter:**
     * Modelo Padrão: **`nvidia/nemotron-3.5-lightning:free`**.
  4. **Ollama (Local / GPU):**
     * Suporte a servidor local (`http://localhost:11434`), ativo no PC e no Colab, desativado no Android.

---

## 5. Como Executar Cada Ambiente

* **No PC Desktop (Windows):**
  * Iniciar via `C:\Users\ja329\Desktop\Manga_Studio.bat` ou rodando `python studio/server.py` no repositório.
* **No Google Colab (Cloud):**
  * Abrir o notebook `Colab_Manga_WebUI.ipynb` no Google Colab, selecionar GPU e executar as células.
  * O servidor sobe via Cloudflare Tunnel com token secreto criptográfico: `https://xxxx.trycloudflare.com/?token=SEU_TOKEN`.
* **No Celular Android:**
  * Instalar o APK gerado no GitHub Actions (`MANGA-STUDIO-ANDROID/releases/download/v1.0.9-mobile/app-debug.apk`).
  * O app roda um servidor Flask em segundo plano via Chaquopy na porta interna `8080` e abre a WebView nativa.
