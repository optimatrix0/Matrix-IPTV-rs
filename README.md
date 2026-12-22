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

As fontes são projetos e catálogos de terceiros. Seus conteúdos, endereços, disponibilidade e critérios de inclusão podem mudar sem aviso. A inclusão de uma fonte não significa que o Matrix IPTV RS seja afiliado, patrocinado ou endossado por ela.

## Como a playlist é montada

O script [scripts/build_playlist.py](scripts/build_playlist.py):
1. Obtém as listas públicas configuradas.
2. Seleciona as entradas regionais identificáveis nas listas estaduais e municipais e aplica um filtro nominal à playlist Brasil do Free-TV.
3. Acrescenta os catálogos brasileiros da Pluto TV, Nexonic e Nexus.
4. Consulta o índice Nexus para localizar fluxos alternativos associados aos canais do catálogo brasileiro.
5. Remove URLs de transmissão exatamente repetidas, padroniza categorias por assunto e reúne os canais em grupos independentes do provedor. Os grupos regionais do RS aparecem como **RS - Regionais**, as categorias nacionais usam o prefixo **Brasil -**, e os fluxos alternativos ficam reunidos em **Backups** no fim da playlist.
6. Ordena os grupos e os canais alfabeticamente para facilitar a navegação nos players.
6. Publica o arquivo `playlist.m3u`.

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
