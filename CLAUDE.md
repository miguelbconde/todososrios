# Todos os Rios (antes Largo) — orientações para o Claude

- Leia `documentos/plano-diretor.md` e `documentos/guia-de-design.md` antes de mudar qualquer coisa.
- A coordenação editorial não programa. Não peça decisões técnicas nem entregue código para montar. Fale em português, sem jargão.
- O site publicado fica em `docs/` (GitHub Pages). Nunca edite `docs/index.html` à mão: mude `ferramentas/modelo.html` e rode `python3 ferramentas/gerar.py <edição>`.
- As fichas moram na base permanente `dados/fichas.json`; a edição da semana (`dados/edicoes/<data>/`) é montada pelo robô (`ferramentas/montar.py`). Nunca edite a base à mão: entregue com `ferramentas/entregar.py`. Toda ficha guarda o trecho exato da fonte. Destaques só com status "conferido".
- Sem orçamento: só ferramentas e fontes gratuitas e abertas, nada carregado de terceiros no site, nenhum rastreador.
- Não coloque no repositório imagens de terceiros (páginas de jornal, capas de disco, fotos).
- O site da Secretaria Municipal de Cultura bloqueia acesso da nuvem (inclusive o GitHub). O texto do PDF semanal chega às quintas em `entrada/` (`.txt`), por uma tarefa agendada que usa o Chrome da coordenação. Só peça o PDF se ele não tiver chegado.
- Ao terminar uma sessão com mudanças, atualize também os documentos do Projeto no claude.ai.
- Para coletar, redigir e entregar fichas, siga `documentos/protocolo-de-coleta.md` (versão 3). Quem faz o quê: `documentos/divisao-de-tarefas.md`.
