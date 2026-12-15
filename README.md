# Todos os Rios

**Agenda cultural aberta do Rio de Janeiro** · [todososrios.com.br](https://todososrios.com.br)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25217165.svg)](https://doi.org/10.5281/zenodo.25217165)

Shows, rodas de samba, teatro, exposições, cinema, livros e debates, festas, feiras e programação infantil em todas as regiões da cidade, de hoje até dois meses à frente. Atualizada todos os dias. Grátis e preço popular sempre sinalizados. Sem cadastro, sem anúncio, sem rastreador.

O projeto parte do direito à cidade: a informação sobre a vida cultural do Rio é um bem comum e deve circular livre, ao alcance de quem mora na cidade e de quem está de passagem.

## Dados abertos

Toda a agenda está disponível em formato aberto, em endereços fixos atualizados diariamente. Não há cadastro, chave nem limite de uso. Página com explicação dos campos: [todososrios.com.br/dados](https://todososrios.com.br/dados/).

| Arquivo | O que tem |
|---|---|
| [`sessoes.csv`](https://todososrios.com.br/dados/sessoes.csv) | Uma linha por dia e hora de cada evento (separador `;`) |
| [`eventos.csv`](https://todososrios.com.br/dados/eventos.csv) | Uma linha por atividade, inclusive exposições em cartaz (separador `;`) |
| [`eventos.json`](https://todososrios.com.br/dados/eventos.json) | Base completa: sessões, preços, links de ingresso e sinopses em português, inglês e espanhol |
| [`datapackage.json`](https://todososrios.com.br/dados/datapackage.json) | Descrição no padrão [Frictionless Data](https://frictionlessdata.io/) |
| [`todososrios-geral.ics`](https://todososrios.com.br/calendarios/todososrios-geral.ics) | Calendário assinável com todos os eventos |
| [`todososrios-destaques.ics`](https://todososrios.com.br/calendarios/todososrios-destaques.ics) | Calendário assinável com os destaques do dia ("A boa") |

Campos principais: data, hora, título, seção, local, endereço, bairro, região da cidade, preço, gratuidade, faixa de preço, classificação indicativa, acessibilidade, se é na rua, link oficial e sinopse.

Para usar numa planilha do Google: `=IMPORTDATA("https://todososrios.com.br/dados/sessoes.csv"; ";")`

**Como dar o crédito:** "Dados: Todos os Rios (todososrios.com.br), ODbL 1.0", com link.

**Para citar em pesquisa:** Conde, Miguel. *Todos os Rios: agenda cultural aberta do Rio de Janeiro*. Zenodo, 2026. [doi.org/10.5281/zenodo.25217165](https://doi.org/10.5281/zenodo.25217165). Cópias mensais da base ficam arquivadas no Zenodo.

Usou os dados em alguma reportagem, pesquisa, mapa ou aplicativo? Conte para a gente: abreterio@gmail.com.

### In English

Todos os Rios is an open, free cultural agenda for the city of Rio de Janeiro, Brazil: concerts, theatre, exhibitions, cinema, talks, street parties, fairs and children's events across every region of the city, from today to two months ahead, updated daily. The full dataset is published as CSV and JSON (with event descriptions in Portuguese, English and Spanish), plus subscribable iCalendar feeds, under the ODbL 1.0 licence, with no sign-up or API key. See the table above for the file addresses.

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| `docs/` | O site publicado: página principal, versões em inglês e espanhol, calendários (`calendarios/*.ics`) e dados abertos (`dados/`) |
| `documentos/` | Plano diretor, guia de design, protocolo de coleta e demais documentos do projeto |
| `dados/` | Mapa de fontes (`fontes.csv`), base permanente de fichas e a base de cada edição (`edicoes/<data>/`) |
| `ferramentas/` | Robô de coleta, gerador do site, dos calendários e dos dados abertos |
| `android/` | Aplicativo para Android, que abre o próprio site |

## Como a agenda é feita

1. Coleta diária nas fontes: sites de espaços culturais, programação da Secretaria Municipal de Cultura, plataformas de ingresso e envios diretos.
2. Redação das fichas com sinopse própria, guardando o trecho da fonte de cada informação.
3. Conferência independente, campo a campo, e conferência mecânica por regras.
4. Escolha dos destaques ("A boa") segundo critérios públicos.
5. Geração do site, dos calendários e dos dados abertos.

Usamos inteligência artificial para reunir, conferir e selecionar a programação. Encontrou um erro? Cada evento no site tem um link para corrigir.

## Licenças

- Dados: [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- Textos: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br)
- Código: [MIT](https://opensource.org/license/mit)
- Fontes tipográficas embutidas: sob SIL Open Font License.

Pode copiar, reutilizar e adaptar, inclusive para fins comerciais, desde que cite a fonte e mantenha abertas as obras derivadas de textos e dados.

Um projeto da Palavra Comunicação.
