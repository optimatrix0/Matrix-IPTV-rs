# Matrix IPTV RS

Playlist M3U comunitária de canais gratuitos e publicamente acessíveis, com foco no Rio Grande do Sul (RS) e complementação por catálogos brasileiros de plataformas FAST.

**Playlist direta (M3U):**  
https://raw.githubusercontent.com/optimatrix0/Matrix-IPTV-rs/main/playlist.m3u

## Objetivo

Reunir em um único endereço M3U:
- Canais identificados como regionais do Rio Grande do Sul.
- Canais brasileiros disponibilizados publicamente pelas fontes Pluto TV, Nexonic e Nexus.
- Fluxos alternativos associados ao mesmo canal, com o mesmo `tvg-id` e `group-title`, em entradas consecutivas para players que oferecem failover.
- Metadados disponíveis, como nome, identificador, logotipo, categoria e EPG.
- Rádios online do Rio Grande do Sul e de outras regiões do Brasil, em grupos separados.
- Guias de programação XMLTV do Pluto TV e do IPTV Nexus, declarados no cabeçalho M3U.

A seleção regional depende dos metadados e dos nomes publicados pelas fontes. Portanto, um canal pode não ser identificado como gaúcho se a fonte não o classificar corretamente. A playlist não promete conter literalmente todos os canais existentes no estado.

## Fontes de dados

O gerador consulta as seguintes listas públicas:

| Fonte | Conteúdo utilizado | Endereço |
|---|---|---|
| IPTV-org — subdivisão RS | Lista regional do Rio Grande do Sul | https://iptv-org.github.io/iptv/subdivisions/br-rs.m3u |
| IPTV-org — Passo Fundo | Lista municipal complementar | https://iptv-org.github.io/iptv/cities/brpfo.m3u |
| IPTV-org — Porto Alegre | Lista municipal complementar | https://iptv-org.github.io/iptv/cities/brpoa.m3u |
| IPTV-org — Brasil | Descoberta adicional de canais locais por nomes dos municípios gaúchos | https://iptv-org.github.io/iptv/countries/br.m3u |
| IBGE — Municípios do RS | Relação oficial dos municípios usada para ampliar a identificação regional | https://servicodados.ibge.gov.br/api/v1/localidades/estados/RS/municipios |
| Free-TV | Playlist Brasil, filtrada por nomes reconhecidos como regionais do RS | https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_brazil.m3u8 |
| Pluto TV — Brasil | Playlist upstream com JWT brasileiro renovado periodicamente; o gerador valida a validade do token e migra o endpoint | https://raw.githubusercontent.com/BuddyChewChew/pluto/refs/heads/main/pluto_br.m3u |
| Nexonic — Brasil | Catálogo brasileiro | https://nexonic-technologies.github.io/nexonic-iptv/playlists/countries/br.m3u |
| Nexus — Brasil | Catálogo brasileiro | https://dearbulut.github.io/iptv/playlists/country/br.m3u |
| IPTV-BR Updater — estáveis | Complemento de canais brasileiros com verificação de HLS; entram apenas URLs HTTPS brasileiras sem marcação de transmissão parcial ou bloqueio geográfico | https://raw.githubusercontent.com/josemtocco/iptv-br-updater/main/playlists/canais_br_estaveis.m3u |
| Nexus — índice de fluxos | Pesquisa de fluxos alternativos para canais presentes no catálogo brasileiro | https://dearbulut.github.io/iptv/playlists/index.m3u |
| Nexonic — rádios do Brasil | Fonte principal de estações de rádio; as identificadas no RS são separadas das demais | https://nexonic-technologies.github.io/nexonic-iptv/playlists/radio/countries/br.m3u |
| Radio Browser — API | Catálogo complementar de rádios brasileiras; usado como fonte secundária e alternativa de transmissão | https://docs.radio-browser.info/ |
| Pluto TV — EPG | Guia XMLTV para canais Pluto TV do Brasil | https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz |
| Nexus — EPG Brasil | Guia XMLTV por país | https://dearbulut.github.io/iptv/epg/br.xml.gz |

As fontes são projetos e catálogos de terceiros. Seus conteúdos, endereços, disponibilidade e critérios de inclusão podem mudar sem aviso. A inclusão de uma fonte não significa que o Matrix IPTV RS seja afiliado, patrocinado ou endossado por ela.

## Como a playlist é montada

O script [scripts/build_playlist.py](scripts/build_playlist.py):
1. Obtém as listas públicas configuradas.
2. Seleciona as entradas regionais identificáveis na lista estadual e nas listas municipais; consulta também a playlist brasileira do IPTV-org e a lista Free-TV, procurando nomes de emissoras associados aos 497 municípios do RS conforme a API pública do IBGE. Isso amplia a descoberta, mas não significa que exista um canal em cada município ou que toda emissora informe sua cidade no nome.
3. Obtém a playlist brasileira atualizada da Pluto TV, valida o JWT e reconstrói os endereços no endpoint v2; acrescenta também os catálogos brasileiros da Nexonic e Nexus.
4. Consulta o índice Nexus para localizar fluxos alternativos associados aos canais do catálogo brasileiro. Também consulta a lista estável do IPTV-BR Updater, que testa manifestos HLS; filtra canais brasileiros, ignora itens marcados como não 24/7 ou geo-blocked e descarta URLs repetidas na montagem final. Os fluxos de um mesmo canal são emitidos em sequência com o mesmo `tvg-id`, nome e categoria; não são colocados em uma categoria separada chamada Backups.
5. Obtém a playlist de rádios do Nexonic como catálogo principal de rádio e separa as estações reconhecidas do RS das demais rádios brasileiras.
6. Consulta a API do Radio Browser por estações brasileiras verificadas. O gerador tenta os espelhos oficiais em sequência; quando um espelho falha, tenta o seguinte. Se todos falharem, mantém as rádios Nexonic e continua a geração normalmente. As estações repetidas do Radio Browser entram como alternativas dentro do grupo de rádio correspondente, sem serem misturadas com os canais de televisão.
7. Agrupa fontes primárias e alternativas pela identidade do canal, remove URLs repetidas, padroniza categorias em português e mantém os fluxos alternativos imediatamente junto ao canal original. Um mesmo canal pode aparecer em mais de uma categoria quando seu conteúdo se enquadra em vários temas (por exemplo, Gospel Cartoon em **BR - Animações** e **BR - Religiosos**). Os grupos principais são **01 - RS - Regionais**, categorias **BR -**, **Experimental**, **Rádios - RS** e **Rádios - BR**.
8. Declara os guias XMLTV do Pluto TV e do Nexus nos atributos `url-tvg` e `x-tvg-url` do cabeçalho M3U. O preenchimento do EPG depende de o player reconhecer esses atributos e de o identificador `tvg-id` do canal existir no guia correspondente.
9. Ordena os grupos e os itens alfabeticamente para facilitar a navegação nos players.
10. Publica o arquivo `playlist.m3u`.

**Rádios:** o Nexonic é a primeira fonte; o Radio Browser é complementar. A API do Radio Browser é comunitária e gratuita, mas sua própria documentação informa que o serviço pode sofrer indisponibilidades. Por isso, o gerador tenta espelhos diferentes e não depende dela para concluir a playlist. Só entram estações marcadas como funcionando pela verificação do catálogo e com endereço HTTP ou HTTPS. Quando uma estação aparece nas duas fontes, o fluxo Nexonic fica primeiro e o Radio Browser é mantido como alternativa, dentro de **Rádios - RS** ou **Rádios - BR**. O filtro regional usa o código estadual, o nome do estado e, como complemento, nomes de emissoras/localidades; metadados incompletos podem fazer alguma rádio gaúcha aparecer no grupo Brasil. Rádios não recebem programação de TV no EPG.

**Pluto TV:** a lista anterior usava URLs de reprodução antigas. O gerador agora consome a playlist brasileira atualizada do projeto BuddyChewChew, verifica se o JWT ainda está válido e indica Brasil, e converte os endereços para o endpoint atual do stitcher v2. A fonte upstream renova os tokens periodicamente; se ela parar de atualizar ou a Pluto alterar a API, os canais podem voltar a falhar. A disponibilidade também depende do suporte do player aos requisitos de DRM da Pluto.

**Atenção aos fluxos alternativos:** cada alternativa é representada por outra entrada `#EXTINF` consecutiva com o mesmo `tvg-id`, nome e `group-title` do canal principal. Isso permite que players que agrupam fontes por identificador tratem os endereços como opções do mesmo canal. O comportamento de troca automática depende do player; não há garantia de failover em todos os aplicativos.


## Categorias múltiplas e grupo Experimental

As categorias nacionais usam o prefixo **BR** e nomes em português. Canais com mais de um tema são listados em cada categoria correspondente. O grupo **Experimental** é reservado a fontes públicas cuja natureza ou compatibilidade ainda precise ser testada. Ele não será preenchido com links de acesso não autorizado a canais por assinatura: a presença de uma URL pública em uma lista de terceiros não comprova licença de retransmissão.

TCL Channel e Samsung TV Plus têm grades brasileiras oficiais, mas as relações de canais publicadas pelas plataformas não equivalem a playlists M3U públicas. Encontramos listas M3U de terceiros para esses serviços, porém são compilações manuais antigas, sem garantia de atualização, origem ou autorização dos fluxos. Por isso, não foram incorporadas automaticamente. Soul TV já aparece em fontes públicas de canais individuais; somente fluxos públicos e verificáveis poderão entrar no catálogo.

## Compatibilidade específica com OpenTV

O OpenTV cria e ordena as categorias alfabeticamente, em vez de respeitar a primeira ocorrência de cada grupo no arquivo M3U. Por isso, a categoria regional usa o prefixo **01 -** para aparecer antes das categorias brasileiras e de rádio.

O OpenTV também identifica uma variante pelo conjunto de identificador do canal, nome normalizado, marcador de qualidade e categoria. Entradas repetidas com o mesmo canal e a mesma qualidade podem ser deduplicadas durante a importação. Portanto, repetir URLs idênticas em várias linhas M3U não garante que o OpenTV as mantenha como opções alternativas. O seletor de qualidade do OpenTV é voltado a variantes identificadas por qualidades diferentes; ele não deve ser confundido com failover automático entre fontes equivalentes. Não inventamos rótulos de resolução para forçar alternativas: isso poderia fazer o player exibir uma qualidade falsa. Para preservar alternativas de mesma qualidade corretamente, o próprio OpenTV precisaria oferecer suporte explícito a múltiplas fontes equivalentes ou a uma lista de failover por canal.

## Atualização automática

O GitHub Actions executa a montagem:
- quando há alterações relevantes no repositório;
- manualmente, pelo acionamento do workflow;
- em agenda periódica, quatro vezes ao dia (a cada seis horas).

O arquivo M3U é atualizado no próprio repositório quando há mudanças no resultado da geração. A organização visual é feita pelos metadados `group-title` do padrão M3U, que permitem aos players separar e filtrar categorias; a aparência final depende do aplicativo utilizado. Se uma fonte falhar durante uma execução, o gerador tenta novamente até três vezes, registra o aviso no log e continua com as demais fontes disponíveis. Para evitar substituir uma playlist boa por uma geração incompleta, a publicação é interrompida se menos de duas fontes principais fornecerem canais. Antes do commit, o workflow verifica a sintaxe dos scripts e valida o cabeçalho M3U, a estrutura das entradas, as URLs e a ausência de duplicatas.

## Transparência, direitos e base legal

Este projeto é um **agregador técnico de referências M3U**. Ele organiza endereços e metadados encontrados em fontes de terceiros. Não hospeda, grava, retransmite, descriptografa ou fornece os sinais audiovisuais, e não vende acesso a canais.

A recepção livre e gratuita de um sinal de televisão aberta por antena não deve ser confundida com uma autorização geral para copiar, retransmitir ou redistribuir o sinal pela internet. A legalidade depende da origem de cada fluxo, dos direitos envolvidos e das permissões aplicáveis.

Referências normativas oficiais:

- **Lei nº 9.610/1998 — Direitos Autorais:** os arts. 28 e 29 tratam dos direitos exclusivos e das autorizações para utilização de obras; os arts. 89 e 95 tratam de direitos conexos e dos direitos das empresas de radiodifusão sobre retransmissão, fixação e reprodução de suas emissões.  
  https://www.planalto.gov.br/ccivil_03/leis/l9610.htm
- **Serviço de Retransmissão de Televisão (RTV):** a página oficial do Governo Federal descreve o serviço regulado de retransmissão de sinais de televisão.  
  https://www.gov.br/pt-br/servicos/obter-outorga-para-exercer-servico-de-rtv

Por isso, **não afirmamos que todo fluxo listado esteja automaticamente autorizado para redistribuição por terceiros** apenas por estar acessível na internet ou constar em uma playlist pública. O usuário deve priorizar os players, sites e aplicativos oficiais das emissoras e plataformas, respeitar os termos de uso e verificar a autorização da fonte antes de republicar ou explorar comercialmente qualquer sinal. Caso um titular identifique conteúdo que não deva constar, poderá solicitar sua revisão ou remoção.

## Licença e responsabilidade

O código de automação deste repositório pode ser reutilizado conforme a licença indicada no arquivo de licença, quando existente. Essa licença não concede direitos sobre marcas, logotipos, programas, obras audiovisuais, sinais de radiodifusão ou serviços de terceiros.

Este projeto é fornecido no estado em que se encontra, sem garantia de disponibilidade, continuidade, qualidade ou adequação dos fluxos. O uso é por conta e responsabilidade de quem acessa cada fonte.

---

**Projeto independente e sem fins comerciais.** Matrix IPTV RS é um nome de organização para esta playlist comunitária, não uma declaração de vínculo com as fontes relacionadas.


## Nova fonte FAST: Runtime.tv Brasil

A automação também consulta a playlist pública mantida pelo projeto [m3u-fast-br](https://github.com/josemtocco/m3u-fast-br), que coleta os canais lineares da Runtime.tv a partir da API oficial OTTera. A integração mantém apenas URLs HTTPS diretas, descarta encurtadores e remove canais identificados como feeds em espanhol ou de outros países. Os canais entram na categoria **BR - FAST** e passam pelo mesmo processo de deduplicação da playlist.

A fonte upstream é atualizada a cada seis horas pelo mantenedor. A presença de um canal na M3U não garante reprodução permanente: disponibilidade, geobloqueio e compatibilidade do player continuam dependendo do serviço de origem.


## Verificação automática de disponibilidade dos streams

Antes de gravar a nova M3U, o gerador testa cada URL única em paralelo, usando requisição HTTP GET com cabeçalho Range e lendo somente os primeiros bytes. Isso evita baixar transmissões inteiras e também cobre servidores que rejeitam requisições HEAD.

- HTTP 200 OK e HTTP 206 Partial Content são considerados respostas acessíveis.
- Erros HTTP definitivos, como 403 e 404, e falhas persistentes de conexão são removidos da geração atual.
- Falhas temporárias (timeout, HTTP 408, 425, 429 ou 5xx) recebem uma segunda tentativa.
- Cada URL é consultada uma única vez por execução, mesmo quando aparece como alternativa em mais de uma categoria.
- Os fluxos que passam continuam agrupados no mesmo canal. Um fluxo removido não é apagado da fonte: se voltar a aparecer e responder corretamente numa execução futura, será incluído novamente.
- A geração é interrompida se menos de dez URLs únicas passarem, para proteger a playlist publicada anteriormente.

O módulo reutilizável está em `scripts/check_streams.py`. Cada execução gera `reports/stream-check-latest.json`, com horário, status HTTP e resultado por endereço. O workflow anexa esse relatório à execução do GitHub Actions como artefato por 30 dias. O teste HTTP confirma a resposta do servidor, mas não garante que o player consiga decodificar o vídeo, que o canal esteja transmitindo programação ou que o acesso não dependa de cookies, DRM ou geolocalização.
