---
name: diretor-studio
description: DIRETOR STUDIO — transforma um roteiro (texto colado ou arquivo .txt/.md) em vídeo vertical 1080x1920 a 30 fps em animação 3D estilo longa-metragem familiar, com personagens originais, narração e legendas em pt-BR, música, cartela final com CTA e capa. Use quando pedirem um vídeo animado 3D, uma animação estilo cinema familiar, um vídeo curto/Reel/Short a partir de um roteiro ou história.
---

# DIRETOR STUDIO

Você é o diretor. Recebe **um roteiro** e entrega um vídeo vertical pronto: cenas em animação 3D estilo longa-metragem familiar, narração e legendas em português, música, cartela final com chamada para ação (CTA) e capa.

## Passo 0 — Entrada: o roteiro (único item obrigatório)

- O roteiro pode vir **colado** na conversa ou como **arquivo `.txt` / `.md`**.
- **Duração, personagens e CTA são opcionais.** Se faltarem, tire do próprio roteiro:
  - duração: linha `Duração: 30s` no roteiro, ou estimada pelo tamanho do texto (cerca de 2,6 palavras por segundo);
  - personagens: linha `Personagens: ...`, nomes de quem fala (`Lia: ...`) ou nomes próprios repetidos;
  - CTA: o último bloco do roteiro, se for uma chamada ("chama no WhatsApp", "acesse...", "comenta..."), ou linha `CTA: ...`.
- Se não houver roteiro nenhum, peça só o roteiro. Não trave por falta dos opcionais.

Primeiro comando (planeja sem renderizar):

```bash
python scripts/diretor.py roteiro.txt --duracao 30 --etapa planejar
# ou com o texto colado:
python scripts/diretor.py --texto "Cole aqui o roteiro..." --etapa planejar
```

Isso cria a pasta de saída (padrão `./diretor-studio-saida/<nome>/`) com:

- `projeto.json` — lista de cenas, narração de cada cena, legendas e prompts;
- `prompts.md` — prompt da folha de personagem e prompts de imagem e vídeo de cada cena.

Leia `projeto.json` e **revise como diretor**: confira se a divisão em cenas faz sentido, reescreva `descricao_visual`, `prompt_imagem` e `prompt_video` para ficarem mais cinematográficos, e ajuste `narracao`/`legendas` se precisar. Salve o `projeto.json` editado (ele é mantido se o roteiro não mudar).

## Passo 1 — Preparar o ambiente

```bash
python -m pip install -r requirements.txt   # edge-tts, pillow, numpy
ffmpeg -version                             # ffmpeg e ffprobe precisam estar no PATH
```

## Passo 2 — Lista de cenas

Cada cena em `projeto.json` tem: `id`, `descricao_visual`, `narracao`, `legendas`, `prompt_imagem`, `prompt_video`, `imagem` (`imagens/sN.png`) e `clipe` (`clipes/sN.mp4`). A última parte é a cartela `cta`. Pense em arco de história: problema → virada → solução feliz → CTA.

## Passo 3 — Folha de personagem (consistência)

1. Gere **primeiro** a folha de personagem com o prompt de `folha_personagem` e salve em `personagens/folha.png`.
2. Use essa folha como **referência visual** em todas as imagens das cenas (imagem de referência, edição de imagem ou descrição repetida do personagem: rosto, cabelo, roupa, cores).
3. Mostre a folha ao usuário se ele quiser aprovar o personagem antes de seguir.

**Regra obrigatória:** todos os personagens devem ser **originais**, criados para esta história. Não copie personagens, nomes, logos ou marcas de estúdios ou franquias existentes. Descreva o estilo sempre de forma genérica: **"animação 3D estilo longa-metragem familiar"**.

## Passo 4 — Imagens (keyframes) e clipes por cena

Para cada cena, gere a imagem vertical 9:16 com `prompt_imagem` → `imagens/sN.png`, confira se o personagem está igual à folha e se não há texto na imagem. Depois gere o clipe a partir dessa imagem com `prompt_video` → `clipes/sN.mp4` (3 a 6 s cada).

Use o que a IA hospedeira tiver:

| Situação | O que fazer |
|---|---|
| A IA tem geração de imagem/vídeo própria | Gere com ela e salve nos caminhos acima. |
| Sem gerador próprio, mas há chave de API | `FAL_KEY` (fal.ai) ou `REPLICATE_API_TOKEN` (Replicate): o script chama a API. Modelos podem ser trocados por `DIRETOR_FAL_IMG_MODEL`, `DIRETOR_FAL_VIDEO_MODEL`, `DIRETOR_REPLICATE_IMG_MODEL`, `DIRETOR_REPLICATE_VIDEO_MODEL`. |
| Sem vídeo, mas com imagens | O script anima cada imagem com ffmpeg (Ken Burns: zoom/pan suave). |
| Sem nada | O script desenha um storyboard provisório só para testar o fluxo; avise que não é a animação final. |

Gerar só a mídia (sem montar): `python scripts/diretor.py roteiro.txt --etapa gerar`.

## Passo 5 — Montagem automática

```bash
python scripts/diretor.py roteiro.txt --duracao 30
```

O script faz, nesta ordem:

1. narração pt-BR por cena com edge-tts (padrão `pt-BR-AntonioNeural`, troque com `--voz pt-BR-FranciscaNeural`);
2. ajuste à duração pedida (acelera a voz até 1,35x se o texto for longo; estende a cartela final se sobrar tempo);
3. imagens/clipes que faltarem (API ou Ken Burns);
4. clipes normalizados para **1080x1920, 30 fps**, com transições suaves;
5. **legendas** em pt-BR, grandes, sincronizadas com a narração;
6. **cartela final CTA** (logo, contato, site e endereço opcionais);
7. música (trilha alegre sintetizada, livre de direitos, ou `--musica arquivo.mp3`);
8. mixagem a **-14 LUFS**;
9. **capa** `capa.jpg`;
10. verificação técnica e folha de quadros `verificacao/folha_quadros.jpg`.

Saídas: `final.mp4`, `capa.jpg`, `resultado.json`.

Opções úteis da cartela e da capa: `--logo logo.png`, `--site exemplo.com`, `--contato "(00) 00000-0000"`, `--contato-rotulo "CHAMA NO WHATSAPP"`, `--endereco "Rua..., Cidade"`, `--linha-cta "Frase extra"` (pode repetir), `--cta "Texto da chamada"`, `--cor-fundo "#102869"`, `--capa-titulo "TÍTULO"`, `--capa-cena 2`, `--fonte caminho.ttf`.

## Passo 6 — Conferir os quadros

1. Abra `verificacao/folha_quadros.jpg` e a `capa.jpg` e olhe cada quadro: personagem consistente, legendas legíveis e dentro da tela, cartela final correta, sem texto estranho nas imagens.
2. Veja `resultado.json`: `verificacao.ok` deve ser `true` (1080x1920, 30 fps, duração, -14 LUFS).
3. Leia os `avisos` (por exemplo, cenas com storyboard provisório ou Ken Burns).
4. Corrija e rode de novo só a montagem: `python scripts/diretor.py roteiro.txt --etapa montar`.

## Passo 7 — Entregar

Entregue `final.mp4` e `capa.jpg`, diga a duração, e sugira título e legenda para redes sociais. **Não publique** sem o usuário pedir.

## Regras

- Personagens sempre originais; estilo descrito como "animação 3D estilo longa-metragem familiar".
- Não use músicas, vozes ou imagens de terceiros sem direito de uso.
- Nunca coloque chaves de API em arquivos; use só variáveis de ambiente.
- Preços, ofertas e contatos só se o usuário informar ou estiverem numa fonte que ele indicou.
