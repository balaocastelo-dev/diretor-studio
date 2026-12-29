# DIRETOR STUDIO

Skill portátil (formato aberto **Agent Skills**: uma pasta com `SKILL.md`) que transforma **um roteiro** em vídeo vertical **1080x1920 a 30 fps** em **animação 3D estilo longa-metragem familiar**, com personagens originais, narração e legendas em pt-BR, música, cartela final com CTA e capa.

O único input obrigatório é o **roteiro**, colado ou em arquivo `.txt`/`.md`. Duração, personagens e CTA são opcionais; quando faltam, saem do próprio roteiro.

## Instalação

Baixe `diretor-studio.zip` na página de Releases, descompacte e rode o instalador:

```bash
# Linux / macOS
unzip diretor-studio.zip && cd diretor-studio && bash install.sh
```

```powershell
# Windows (PowerShell)
Expand-Archive diretor-studio.zip . ; cd diretor-studio ; powershell -ExecutionPolicy Bypass -File .\install.ps1
```

O instalador copia a pasta para os diretórios de skills do usuário:

| IA | Pasta de skills do usuário | Comando de uma linha (a partir do zip baixado) |
|---|---|---|
| OpenAI Codex | `~/.agents/skills/diretor-studio` | `unzip -o diretor-studio.zip && mkdir -p ~/.agents/skills && cp -R diretor-studio ~/.agents/skills/` |
| Claude Code | `~/.claude/skills/diretor-studio` | `unzip -o diretor-studio.zip && mkdir -p ~/.claude/skills && cp -R diretor-studio ~/.claude/skills/` |
| Cursor | `~/.cursor/skills/diretor-studio` (também lê `~/.agents/skills`) | `unzip -o diretor-studio.zip && mkdir -p ~/.cursor/skills && cp -R diretor-studio ~/.cursor/skills/` |
| Gemini CLI | `~/.gemini/skills/diretor-studio` (também lê `~/.agents/skills`) | `unzip -o diretor-studio.zip && mkdir -p ~/.gemini/skills && cp -R diretor-studio ~/.gemini/skills/` |
| Qualquer IA | — | Abra `SKILL.md` e cole o conteúdo nas instruções/projeto da IA, junto com a pasta `scripts/`. |

No Windows, as pastas ficam em `%USERPROFILE%\.agents\skills`, `%USERPROFILE%\.claude\skills`, `%USERPROFILE%\.cursor\skills` e `%USERPROFILE%\.gemini\skills`; o `install.ps1` cuida disso.

Para instalar só em um projeto: `bash install.sh --projeto` (usa `.agents/skills`, `.claude/skills`, `.cursor/skills` e `.gemini/skills` da pasta atual). Para escolher: `bash install.sh codex claude cursor gemini`.

Depois de instalar, peça à IA: *"Use a skill DIRETOR STUDIO com este roteiro: ..."*. No Codex, chame com `$diretor-studio` ou `/skills`.

## Dependências

- Python 3.9+
- ffmpeg e ffprobe no PATH (https://ffmpeg.org/download.html)
- Pacotes Python: `python -m pip install -r requirements.txt`
- Internet para a narração edge-tts (gratuita, sem chave).

## Uso

```bash
python scripts/diretor.py roteiro.txt --duracao 30
python scripts/diretor.py roteiro.md                 # duração tirada do roteiro
python scripts/diretor.py --texto "Cole o roteiro aqui..." --duracao 15
cat roteiro.txt | python scripts/diretor.py -
python scripts/diretor.py roteiro.txt --etapa planejar   # só cenas e prompts
python scripts/diretor.py roteiro.txt --etapa montar     # remonta depois de trocar imagens/clipes
```

Opções principais: `--saida PASTA`, `--personagens "Lia"`, `--cta "Chama no WhatsApp!"`, `--titulo "..."`, `--voz pt-BR-FranciscaNeural`, `--musica trilha.mp3`, `--logo logo.png`, `--site`, `--contato`, `--endereco`, `--linha-cta`, `--provedor auto|fal|replicate|nenhum`.

Saída na pasta do projeto: `projeto.json`, `prompts.md`, `imagens/`, `clipes/`, `personagens/folha.png`, `final.mp4`, `capa.jpg`, `verificacao/folha_quadros.jpg`, `resultado.json`.

## Imagens e vídeo 3D

1. Se a IA tiver geração de imagem/vídeo, ela gera a folha de personagem, os keyframes e os clipes e salva em `personagens/folha.png`, `imagens/sN.png` e `clipes/sN.mp4`.
2. Senão, defina sua própria chave: `FAL_KEY` (fal.ai) ou `REPLICATE_API_TOKEN` (Replicate). Os modelos padrão podem ser trocados pelas variáveis `DIRETOR_FAL_IMG_MODEL`, `DIRETOR_FAL_VIDEO_MODEL`, `DIRETOR_REPLICATE_IMG_MODEL` e `DIRETOR_REPLICATE_VIDEO_MODEL`. O uso das APIs pode ser cobrado pelo provedor.
3. Sem gerador de vídeo, o script anima as imagens com ffmpeg (Ken Burns). Sem nenhuma imagem, desenha um storyboard provisório só para testar.

## Formato do roteiro

Aceita texto corrido, parágrafos ou cenas marcadas:

```
Título: Lia e o notebook travado
Personagens: Lia

Cena 1 - Quarto
(Lia tenta usar o notebook, que trava)
A Lia queria terminar o trabalho, mas o notebook travava.

Cena 2 - Assistência
Ela levou o notebook para uma assistência e trocou o HD por um SSD.

Cena 3
Quer deixar o seu mais rápido? Chama no WhatsApp!
```

## Exemplo

```bash
python scripts/diretor.py exemplos/roteiro-exemplo.txt --duracao 30
```

`exemplos/roteiro-exemplo-balao.txt` é um exemplo opcional inspirado em ofertas públicas do site balao.info.

## Licença

MIT. Personagens devem ser sempre originais.
