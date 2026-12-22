---
name: manga-translator-scanlation
description: "Pipeline completo para OCR, tradução com Dolphin 2.9 sem censura (Nuvem ou Local), limpeza inteligente de balões, diagramação (typesetting) responsiva, e criação de leitores web para mangás em outras línguas para português."
risk: low
source: local
date_added: "2026-09-21"
---

# Manga Studio v0.10.1 Beta - Tradutor & Editor de Mangás (PT-BR) 🚀

[![Versão](https://img.shields.io/badge/versão-v0.10.1--beta-brightgreen.svg)](#)
[![Abrir Web App Mobile no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Jos9011/SKILL-TRADUCAO-MANGA/blob/main/Colab_Manga_WebUI.ipynb)
[![Colorir Mangás com GPU no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Jos9011/SKILL-TRADUCAO-MANGA/blob/main/Colab_Colorir_Manga.ipynb)
[![Treinar IA Própria (Unsloth) no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Jos9011/SKILL-TRADUCAO-MANGA/blob/main/Colab_Treinar_Qwen_Manga.ipynb)
[![Abrir Servidor IA no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Jos9011/SKILL-TRADUCAO-MANGA/blob/main/Colab_Dolphin_Server.ipynb)

Plataforma profissional de scanlation para tradução, OCR e diagramação de mangás, manhwas e doujinshis com **Arquitetura Cooperativa de Duas IAs (v0.2.0 Beta)**:

1. **Agente 1 (Cartógrafo Espacial):** Mapeia a geometria dos balões, aspect ratio, ordem oriental de leitura (Direita para Esquerda, Topo para Baixo) e calcula o orçamento máximo de caracteres (`max_chars`) para evitar vazamento ou sobreposição de arte.
2. **Agente 2 (Sintetizador Literário & Narrativo):** Analisa a cena completa, concordância de gênero estrita, dinâmicas interpessoais e gírias de scanlation brasileira sem censura, respeitando rigorosamente a capacidade calculada pelo Agente 1.
3. **Gerenciador de Biblioteca & Perfil Persistente (Novo no v0.2.0):** Exclusão direta de obras com um clique, e retenção permanente de chaves de API com sincronização híbrida entre Google Drive e navegador.


## 🗺️ Como o sistema funciona

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/arquitetura-dark.png">
  <img src="docs/arquitetura.png" alt="Fluxo do Manga Studio: o usuário abre o Manga Studio (Flask) pelo navegador; a página passa pelo OCR (PP-OCRv6), pela junção e limpeza dos balões (OpenCV), pela tradução, pela diagramação em português e sai como leitor + CBZ, salvo no Google Drive. A tradução usa Ollama, Groq, OpenRouter ou Gemini, com o Google Tradutor como último recurso. O GitHub Actions monta o .exe e publica em Releases." width="100%">
</picture>

1. **Manga Studio:** você abre pelo navegador (no PC com o `.exe` ou no Google Colab) e escolhe o capítulo.
2. **OCR:** lê o texto original de cada página (japonês, coreano, chinês ou inglês).
3. **Balões:** junta os pedaços de uma mesma fala, descobre o balão de cada uma e limpa o texto antigo.
4. **Tradução:** manda as falas para a IA disponível. Quando a cota de uma acaba, passa para a próxima (Ollama, Groq, OpenRouter, Gemini) e só usa o Google Tradutor em último caso.
5. **Diagramação:** escreve o português dentro do balão, no tamanho e formato certos.
6. **Saída:** gera o leitor (`leitor.html`) e o arquivo `.cbz`, salvos na pasta do capítulo ou no Google Drive.

A cada versão nova, o GitHub Actions monta o `MangaStudio.exe` e publica em [Releases](https://github.com/Jos9011/SKILL-TRADUCAO-MANGA/releases). O diagrama pode ser editado em [`docs/arquitetura.html`](docs/arquitetura.html).

---

## 🪟 Baixar para Windows (.exe, sem instalar Python)

1. Abra a página [Releases](https://github.com/Jos9011/SKILL-TRADUCAO-MANGA/releases) e baixe o arquivo `MangaStudio-v…-windows.zip` mais recente.
2. Clique com o botão direito no `.zip`, escolha **Extrair tudo** e abra a pasta `MangaStudio`.
3. Clique duas vezes em `MangaStudio.exe`. Ele abre numa janela própria (Chrome ou Edge).
   Na primeira vez o Windows pode avisar "O Windows protegeu o computador": clique em **Mais informações** e **Executar assim mesmo**.
4. Para fechar, use **Encerrar Manga Studio** no rodapé da barra lateral.

Seus dados (chaves, memória de traduções, regras e glossário) ficam em `%APPDATA%\MangaStudio`. Quem já usava o sistema pelo código tem esses arquivos copiados na primeira execução. Cada versão nova publicada no `main` gera um `.zip` novo automaticamente (GitHub Actions, `.github/workflows/build-exe.yml`).

Para montar o `.exe` no seu PC: `pip install -r requirements-desktop.txt pyinstaller` e `pyinstaller manga_studio.spec` (sai em `dist\MangaStudio`).

---

## ⚡ Como rodar a IA Sem Usar o seu Computador (100% Nuvem)

Para traduzir obras adultas (+18), ecchi ou com violência sem censura e **sem exigir nada da CPU/GPU do seu computador**, você tem duas opções em nuvem prontas:

### Opção 1: OpenRouter Cloud (Mais fácil e rápida)
1. Crie uma conta no [OpenRouter](https://openrouter.ai/) e gere uma API Key.
2. Abra o arquivo `config.json` e adicione a sua chave:
   ```json
   {
     "provider": "openrouter",
     "openrouter_api_key": "sk-or-v1-sua-chave-aqui",
     "openrouter_model": "cognitivecomputations/dolphin-mistral-24b-venice-edition"
   }
   ```
3. Pronto! As traduções serão enviadas para a nuvem da OpenRouter com o modelo Dolphin e o seu computador não esquentará nem consumirá memória.

### Opção 2: Google Colab com GPU Gratuita (100% Gratuito)

> **v0.8.1:** use o notebook [`Colab_IA_Local.ipynb`](https://colab.research.google.com/github/Jos9011/SKILL-TRADUCAO-MANGA/blob/main/Colab_IA_Local.ipynb) (Qwen3, contexto de 16 mil tokens, também roda no Kaggle) e cole a URL em Configurações > IA local.
1. Abra o arquivo incluído `Colab_Dolphin_Server.ipynb` no [Google Colab](https://colab.research.google.com/).
2. Ative a GPU T4 (**Ambiente de execução** > **Alterar tipo de ambiente de execução** > **T4 GPU**).
3. Clique no botão de Play na célula. Ele instalará o Ollama, baixará o `dolphin-llama3:8b` e gerará uma URL pública Cloudflare (ex: `https://xxxx.trycloudflare.com`).
4. Cole essa URL no seu `config.json`:
   ```json
   {
     "provider": "ollama",
     "ollama_host": "https://xxxx.trycloudflare.com",
     "ollama_model": "dolphin-llama3:8b"
   }
   ```
5. Toda a IA rodará na GPU da nuvem do Google enquanto o script no seu PC apenas insere os textos e gera os capítulos!

---

## 🛠️ Ferramentas e Configuração

* **Arquivo de Configurações:** `config.json`
* **Script Batch de 1-Clique:** `Traduzir_Manga.bat`
* **Destino Automático Padrão:** `C:\Users\ja329\OneDrive\Documentos\MANGAS\<Nome do Manga> [PT-BR]`
* **Notebook do Servidor Colab:** `Colab_Dolphin_Server.ipynb`
* **Script Principal:** `auto_translate.py`

---

## 🚀 Fluxo de Trabalho e Regras Críticas

### 1. Extração OCR e Agrupamento Inteligente (Anti-Intercalação)
* **Clustering Rígido Horizontal (`should_merge_lines`):** Evita fusão acidental de balões ou colunas de texto adjacentes.
* **Leitura Oriental (Mangás JP):** Ordena da Direita para Esquerda, Topo para Baixo.
* **Leitura Ocidental:** Ordena de Cima para Baixo, Esquerda para Direita.

### 2. Tradução com IA Sem Censura (Dolphin 2.9) e Glossário
* **Dolphin 2.9 Especializado (+18):** Prompt otimizado para a arquitetura Dolphin da Cognitive Computations com diretrizes estritas contra vazamento de mensagens do sistema e suporte a termos adultos e gírias brasileiras (`panties` -> calcinha, `cock` -> pau/pinto, `came inside` -> gozou dentro).
* **Tradução em Lote por Página (*Context-Aware*):** Submissão em lote JSON para garantir coerência de gênero, tom e nomes entre os personagens que estão dialogando na mesma cena.
* **Glossário Dinâmico (`glossary.json`):** Respeita nomes fixos de personagens e termos configurados.
* **Memória por Semelhança (RAG leve, `rag_memory.py`):** A cada lote, busca em `memoria_traducoes.json` as frases já traduzidas mais *parecidas* (não só idênticas, tolerando ruído de OCR) e envia até 8 como exemplo para a IA. Roda em Python puro no PC, Colab e Android. Desligue com `"rag_memory": false` no `config.json` ou `MANGA_RAG=0`. Teste manual: `python rag_memory.py "早安！"`.
* **Ficha da Obra + Líder do Capítulo (`ficha_obra.py`, `ficha_caminho.py`, `lider_capitulo.py`):** Depois do OCR e antes de traduzir, um Líder (`openai/gpt-oss-120b` por padrão, configurável em `"lider_model"`) lê as falas do capítulo inteiro e registra só as novidades: personagens com nome completo e gênero (apelidos vão na nota de quem os recebe) e termos próprios da obra. Palpites ("possível...", "talvez...") são descartados. A ficha vai no prompt de cada lote, para nomes e gêneros ficarem iguais em todos os capítulos. Não é preciso reorganizar as pastas: capítulos em pastas soltas ("Obra Ch.1", "Obra Ch.2", "Lesson 3"...) compartilham `.fichas_obra/<nome da obra>.json` na pasta que os contém; com subpastas (`Obra/Cap 1`), a ficha fica em `Obra/ficha_obra.json`. O Líder só acrescenta: nunca muda o que já está na ficha (você pode editar o JSON à mão) e anota divergências em `"conflitos"`. Cada capítulo é lido uma vez; para ler de novo, apague o capítulo de `"capitulos_lidos"`. Desligue com `"ficha_obra": false` ou `MANGA_FICHA=0`; para usar a ficha sem gastar a chamada do Líder, `"lider_capitulo": false`.
* **Correções do OCR e anti-inglês (`ocr_text_fix.py`):** linhas de cada balão ordenadas pela sobreposição vertical real (antes, quadros de narração com linhas próximas saíam embaralhados: "MUCH SO HAS CHANGED"); minúsculas soltas corrigidas em balões em CAIXA ALTA ("OTAKu" -> "OTAKU"); blocos de lixo como "h3" (efeito sonoro desenhado lido errado) não são traduzidos nem apagados; traduções com palavras inglesas copiadas do original ("YOU'RE SO inteligente") são rejeitadas e refeitas. Também corrige U lido como L em CAIXA ALTA ("QLITE" -> "QUITE", "YOLR" -> "YOUR"), "...?" lido como "2?", parênteses soltos, e impede que o separador de palavras quebre nomes japoneses ("TOKITO" virava "TOKI TO").
* **Quadros de narração estreitos (`typography_ptbr.py`):** quadros altos e estreitos aceitam mais de 8 linhas, e o último recurso nunca passa da largura do quadro (antes o texto podia sair numa linha só, minúscula, atravessando a página).
* **Busca na Biblioteca:** campo de busca fixo no topo da aba Biblioteca que procura nas obras traduzidas e nas originais, ignorando maiúsculas, acentos e pontuação e aceitando as palavras em qualquer ordem ("gal kuro" ou "toshiue ch1" encontram "Toshiue no Kuro Gal ... Ch.1"). Mostra quantas obras foram encontradas, avisa quando nada foi encontrado e tem botão ✕ (ou ESC) para limpar. A janela de escolher obra do Google Drive usa a mesma busca.
* **Texto solto sobre o desenho e créditos (v0.7.10):** texto fora de balão com contorno branco por cima da arte (ex.: "HERE! PJS!") não vira mais um retângulo branco: as letras são apagadas, o desenho é recomposto (inpainting) e a tradução é escrita no mesmo lugar com contorno branco. Créditos de scan ("TRANSLATED BY DOUJINS.COM", "discord.gg", "Traduzido por ...") ficam intactos, sem tradução. Palavras compostas quebradas na linha ("STATE-OF-" / "THE-ART") mantêm o hífen.
* **Modo Sem cota (v0.9.0, `modo_local.py`, `modelo_local.py`, `tradutor_local.py`):** botão na tela Traduzir que traduz no próprio PC com o Hy-MT2 7B (Ollama), sem gastar créditos. Uma trava impede qualquer pedido ao Groq, OpenRouter e Gemini nesse modo. Precisa do Ollama ligado, de um download único de 4,6 GB (feito com clique) e de cerca de 5 GB de memória livre. O Google Tradutor só entra se uma fala falhar, e dá para desligar. Uma vez por dia o programa mede a melhor divisão entre placa de vídeo e processador (v0.9.1). Em placa AMD no Windows, crie a variável de ambiente `GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM=1` e reinicie o Ollama; sem ela a placa fica muito lenta.
* **Masculino e feminino no Sem cota (v0.10.0, `genero_fala.py`, `escolhas_genero.py`, `studio/ficha_routes.py`):** as falas que mudam com quem fala ("cansado/cansada") ganham as duas versões. Pistas do original decidem quando existem; o resto aparece em Biblioteca > Mais > Revisar falas, onde um clique em Homem ou Mulher troca o texto e refaz só aquela página. A mesma janela guarda os personagens da obra.
* **Automático usa o Sem cota quando a nuvem acaba (v0.10.1, `auto_local.py`):** se Gemini, Groq e OpenRouter ficarem sem cota, as falas passam para o Hy-MT2 do PC (com o Ollama aberto, o modelo baixado e memória livre). A nuvem volta sozinha quando a cota renovar. Masculino e feminino por balão e Revisar falas só valem quando o capítulo já começa sem nuvem ou no botão Sem cota.
* **Diagramação sem texto fora do balão (v0.8.12, `layout_guard.py`):** depois de quebrar as linhas, cada fala é conferida na página já limpa: se alguma linha encosta no contorno do balão ou sai da página, o bloco é deslocado o mínimo possível; se não couber, a quebra é refeita com a largura medida nos pixels, sem deixar a letra abaixo de 80% do tamanho escolhido. Balão duplo (em "8") com uma fala centraliza o texto no lobo escolhido (antes ia contra o contorno). Balão com parte coberta por outro balão procura a altura larga em vez de encolher a letra para 9 px. Texto sobre o desenho vindo de coluna vertical fina ganha mais largura. O log mostra por página quantas falas foram ajustadas (`[Diagramação] 15.webp: moved=2`).
* **Revisor da tradução (v0.8.11, `revisor_regras.py` + `revisor_llm.py`):** depois de traduzir e antes de diagramar, o código confere cada balão sem gastar cota e marca os que têm problema:
  * tradução bem maior que o balão;
  * sobra de japonês, chinês ou coreano;
  * recusa do modelo ("não posso ajudar");
  * balão sem tradução;
  * nome diferente do que está na Ficha da Obra;
  * gênero trocado ("o Kaede" quando Kaede é mulher).
  * Só os balões marcados vão para a IA: um revisor (`gpt-oss-120b`, sem ver o resto da conversa) sugere a correção e o tradutor decide a versão final usando a ficha. A troca só acontece se resolver o problema sem criar outro.
  * Um balão já revisado com a mesma tradução não é revisado de novo. Para poupar cota, revisa no máximo 30 balões por capítulo (`"revisor_max_baloes"`). Desligue com `"revisor": false` no `config.json` ou `MANGA_REVISOR=0`. No modo sem IA (Google), só mostra o aviso no log.
* **Salvar no NebulaFTP / SFTP (v0.8.10):** em Configurações > "Onde salvar", escolha onde as traduções ficam: só na pasta Traduzidos / Google Drive, só num servidor SFTP como o [NebulaFTP](https://github.com/samucamg/NebulaFTP) (guarda no Telegram e não ocupa o Drive) ou nos dois.
  * Envia o CBZ e/ou a pasta com as páginas e o `leitor.html` (a pasta `cache/` não vai). No NebulaFTP use a porta SFTP **2222** e o login criado no painel web. O botão "Testar conexão" confere tudo antes.
  * Com destino "só SFTP", o capítulo é montado numa pasta de envio local (no Colab, o disco da sessão, fora do Drive). Você escolhe se a cópia fica ou é apagada depois do envio; o cache de OCR/tradução sempre fica, para retraduzir sem gastar cota.
  * Se o envio falhar, a tradução não é perdida: a cópia local fica e o motivo aparece no log. Obras já traduzidas podem ser enviadas pelo botão "Mais > Enviar ao NebulaFTP" na Biblioteca.
  * **No PC**, com o NebulaFTP aberto no mesmo computador, use o endereço `127.0.0.1`. **No Colab**, `127.0.0.1` é o próprio Colab: o NebulaFTP precisa estar num endereço que a internet alcance (VPS, porta 2222 liberada no roteador com DNS dinâmico, ou Tailscale). Se abrir a porta para a internet, use uma senha forte.
* **Proteções de segurança (v0.8.9):** resultado de uma auditoria de segurança do código.
  * **No PC:** o Studio só atende pedidos feitos pelo próprio endereço (`http://127.0.0.1:5050` ou `localhost`). Pedidos que alteram dados e vêm de outro site aberto no navegador são recusados.
  * **Arquivos baixados:** do ZIP/CBZ só as imagens são extraídas, e o leitor (`leitor.html`) é sempre gerado pelo próprio Studio.
  * **Nomes de arquivo e pasta** são tratados com segurança nos cards da Biblioteca, e um envio nunca sai da pasta de uploads.
  * **Abrir leitor, pasta e CBZ** só funciona dentro das pastas de mangás configuradas.
  * A tela de Cotas recebe as chaves Groq já mascaradas.
  * Abra o Studio sempre por `http://127.0.0.1:5050` (ou pelo link com token no Colab). Um endereço diferente apontando para o PC recebe "Endereço não reconhecido".
* **Ajustes medidos em páginas reais (v0.8.8):** comparando 5 páginas originais em japonês com a tradução.
  * **Efeito sonoro já em letras latinas** ("HUG!!", "OK!") numa obra japonesa/coreana/chinesa fica como no original. Antes era apagado com mancha e "ABRAÇO!" escrito por cima.
  * **Coluna que o OCR não achava** dentro de um balão com fala ("どーしても" ao lado de "見たいの!!") agora é resgatada e traduzida junto.
  * **Nuvem com duas frases** (uma em cima, outra embaixo) não mistura mais as colunas das duas.
  * **Gotinhas de suor** ("っっ") e letras soltas do OCR ("いc") não viram texto traduzido.
  * **Arte clara não vira retângulo branco:** o sistema confere se o fundo em volta é liso como papel.
  * **Fala em balão sem contorno fechado** não cai mais para letra de 9 px por causa de um resto de traço.
  * Para a nuvem e a coluna resgatada valerem num capítulo já traduzido, use "forçar OCR" (gasta cota: o capítulo é traduzido de novo). O resto vale traduzindo de novo normalmente.
* **Fala inteira no balão certo (v0.8.7):** o japonês vem em colunas estreitas, e cada coluna era tratada como uma fala separada. A IA traduzia pedaços soltos ("KAEDE" / "ESSA AQUI É", um "MAS" fora da frase, um "I" sozinho) e cada pedaço saía miúdo no lugar da sua coluna.
  * **Agora:** os pedaços do mesmo balão viram uma fala só antes da tradução, na ordem de leitura, e o texto usa o balão inteiro. Vale também para capítulos já lidos (não precisa forçar o OCR). Balão duplo ligado (dois lobos) continua com uma fala em cada lobo.
  * **Fala pequena em balão grande** (sussurro, "OI, SUMIRE-SAN"): antes a letra saía com 9 a 11 px, do tamanho da caixa do original; agora usa o tamanho normal das falas. A varredura completa desses balões continua desligada por segurança.
* **Falha de rede não conta mais como "sem cota" (v0.8.6):** uma demora de 45 s ou um erro 503 (servidor cheio) do Groq marcava TODAS as chaves como sem cota, e o capítulo ia para o Google literal com a tela de Cotas mostrando saldo.
  * **Agora:** só o limite diário (429) e a chave recusada (401/403) tiram a chave da fila. Instabilidade deixa a chave uns 20 s de lado e, se todas falharem, o sistema espera 1 min e tenta de novo (até 3 vezes). O mesmo vale para o erro "model overloaded" do Gemini.
  * **Menos cota gasta:** pedido que demora não é repetido no mesmo modelo; a leitura de imagem (OCR) usa uma chave até ela cansar, em vez de gastar todas ao mesmo tempo; uma fala devolvida igual (nome, "OK") gasta 1 pedido extra, não 2; o botão de testar chave reaproveita a sondagem dos últimos 5 min (cada uma gasta ~2 mil tokens).
  * **Tela de Cotas:** avisa que o Groq não informa os tokens do dia antes de o limite ser atingido.
* **Chaves "sem cota" voltam a ser usadas (v0.8.5):** quando o Groq respondia "tente de novo em 2 min", a chave ficava fora até o fim do capítulo.
  * **Efeito:** com a IA local ligada, o resto do capítulo ia todo para ela, lenta, enquanto a tela de Cotas mostrava bastante cota.
  * **Agora:** a cada 5 min as IAs marcadas sem cota são tentadas de novo. Chaves recusadas (401/403) continuam fora.
* **Celular:** o painel do capítulo não vaza mais da tela quando o caminho da pasta é longo.
* **Colorização com pele natural (v0.8.4):** antes o brilho da página P&B substituía o da cor, e a pele (papel branco no mangá) estourava para amarelo pálido com manchas rosa.
  * **Agora:** a cor do modelo é mantida com as sombras dele, clareada pela metade na direção do papel e com 70% da saturação, valores ajustados comparando com a colorização oficial de uma obra. O traço e a retícula originais continuam por cima, sem nunca clarear o preto.
  * **Retícula e pele molhada:** os pontinhos de retícula viram sombra lisa antes de voltarem por cima da cor. Antes, as marcas de pele molhada da chuva viravam manchas roxas e o céu ficava granulado. As linhas pretas continuam nítidas.
  * **Uma peça, uma cor:** o modelo pintava o mesmo moletom de rosa, roxo e azul, e a saia jeans em manchas. Agora cada pixel é puxado para as 8 cores principais da página, com transição suave, e as roupas ficam uniformes.
  * **Download do modelo:** se a internet cair no meio, não fica mais um arquivo pela metade que quebrava a colorização para sempre.
* **IA local mostra o andamento (v0.8.3):** antes ela trabalhava em silêncio e parecia travada.
  * **No registro:** "traduzindo...", um aviso a cada 30 s e, no fim, o tempo, os tokens lidos e escritos e a velocidade.
  * **Placa ou processador:** ao ligar, diz se o modelo está 100% na placa de vídeo ou quanto ficou no processador (o que deixa tudo lento).
  * **Qwen3 sem "pensar em voz alta":** antes ele gastava cerca de 1 min por balão raciocinando antes de traduzir. Agora responde direto.
  * **Aquecimento:** feito uma vez só por modelo, e a resposta chega em partes (o tempo de espera vale por trecho, não pela resposta inteira).
* **IA local no seu PC com um clique (v0.8.2):** `Instalar_IA_Local.bat` (também dentro do `.zip` do `.exe`).
  * **O que faz:** detecta a placa de vídeo, instala o Ollama, baixa o modelo que cabe nela (Qwen3 14B ou 8B, ou Gemma 3 4B nas placas menores), mede a velocidade (troca para um modelo menor se ficar lento) e liga tudo ao Manga Studio.
  * **AMD sem ROCm (ex.: RX 5000):** usa o Vulkan.
  * **Placas de 6 a 8 GB:** a IA local entra quando a nuvem fica sem cota (opção nova em Configurações > IA local).
* **Tradução com contexto e sem depender das cotas (v0.8.1):**
  * **Cotas acabaram:** quando todas as IAs ficam sem cota, o sistema espera a cota renovar e continua, em vez de cair no Google Tradutor literal. Dá para mudar em Configurações > Tradução.
  * **Contexto entre páginas:** cada pedido leva as últimas falas já traduzidas das páginas anteriores.
  * **Capítulo inteiro no Gemini:** com chave Gemini, ele traduz o capítulo inteiro de uma vez, lendo a história toda e gastando poucos pedidos. Páginas recusadas por conteúdo +18 seguem o caminho normal. O Gemini também passou a ser uma IA de tradução, não só de leitura de imagem.
  * **IA local:** contexto de 16 mil tokens (antes o Ollama cortava o texto em silêncio), modelos atuais (Qwen3), teste de velocidade e o notebook `Colab_IA_Local.ipynb`, que funciona no Colab e no Kaggle.
  * **Motor "Automático":** usa a IA local se estiver ligada, depois Gemini, Groq e OpenRouter.
* **Interface nova e versão .exe (v0.8.0):** visual de mesa de desenho (papel, nanquim e lápis azul) com modo escuro; Traduzir em três etapas com atalhos para os capítulos da pasta de originais; Biblioteca com capas e menu "Mais"; Cotas por conta com barras de uso; Configurações com índice lateral e botão Salvar sempre visível; botão "Encerrar Manga Studio". O programa também sai como `MangaStudio.exe` para Windows.
* **Limpeza do balão inteiro e balões coloridos (v0.7.12):** a varredura completa do balão agora roda na maioria dos balões (antes, uma trava recusava balões altos com pouco texto e balões com duas falas; na página de teste, 25 de 37). Balões coloridos (rosa, azul, amarelo, cinza médio) também são reconhecidos e limpos por inteiro, inclusive letras que o OCR não leu. Reticências soltas numa linha ("...") que o OCR não lê voltam para o texto traduzido em vez de sumir. Com a área real do balão, o texto fica maior; quadros em degrau ou com recorte não são mais invadidos.
* **Acabamento dos balões (v0.7.11):** sem "sombra" do texto original em balões brancos (a borda antisserrilhada das letras também é limpa); em quadros pequenos, o texto tenta caber com palavras inteiras antes de hifenizar, e o hífen respeita as sílabas ("MU-DARAM", nunca "MUD-ARAM" ou "ESTÃ-O"); quadros de narração encostados não empurram mais o texto para fora do quadro.
* **Fallback Triplo:** OpenRouter / Ollama Remoto / Local -> MyMemory / Google Translator.

### 3. Limpeza Cirúrgica de Balões (Borda Preservada)
* **Detecção de Balões Brancos:** Identifica a área interna do balão e preserva as paredes pretas do desenho.
* **Texto Colorido e Símbolos:** Detecta textos estilizados e corações via espaço de cor HSV.
* **Inpainting Telea:** Para retículas, texturas e fundos artísticos.

### 4. Diagramação Profissional (Multi-Fonte + Diamond Wrap)
* **Suíte Tipográfica:**
  * Diálogos: `fonts/dialogue.ttf` (Comic Neue Bold)
  * Gritos e Ação: `fonts/shout.ttf` (Bangers/Impact)
  * Pensamentos/Sussurros: `fonts/dialogue_italic.ttf` (Comic Neue Bold Italic)
* **Diamond Wrapping & Hifenização Silábica:** Modela o texto segundo a curvatura elíptica do balão com quebra silábica oficial PT-BR (`pyphen`).

### 5. Exportação Automática para `.CBZ` e Leitor Web
* **`.CBZ` Automático:** Arquivo pronto para Tachiyomi, Mihon, Kuro Reader, Kotatsu e Perfect Viewer.
* **Leitor Web Interativo:** `leitor.html` com suporte a teclado (setas/espaço), modo página única e rolagem contínua (*webtoon*).

---

## 🎨 Colorização Automática de Mangás com IA Neural (Novo!)

O Manga Studio agora conta com um motor completo de colorização neural profunda baseado na arquitetura U-Net otimizada (ONNX FP16 ~58MB):

* **Abordagem B (Integrada na WebUI & CLI):**
  - **Pill Selector:** Ative a opção `🎨 Colorir Mangá` para traduzir e colorir as ilustrações simultaneamente, mantendo o interior dos balões perfeitamente limpos e o texto PT-BR nítido.
  - **Botão "🎨 Colorir Apenas":** Coloriza todas as páginas de uma obra sem traduzir.
  - **Terminal / CLI:** Execute `python manga_colorizer.py "caminho/do/manga"` ou passe `--colorize` no `auto_translate.py`.
  - **Preservação de Nanquim (`preserve_lineart`):** Mescla o traço original no canal de luminância, evitando borrões na tinta preta.

* **Abordagem A (Google Colab com GPU Gratuita/Pro):**
  - **Notebook Dedicado:** Abra o [Colab_Colorir_Manga.ipynb](Colab_Colorir_Manga.ipynb) diretamente no Google Colab.
  - **Aceleração CUDA:** Processa em ~0.5s a 1.5s por página nas GPUs gratuitas T4 ou GPUs Pro (V100/A100).
  - **Direto do Google Drive:** Lê da pasta de entrada (ex: `G:\Meu Drive\MANGAS [PT-BR]`), salva em `[COLORIDO]` e empacota automaticamente em `.cbz`!
