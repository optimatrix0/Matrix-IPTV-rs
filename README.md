# Matrix IPTV RS

Playlist M3U comunitária de canais gratuitos e publicamente acessíveis, com foco no Rio Grande do Sul (RS) e complementação por catálogos brasileiros de plataformas FAST.

**Playlist direta (M3U):**  
https://raw.githubusercontent.com/optimatrix0/Matrix-IPTV-rs/main/playlist.m3u

## Objetivo

Reunir em um único endereço M3U:
- Canais identificados como regionais do Rio Grande do Sul.
- Canais brasileiros disponibilizados publicamente pelas fontes Pluto TV, Nexonic e Nexus.
- Fluxos alternativos encontrados nas fontes, agrupados como **Backups** quando identificados.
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
| Free-TV | Playlist Brasil, filtrada por nomes reconhecidos como regionais do RS | https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_brazil.m3u8 |
| Pluto TV — Brasil | Canais brasileiros publicados no catálogo M3U da fonte | https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/plutotv_br.m3u |
| Nexonic — Brasil | Catálogo brasileiro | https://nexonic-technologies.github.io/nexonic-iptv/playlists/countries/br.m3u |
| Nexus — Brasil | Catálogo brasileiro | https://dearbulut.github.io/iptv/playlists/country/br.m3u |
| Nexus — índice de fluxos | Pesquisa de fluxos alternativos para canais presentes no catálogo brasileiro | https://dearbulut.github.io/iptv/playlists/index.m3u |
| Nexonic — rádios do Brasil | Fonte principal de estações de rádio; as identificadas no RS são separadas das demais | https://nexonic-technologies.github.io/nexonic-iptv/playlists/radio/countries/br.m3u |
| Radio Browser — API | Catálogo complementar de rádios brasileiras; usado como fonte secundária e alternativa de transmissão | https://docs.radio-browser.info/ |
| Pluto TV — EPG | Guia XMLTV para canais Pluto TV do Brasil | https://github.com/matthuisman/i.mjh.nz/raw/master/PlutoTV/br.xml.gz |
| Nexus — EPG Brasil | Guia XMLTV por país | https://dearbulut.github.io/iptv/epg/br.xml.gz |

As fontes são projetos e catálogos de terceiros. Seus conteúdos, endereços, disponibilidade e critérios de inclusão podem mudar sem aviso. A inclusão de uma fonte não significa que o Matrix IPTV RS seja afiliado, patrocinado ou endossado por ela.

## Como a playlist é montada

O script [scripts/build_playlist.py](scripts/build_playlist.py):
1. Obtém as listas públicas configuradas.
2. Seleciona as entradas regionais identificáveis nas listas estaduais e municipais e aplica um filtro nominal à playlist Brasil do Free-TV.
3. Acrescenta os catálogos brasileiros da Pluto TV, Nexonic e Nexus.
4. Consulta o índice Nexus para localizar fluxos alternativos associados aos canais do catálogo brasileiro.
5. Obtém a playlist de rádios do Nexonic como catálogo principal de rádio e separa as estações reconhecidas do RS das demais rádios brasileiras.
6. Consulta a API do Radio Browser por estações brasileiras verificadas. O gerador tenta os espelhos oficiais em sequência; quando um espelho falha, tenta o seguinte. Se todos falharem, mantém as rádios Nexonic e continua a geração normalmente. As estações repetidas do Radio Browser entram como alternativas dentro do grupo de rádio correspondente, sem serem misturadas com os canais de televisão.
7. Remove URLs de transmissão exatamente repetidas, padroniza categorias por assunto e reúne os itens em grupos: **RS - Regionais**, categorias **Brasil -**, **Rádios - RS**, **Rádios - Brasil** e **Backups**. As alternativas de rádio permanecem nas categorias de rádio, identificadas pelo nome como backup.
8. Declara os guias XMLTV do Pluto TV e do Nexus nos atributos `url-tvg` e `x-tvg-url` do cabeçalho M3U. O preenchimento do EPG depende de o player reconhecer esses atributos e de o identificador `tvg-id` do canal existir no guia correspondente.
9. Ordena os grupos e os itens alfabeticamente para facilitar a navegação nos players.
10. Publica o arquivo `playlist.m3u`.

**Rádios:** o Nexonic é a primeira fonte; o Radio Browser é complementar. A API do Radio Browser é comunitária e gratuita, mas sua própria documentação informa que o serviço pode sofrer indisponibilidades. Por isso, o gerador tenta espelhos diferentes e não depende dela para concluir a playlist. Só entram estações marcadas como funcionando pela verificação do catálogo e com endereço HTTP ou HTTPS. Quando uma estação aparece nas duas fontes, o fluxo Nexonic fica primeiro e o Radio Browser é mantido como alternativa, dentro de **Rádios - RS** ou **Rádios - Brasil**. O filtro regional usa o código estadual, o nome do estado e, como complemento, nomes de emissoras/localidades; metadados incompletos podem fazer alguma rádio gaúcha aparecer no grupo Brasil. Rádios não recebem programação de TV no EPG.

**EPG:** a playlist anuncia dois guias XMLTV externos. Nem todos os canais terão programação, pois isso depende da correspondência entre `tvg-id` e os identificadores presentes nos guias. Os guias são mantidos por terceiros e podem mudar.

**Atenção aos backups:** um endereço alternativo é apenas uma segunda fonte de transmissão. Ele pode estar indisponível, apontar para uma qualidade diferente ou deixar de funcionar. A presença na playlist não representa teste contínuo de disponibilidade nem garantia de failover automático no player.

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
