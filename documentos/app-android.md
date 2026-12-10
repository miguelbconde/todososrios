# App Android do Todos os Rios — Google Play

*Versão 1.0 · 10/12/2026 · publicado pela Palavra Comunicação*

## O que é

O app abre o próprio site (todososrios.com.br) em tela cheia, sem barra de endereço, com o ícone "rios" e a abertura em branco (noite azulada no modo escuro). Não há um segundo guia para manter: toda atualização do site aparece no app na hora. Sem cadastro, sem anúncio, sem rastreador. O código fica aberto no repositório, na pasta `android/`.

- **Nome do pacote (permanente):** `br.com.todososrios.app`
- **Compilação:** automática, no GitHub (`.github/workflows/app-android.yml`), sempre que algo muda em `android/`. O pacote sai sem assinatura no ramo `app-android-pacote` e é assinado fora do GitHub, com a chave de envio.
- **Chave de envio:** arquivo `todososrios-chave-de-envio.jks` e a senha, entregues à coordenação editorial em 10/12/2026. Ficam guardados fora do repositório (público). Se a chave se perder, o Google permite trocá-la, porque a chave definitiva do app fica com o próprio Google ("Assinatura de apps do Google Play").
- **Ligação site–app:** `docs/.well-known/assetlinks.json`. Hoje traz a impressão digital da chave de envio. Depois do primeiro envio, falta acrescentar a da chave do Google (ver passo 6). Sem isso, o app funciona, mas mostra uma barra de endereço no topo.
- **Privacidade:** https://todososrios.com.br/privacidade/

## Passo a passo no Google Play Console

1. Com o D-U-N-S em mãos, criar a conta de desenvolvedor como **organização** (Palavra Comunicação), em play.google.com/console. Taxa única de US$ 25. Conta de organização não precisa do teste fechado de 12 pessoas por 14 dias.
2. **Criar app:** nome "Todos os Rios"; idioma padrão português (Brasil); App (não jogo); Gratuito.
3. **Preencher a ficha** com os textos e imagens abaixo.
4. **Questionários** ("Conteúdo do app"), respostas abaixo.
5. **Primeiro envio:** em "Teste interno", criar versão, aceitar a Assinatura de apps do Google Play e enviar o arquivo `todososrios-1.0.aab`. Adicionar o próprio e-mail como testador e instalar pelo link, para conferir no celular. Depois, "Promover para produção".
6. Em **Integridade do app → Assinatura de apps**, copiar a "Impressão digital do certificado SHA-256" da **chave de assinatura do app** e mandar ao Claude, que a acrescenta ao `assetlinks.json`.

## Ficha da loja

**Nome do app (até 30):** Todos os Rios

**Descrição curta (até 80):**
Agenda cultural do Rio: música, teatro, cinema, exposições. Aberta e gratuita.

**Descrição completa:**

Todos os Rios é a agenda cultural do Rio de Janeiro: a programação da cidade inteira, de hoje a dois meses à frente, num só lugar.

Música, teatro, dança, artes visuais, cinema, livros e debates, festas e feiras, atividades para crianças. Das grandes casas aos equipamentos públicos e espaços independentes, do Centro à Zona Oeste. Uma arena em Santa Cruz tem o mesmo espaço que uma casa de shows no Leblon.

O QUE VOCÊ ENCONTRA
• A boa de hoje: os destaques do dia, escolhidos com critérios públicos
• As boas do mês: o que pede planejamento, antes de esgotar
• Busca por artista, lugar ou bairro
• Filtros por dia, seção e região, e atalhos para "Só grátis", "Até R$ 40" e "Na rua"
• Grade de cinema com todas as sessões
• Botão para levar o evento à sua agenda do celular e para compartilhar com amigos
• Funciona sem internet com a última programação aberta
• Modo escuro e versões em inglês e espanhol

ABERTO E GRATUITO
Sem cadastro, sem anúncio, sem rastreador. Destaque não se vende. Cada informação é conferida e traz o link da fonte; os textos são nossos. Toda a programação também está disponível como dados abertos e em calendários que você assina no celular.

Todos os Rios é um projeto independente da Palavra Comunicação, sem vínculo com governos, patrocinadores ou plataformas de ingresso.

todososrios.com.br

**Tradução em inglês (opcional, para turistas).** Descrição curta: Rio de Janeiro cultural agenda: music, theatre, film, art. Open and free.
Descrição completa: Todos os Rios is the cultural agenda of Rio de Janeiro: what's on across the whole city, from today to two months ahead. Music, theatre, dance, art, film, books and talks, street parties and fairs, kids' activities, in every part of town. Today's picks, searchable by artist, venue or neighbourhood, with filters for free events, low prices and outdoor activities. Add events to your phone's calendar, share them with friends, and browse offline. No sign-up, no ads, no trackers. An independent project by Palavra Comunicação. todososrios.com.br

**Categoria:** Eventos · **Tags:** eventos, entretenimento, viagem e local
**E-mail de contato:** abreterio@gmail.com · **Site:** https://todososrios.com.br/
**Política de privacidade:** https://todososrios.com.br/privacidade/

**Imagens:** ícone 512 × 512 (`icone-512.png`), imagem de destaque 1024 × 500 (`imagem-de-destaque-1024x500.png`) e quatro telas de celular (início, A boa de hoje, busca, modo escuro).

## Respostas dos questionários ("Conteúdo do app")

- **Política de privacidade:** https://todososrios.com.br/privacidade/
- **Acesso ao app:** todas as funções estão disponíveis sem restrições (não há login).
- **Anúncios:** não, o app não contém anúncios.
- **Classificação do conteúdo:** categoria "Todos os outros tipos de app"; responder "não" a violência, sexo, linguagem imprópria, drogas, jogos de azar e interação entre usuários. Resultado esperado: Livre.
- **Público-alvo:** 18 anos ou mais (é um guia para adultos, inclusive pais; marcar faixas infantis traz exigências próprias para apps de crianças).
- **Segurança dos dados:** o app **não coleta nem compartilha** dados do usuário. Criptografia em trânsito: sim (o site só abre por https). Pedido de exclusão de dados: não se aplica (não há conta).
- **App de notícias:** não. **App do governo:** não. **Recursos financeiros:** nenhum. **Saúde:** não.
- **Identificador de publicidade:** não usa.

## Próximas versões

A cada nova versão do app (só quando mudar algo do próprio app, não do site), subir `versionCode` e `versionName` em `android/app/build.gradle`, deixar o GitHub compilar e assinar com a chave de envio.
