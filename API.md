# API do projeto TodyBet

Base local: `http://127.0.0.1:8000`. Envie JSON com `Content-Type: application/json`.
Autenticação por cookie de sessão HttpOnly. O navegador o envia automaticamente.

| Método | Rota | Uso |
|---|---|---|
| POST | /api/register | Cria conta com `name`, `email`, `password` e inicia sessão |
| POST | /api/login | Valida `email`, `password` e inicia sessão |
| POST | /api/logout | Encerra a sessão atual; corpo `{}` |
| GET | /api/me | Retorna perfil e preferências da conta autenticada |
| PUT | /api/profile | Atualiza `name` e `team` |
| GET | /api/games | Retorna 12 partidas demonstrativas |
| PUT | /api/preferences | Salva `favorites` (lista de IDs) e `picks` (mapa ID → a/draw/b) |
| GET | /api/avatar | Retorna os bytes da foto da conta autenticada |
| PUT | /api/avatar | Recebe `image` em base64, sem prefixo data URL |
| DELETE | /api/avatar | Remove a foto; corpo `{}` |

Todas as rotas, exceto cadastro e login, exigem sessão. Favoritos, palpites e
fotos são associados ao usuário da sessão, nunca a um ID enviado pelo cliente.
As senhas e seus hashes não são retornados pela API. Os dados das partidas
estão em `data/games.json` e são exemplos, sem conexão com serviço externo.

Erros retornam `{"error":"mensagem"}`. Códigos: 400 validação, 401 sessão ou
credenciais inválidas, 403 origem inválida, 404 inexistente, 409 e-mail já
cadastrado, 413 corpo grande, 415 formato incorreto, 429 excesso de tentativas.

Arquitetura: páginas HTML + CSS → fetch JavaScript → API Python → SQLite.
O banco é criado automaticamente e deve ser preservado para manter as contas.
A aplicação foi preparada para demonstração local. Publicação exigiria
hospedagem apropriada, HTTPS, cookies Secure, backups e revisão operacional.

## Carteira de créditos fictícios

| Método | Rota | Uso |
|---|---|---|
| GET | /api/wallet | Consulta `balance`, `transactions` e `demo: true` |
| POST | /api/wallet/transactions | Simula uma movimentação com `type`, `amount` e `requestId` |

`type`: `deposit` ou `withdraw`. `amount`: inteiro entre 1 e 10000.
`requestId`: identificador único gerado pelo cliente. Repetir a mesma operação
com o mesmo identificador não movimenta o saldo duas vezes. O servidor usa
transação SQLite para atualizar o saldo de forma consistente.
As operações pertencem à conta autenticada. O saldo inicial é zero.
O extrato contém data, tipo, quantidade, identificador e saldo posterior.

Não são endpoints financeiros. Não há dinheiro, conversão, PIX, cartões,
prêmios ou comunicação com bancos. A carteira não financia palpites.

## Modo de abertura direta

Quando `location.protocol` é `file:`, `assets/demo-api.js` emula as rotas no
navegador e `assets/games-demo.js` fornece os jogos sem requisição de arquivo.
Não há servidor nem chamadas a provedores externos neste modo. O estado fica
em localStorage, e a sessão de demonstração em sessionStorage. Não é um
mecanismo de autenticação para uso público. Dados de teste são recomendados.
Contas offline e contas do SQLite são independentes.
