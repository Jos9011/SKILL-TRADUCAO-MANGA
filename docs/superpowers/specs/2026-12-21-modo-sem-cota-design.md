# Modo "Sem cota" e gênero dos personagens: desenho

Data: 21/12/2026. Projeto: Manga Studio (`SKILL-TRADUCAO-MANGA`), sobre a v0.8.12.
Situação: aprovado pelo usuário em 21/12/2026.

## 1. Por que

Os créditos grátis das IAs de nuvem acabam rápido e param a tradução. O objetivo é traduzir capítulos inteiros sem gastar crédito, com "ele/ela", "cansado/cansada" e "obrigado/obrigada" certos para cada personagem.

**Vai ter dado certo se:**
- um capítulo inteiro sair sem nenhum pedido às IAs de nuvem;
- as falas ficarem claramente melhores que as do Google;
- o usuário corrigir o gênero de uma fala com um clique, sem traduzir de novo.

**Fora deste trabalho:** o app Android, o reconhecimento de personagem pelo desenho, a remoção dos modos de nuvem atuais e o treino de modelo próprio.

## 2. O que os testes mostraram

Foram usadas falas inventadas, no PC do usuário (Ryzen 7 5700G, 16 GB de RAM, RX 5600 XT). Páginas reais ainda não foram testadas.

| Teste | Resultado |
|---|---|
| Qualidade em 24 falas (avaliação aproximada) | Hy-MT2 7B: cerca de 3 erros claros. Google, gemma3:4b e Hy-MT2 1.8B: cerca de 10 cada |
| Velocidade do 7B no processador | cerca de 3 s por fala |
| Placa x processador no Ollama | O processador foi mais rápido: 32 x 12 tokens/s (1.8B) e 12 x 6 (gemma3). O 7B só foi medido no processador |
| Gênero de quem **fala**, quando informado | 17 de 18 certos |
| Gênero de quem **ouve**, quando informado | 1 de 6 certo: o modelo copia o gênero de quem fala |
| Gênero desconhecido, pedindo frase neutra | Não funciona: sai no masculino |

Conclusão: o modelo sabe flexionar. O que falta é o sistema dizer **quem está falando**.

## 3. Caminhos considerados

**Tradutor**
- **Hy-MT2 7B local (escolhido):** melhor resultado, sem cota e offline. Pede cerca de 5 GB de RAM livre.
- **Só Google grátis:** rápido, mas literal, e troca quem fez a ação. Fica como reserva.
- **Local com nuvem nos balões ruins:** ainda gasta cota. Pode ser um passo futuro.

**Gênero**
- **Pistas no texto + ficha + correção por clique (proposto):** sem custo, previsível, e o usuário tem a palavra final.
- **Uma IA local adivinha quem fala:** mais lento, ocupa mais memória e erra sem avisar.
- **Reconhecer o personagem pelo desenho:** seria o mais completo, mas é um projeto à parte.

## 4. O que o usuário vê

### Tela Traduzir
Novo botão ao lado de Automático, Groq, IA local e OpenRouter:

```
[ Automático ] [ Groq ] [ IA local ] [ OpenRouter ] [ Sem cota ]
  Sem cota: traduz no seu PC. Não gasta créditos.
  Modelo Hy-MT2 7B: instalado
```

Se o modelo não estiver instalado, aparece **"Baixar modelo (4,6 GB)"** com barra de progresso. O download só começa com o clique. No PC do usuário ele já está instalado.

### Painel Personagens (novo, por obra)
Hoje a ficha existe só como arquivo. O painel mostra e edita o que já está nela:

```
Personagens de "Nome da Obra"
  Nome original   Nome em português   Gênero
  楓              Kaede               ( ) Homem (•) Mulher ( ) Não sei
  蓮              Ren                 (•) Homem ( ) Mulher ( ) Não sei
  [+ Adicionar]   Sugestões do capítulo: 美咲 (7 vezes)
```

As sugestões são nomes repetidos ao lado de tratamentos como さん, くん, ちゃん, 씨 e 선배. O tratamento sugere **nome**, nunca gênero.

### Revisar falas (depois de traduzir)
A lista mostra só as falas em que o gênero muda o texto e o sistema não teve certeza:

```
Pág. 4   "Já estou cansado..."      Quem fala:  [Homem] [Mulher]  Personagem: [Kaede v]
```

Um clique troca o texto e refaz só aquela página.

## 5. Como o sistema decide o gênero

### Quem fala
A primeira regra que der resposta vale:
1. **Escolha do usuário** para aquele balão.
2. **Personagem indicado** pelo usuário: usa o gênero da ficha.
3. **Pistas fortes no original:**
   - Japonês: 俺 e わし indicam homem; あたし, わよ e わね indicam mulher. 私 não conta, e 僕 é pista fraca.
   - Coreano, ao se dirigir a alguém: 오빠 e 언니 indicam que quem fala é mulher; 형 e 누나, homem.
   - Chinês: 老娘 e 本姑娘 indicam mulher; 本少爷, homem.
   - Inglês e espanhol: só o que a frase declara ("I'm a man", "estoy cansada").
4. **Balões ligados:** herdam a resposta do balão a que estão unidos.
5. **Eliminação:** se a fala chama alguém pelo nome, quem fala não é essa pessoa. Se a página cita só dois personagens da ficha, quem fala é o outro. É pista fraca.
6. **Não sei.**

Pista forte é aplicada direto. Pista fraca é aplicada, mas a fala entra na lista de revisão. Duas pistas fortes contrárias viram "Não sei".

### Quando não se sabe
1. Traduz no masculino, que é o que o modelo já faz.
2. Se o resultado tiver palavra que varia com o gênero, traduz também no feminino.
3. Se as duas versões forem iguais, o gênero não importa e nada é perguntado.
4. Se forem diferentes, guarda as duas e põe a fala na lista de revisão.

A segunda tradução só é feita quando faz diferença. Falas com pista fraca também guardam as duas versões. Se o usuário trocar o gênero de uma fala que só tem uma versão, a outra é traduzida na hora (cerca de 3 s).

### Quem ouve
O modelo não obedece a esse pedido, então o ajuste é por código. Só vale quando a fala chama pelo nome um personagem com gênero na ficha. Uma lista pequena corrige construções como "você está/parece/ficou + cansado" e "vai sozinho". Fora dessa lista, o código não mexe na frase, e a fala entra na revisão.

### Ele/ela
Quando a fala cita um personagem da ficha, o gênero dele vai junto no pedido. As regras do revisor que já conferem nome e artigo continuam valendo.

## 6. Como funciona por dentro

Para cada fala, nesta ordem:
1. filtros atuais (marca de scan, efeito sonoro);
2. memória de traduções;
3. descoberta de quem fala;
4. Hy-MT2 7B, com nomes e gêneros da ficha, termos fixos e as 3 falas anteriores;
5. limpeza e validação atuais;
6. ajuste de quem ouve;
7. regras do revisor, só para marcar problemas.

### Garantia de não usar a nuvem
Neste modo ficam desligados: Líder do Capítulo, tradução de capítulo pelo Gemini, a parte do revisor que reescreve com IA, leitura de texto por visão com IA e o roteador de IAs. A avaliação que refaz traduções também respeita o modo. A trava fica no ponto que envia pedidos às IAs, e não só em cada etapa, para que uma etapa esquecida falhe em vez de gastar crédito.

### Se o modelo local falhar
- **Uma fala falhou:** tenta de novo uma vez e, depois, usa o Google. O registro mostra quais falas foram para ele.
- **Ollama desligado, modelo ausente ou pouca RAM livre:** avisa antes de começar e não manda o capítulo inteiro para o Google.
- **Opção "Nunca usar internet":** desliga também o Google, e a fala fica marcada como sem tradução.

### Memória de traduções
Hoje existe uma tradução por texto, então "ありがとう" sai igual para todos. Neste modo:
- a escolha de gênero é guardada por **página e balão**, num arquivo do capítulo;
- a diagramação consulta primeiro essa escolha e depois a memória comum;
- fala que varia com o gênero não entra na memória global, e resultado da memória global que varia com o gênero é ignorado.

### Detalhes do modelo
- Modelo: `hf.co/unsloth/Hy-MT2-7B-GGUF:Q4_K_M`, licença Apache 2.0.
- Usar `/api/generate` com `raw: true` e o molde oficial. O molde automático do Ollama fez o 1.8B ignorar a fala, e no 7B só o modo direto foi testado.
- Temperatura 0 e `repeat_penalty` 1.05.
- Na primeira vez, mede placa e processador e guarda o mais rápido. No PC do usuário, começa no processador (`num_gpu: 0`).
- Uma fala por pedido. O modelo sai da memória no fim do capítulo.

## 7. Arquivos

Cada módulo novo fica abaixo de 300 linhas, como pede a regra do projeto.

| Arquivo | Função |
|---|---|
| `tradutor_local.py` (novo) | Pedido ao Hy-MT2, medição de velocidade e reserva |
| `modelo_local.py` (novo) | Ver se está instalado, baixar com progresso, checar RAM |
| `genero_fala.py` (novo) | Quem fala, quem ouve e palavras que variam |
| `escolhas_genero.py` (novo) | Guardar versões e escolhas por página e balão |
| `studio/ficha_routes.py` (novo) | Rotas de Personagens e Revisar falas |
| `personagens.html` / `personagens.js` (novos) | As duas telas |
| `auto_translate.py` | Só os encaixes: escolha do modo, trava da nuvem e diagramação |
| `ficha_obra.py` | Continua dona da ficha; o painel usa as funções dela |
| `instalar_ia_local.ps1` | Opção de instalar o Hy-MT2 7B |

A versão sobe para 0.9.0 nos lugares que a regra do projeto lista. O trabalho vai numa branch própria.

## 8. Ordem de entrega

1. **Modo Sem cota:** tradutor local, trava da nuvem, botão e download.
2. **Teste com páginas reais:** 5 a 10 páginas do usuário. Se o 7B não superar claramente o Google, o plano para aqui e é revisto.
3. **Personagens e gênero de quem fala:** painel, pistas e as duas versões.
4. **Revisar falas e ajuste de quem ouve.**

## 9. Como conferir

- **Sem nuvem:** um teste roda o modo com chaves configuradas e falha se algo tentar falar com Groq, OpenRouter ou Gemini.
- **Pistas de gênero:** exemplos por idioma, incluindo os que devem dar "Não sei".
- **Mesma fala, duas pessoas:** "ありがとう" na mesma página sai "obrigado" em um balão e "obrigada" no outro.
- **Troca por clique:** muda só a página certa e, com as duas versões guardadas, não chama o tradutor.
- **Falhas:** Ollama desligado, modelo ausente e pouca memória avisam antes de começar.
- **Modos atuais:** os testes existentes continuam passando.

## 10. Limites conhecidos

- O sistema não vê o desenho. Em inglês, principalmente, muitas falas vão ficar em "Não sei" e depender do clique.
- Um capítulo de 35 páginas com 8 falas cada leva cerca de 15 minutos de tradução, mais o tempo das falas feitas em duas versões.
- Personagens novos entram na ficha à mão ou pelas sugestões, porque o Líder usa a nuvem.
- Falas +18 explícitas ainda não foram testadas. Nas leves, o modelo suavizou 1 de 4.

## 11. Decisões minhas, para conferir

- Quando não se sabe quem fala, a página sai no masculino até o usuário trocar.
- O Google fica ligado como reserva por fala, com opção de desligar.
- O gênero tem Homem, Mulher e Não sei, como a ficha já guarda.
- O Hy-MT2 1.8B não é usado.
