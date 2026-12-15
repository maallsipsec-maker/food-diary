# Diário alimentar e de sintomas

[English](README.md) · [Magyar](README.hu.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Polski](README.pl.md) · **Português** · [中文](README.zh.md)

Um pequeno aplicativo web auto-hospedado para que famílias registrem as refeições, os sintomas e as evacuações de uma criança e entreguem ao médico um resumo claro. Interface em português, inglês, húngaro, alemão, espanhol, francês, polonês e chinês.

- Refeições com ingredientes, os 14 alérgenos da UE, gatilhos digestivos (FODMAP, histamina, gordura…) e origem do alimento
- Sintomas com intensidade, duração e a refeição após a qual surgiram; fezes pela escala de Bristol
- Tabelas de frequência comparadas à média geral, com a marcação estatística «observar»
- Fases de exclusão / reintrodução / tratamento, comparadas ao período anterior
- Relatório para impressão (A4 / PDF) e link somente leitura com validade e código QR para o médico
- Vários perfis de crianças, login com sessões, tema claro/escuro, backup completo em JSON

Biblioteca padrão do Python + SQLite: sem dependências externas, e o navegador não carrega nada de outros servidores.

> **Importante:** o diário gera estatísticas de frequência, não um diagnóstico, e não substitui o médico. Só exclua alimentos após consultar um alergologista ou gastroenterologista: a exclusão precoce pode alterar os resultados dos exames. Em caso de sintomas agudos (dificuldade para respirar, inchaço no rosto ou na língua, vômitos repetidos, sonolência incomum), ligue imediatamente para a emergência (112 / 192).

## Início rápido (Docker)

Imagem pronta no GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 e arm64, recriada a cada versão):

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="ana:senha1,joao:senha2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Ou com o `docker-compose.yml` incluído: `docker compose pull && docker compose up -d` (imagem pronta) ou `docker compose up -d --build` (compilar a partir do código). Antes, altere as senhas nele. O banco de dados fica no volume `naplo-data` e é preservado nas atualizações da imagem.

O contêiner escuta em `127.0.0.1:8080`; coloque na frente um proxy reverso com HTTPS, por exemplo Caddy:

```
diario.example.com.br {
    reverse_proxy 127.0.0.1:8080
}
```

Não o exponha sem HTTPS: a senha e o cookie de sessão trafegariam sem criptografia.

Atrás de um proxy reverso, o contêiner vê o proxy como o gateway da rede Docker. Informe esse endereço em `TRUSTED_PROXIES` (veja `docker network inspect`); caso contrário, o limite de tentativas de login trata todos os clientes como um único IP.

A imagem é criada e publicada por `.github/workflows/docker.yml` sempre que uma nova versão é publicada no GitHub (por ex. a tag `v1.2.0`); também pode ser iniciada manualmente na aba Actions.

## Proxmox LXC (sem Docker)

Em um contêiner Debian/Ubuntu (nesting não é necessário), como root, a partir da pasta descompactada:

```
sh install.sh
nano /etc/naplo.env        # definir as senhas
systemctl enable --now naplo
```

Atualizar para uma nova versão a partir da pasta descompactada: `sh deploy.sh` (banco de dados e senhas são mantidos).

Atualização com um único arquivo: `sh tools/build-deploy.sh` gera `naplo-deploy.sh`, um único arquivo com o programa inteiro (com backup, soma de verificação e reversão automática). Copie-o para o contêiner e execute `sh naplo-deploy.sh`. Ele tem cerca de 170 KB: transfira-o como arquivo, colá-lo no terminal pode travar o console. Ele também vem anexado a cada versão no GitHub.

O serviço roda com o usuário `naplo` e os dados ficam em `/var/lib/naplo/naplo.db`. Aponte o proxy reverso para a porta 8080 do contêiner e libere essa porta no firewall apenas para o proxy. Os backups de contêineres do Proxmox (`vzdump`) incluem o banco de dados.

## Configuração

Variáveis de ambiente (`/etc/naplo.env` no LXC, `environment:` no Docker):

| Variável | Significado |
|---|---|
| `AUTH_USERS` | `ana:senha1,joao:senha2` – página de login com cookie de sessão. Sem vírgula na senha nem dois-pontos no nome de usuário. |
| `TRUSTED_PROXIES` | Endereços IP do proxy reverso (padrão `127.0.0.1,::1`). Somente deles o último elemento de `X-Forwarded-For` é aceito para o log e o limite de tentativas. |
| `TRUST_PROXY_USER_HEADER` | por ex. `Remote-User`: o proxy reverso (Authelia, Authentik…) faz o login e repassa o nome de usuário neste cabeçalho. O servidor deve então ser acessível apenas pelo proxy. |
| `DB_PATH` | Arquivo SQLite (padrão `./data/naplo.db`; Docker: `/data/naplo.db`) |
| `HOST`, `PORT` | padrão `0.0.0.0`, `8080` |

Sem nenhuma variável de autenticação, qualquer pessoa pode acessar o diário – apenas para testes.

## Login

- Página de login em `/login`, cookie de sessão (HttpOnly, SameSite=Lax, Secure atrás de um proxy HTTPS). «Manter conectado» vale por 30 dias; caso contrário, 1 dia. Cada registro mostra quem o fez. O menu de saída permite sair neste dispositivo ou em todos.
- A autenticação HTTP Basic funciona para scripts (curl, Home Assistant…), mas não no navegador: ele reenviaria silenciosamente as credenciais Basic salvas após o logout.
- Limite de tentativas: em 5 minutos, 10 falhas por IP e 50 no total resultam em HTTP 429. O limite global protege contra troca de IP, mas durante um ataque também pode bloquear logins legítimos por 5 minutos.
- Atrás de um proxy, o log do serviço (`journalctl -u naplo`) mostra o IP real do cliente com o do proxy entre parênteses; ao iniciar, lista os proxies confiáveis.
- Se o proxy fizer o login, exclua `/r/*` e `/api/shared/*` da proteção; caso contrário, o link do médico também pedirá login.

## Uso

**Tipos de registro**
- Refeição: alimento, produto/ingredientes, quantidade, preparo, origem (caseiro / cantina, restaurante / alimento pronto), alérgenos («contém» e «pode conter vestígios»), outros gatilhos.
- Sintoma: etiquetas de sintomas, intensidade, após qual refeição, duração, medida tomada.
- Fezes: escala de Bristol 1–7. Apenas a consistência anormal (1–2, 5–7) conta como sintoma no resumo; o relatório mostra a distribuição separadamente.

**Visualização do diário.** Por padrão, apenas o dia de hoje fica expandido (ou o último dia, se hoje não houver registros); os outros dias mostram um resumo e se abrem com um clique. O navegador lembra a opção «Expandir todos os dias».

**Resumo.** As tabelas mostram «seguido de sintoma / total» (por ex. `4 / 6`) ao lado da média de todas as refeições. «Observar» aparece apenas para itens com pelo menos 5 ocorrências cujo limite inferior de Wilson (95%) continua acima da média; itens mais raros aparecem esmaecidos. São hipóteses, não provas: muitos itens são comparados, os ingredientes aparecem juntos e a janela de tempo também reflete o horário do dia. Um sintoma vinculado a uma refeição feita depois dele não é atribuído a essa refeição; é contado pela janela de tempo. Os dias de uma fase de tratamento ficam fora das tabelas por padrão (opção no resumo e no relatório).

**Fases.** Na aba de resumo é possível registrar exclusão, reintrodução ou tratamento (por ex. antibiótico): o quê, desde quando, até quando (vazio: em andamento). O diário mostra a fase em curso e o número do dia. O resumo e o relatório comparam os dias com sintomas de cada fase com um período anterior de mesma duração; nas exclusões, avisam se mesmo assim foi consumido um alimento que contém o item excluído (ou vestígios).

**Perfis.** A criança é escolhida no cabeçalho; cada visualização e cada link compartilhado mostra apenas esse perfil. Um perfil só pode ser excluído se estiver vazio e não for o último.

**Relatório e compartilhamento.** A aba «Resumo para o médico» abre o relatório: eventos de sintomas, tabelas de alérgenos e alimentos, fases, distribuição das fezes e o diário completo por dia. «Imprimir / Salvar em PDF» imprime em A4. «Compartilhar por link» cria um link impossível de adivinhar e somente leitura (`/r/<token>`, válido por 1, 7 ou 30 dias), que abre sem login; apenas um hash é armazenado e qualquer link pode ser revogado. O relatório mostra o diário inteiro (sem os nomes de quem registrou) – compartilhe apenas com o médico e revogue após a consulta. As páginas compartilhadas enviam `X-Robots-Tag: noindex`.

**Backup.** No fim do resumo: «Baixar backup completo (JSON)» exporta todos os perfis, registros e fases (`GET /api/export`). «Restaurar de um arquivo» só adiciona o que falta – nada é sobrescrito ou excluído, então o mesmo arquivo pode ser importado várias vezes. Os links compartilhados não são incluídos. Tamanho máximo de importação: 20 MB; se necessário, aumente o limite do proxy (nginx padrão 1 MB: `client_max_body_size`).

Backup do banco em funcionamento no Docker:

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Idiomas

Português, inglês, húngaro, alemão, espanhol, francês, polonês e chinês. A interface segue o idioma do navegador (húngaro se não houver dicionário para ele) e pode ser trocada no cabeçalho, na página de login e no relatório; a escolha fica salva por navegador.

Os valores armazenados (alérgenos, sintomas, gatilhos, origem, preparo, duração) permanecem em húngaro no banco de dados, então trocar de idioma nunca afeta os registros existentes; apenas a exibição é traduzida.

Para adicionar um idioma, veja a seção [Languages do README em inglês](README.md#languages).

Os textos gerados pelo servidor (página de link expirado, erros da API) estão em húngaro; a página de login traduz os erros pelo código de status.

## Estrutura do projeto

Veja o [README em inglês](README.md#project-layout).

As listas de alérgenos, gatilhos e origens ficam em dois lugares: `static/js/model.js` e `server.py`. Altere sempre as duas.

## Testes

`sh tests/run.sh` – cada teste usa seu próprio banco temporário e sua própria porta. Requer `pip install playwright opencv-python` e `playwright install chromium`.

## Licença

MIT, veja [LICENSE](LICENSE). A biblioteca de códigos QR incluída (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) também é licenciada sob MIT; seu cabeçalho de licença é mantido no arquivo.
