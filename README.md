# PrazoCerto

**Controle de vencimentos de documentos para pequenas e médias empresas.**
ASO, treinamentos de NR, CNH, alvará, AVCB, licença sanitária, certificado digital: cadastre uma vez e receba o aviso por e-mail antes do prazo.

![Python](https://img.shields.io/badge/Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
[![CI](https://github.com/viniciusciriaco/prazo-certo/actions/workflows/ci.yml/badge.svg)](https://github.com/viniciusciriaco/prazo-certo/actions/workflows/ci.yml)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-blue?style=flat-square)

![Painel do PrazoCerto](docs/screenshots/painel.png)

<sub>Todas as imagens usam a empresa de demonstração, com dados fictícios.</sub>

## O problema

Em empresas pequenas, o controle desses prazos costuma ser uma planilha que ninguém abre. Quando um documento vence sem ninguém perceber, o custo é real:
- multa trabalhista por ASO ou treinamento de NR vencido;
- colaborador impedido de trabalhar (NR-35, NR-10);
- interdição por alvará ou AVCB vencido;
- emissão de nota fiscal travada porque o certificado digital expirou.

## O que o sistema faz

| | |
|---|---|
| **Painel** | Quantos documentos estão vencidos, vencendo e em dia, quais exigem atenção agora, situação por tipo e colaboradores irregulares. |
| **Documentos** | Cadastro com anexo (PDF/PNG/JPG), filtros por situação, categoria, tipo e colaborador, busca e **renovação com histórico** (o documento antigo vai para o histórico, não é apagado). |
| **Validade automática** | Informe só a data de emissão: a validade é calculada pela regra do tipo (ex.: NR-35 = 24 meses). |
| **Colaboradores** | Cadastro manual ou **importação de CSV** (`nome; cargo; setor; email`, aceita `;` ou `,`, UTF-8 ou ANSI). |
| **Tipos de documento** | 11 tipos comuns já vêm cadastrados (ASO, NR-10/11/33/35, CNH, alvará, AVCB, licença sanitária, certificado A1, PGR). Tudo é editável. |
| **Alertas por e-mail** | Um resumo diário por empresa nos marcos configurados (padrão: 30, 15, 7 dias e no vencimento). Cada documento é avisado **uma vez por marco**, sem spam. |
| **Relatório Excel** | Exporta a situação filtrada, com cores, para auditoria ou fiscalização. |
| **Multiempresa** | Cada conta é uma empresa isolada, com usuários de perfil *administrador* ou *membro*. |

## Telas

| Documentos com filtros | Renovação com histórico |
|---|---|
| ![Lista de documentos](docs/screenshots/documentos.png) | ![Registrar renovação](docs/screenshots/renovacao.png) |
| **Alertas por e-mail** | **Colaboradores** |
| ![Alertas](docs/screenshots/alertas.png) | ![Colaboradores](docs/screenshots/colaboradores.png) |

<p align="center"><img src="docs/screenshots/celular.png" alt="Painel no celular" width="260"></p>

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (SQLite por padrão, pronto para PostgreSQL), APScheduler, JWT + bcrypt, openpyxl.
- **Frontend:** React 18, TypeScript, Vite, React Router, com CSS próprio e sem biblioteca de componentes.
- **Testes:** pytest com 42 testes de regras de data, API, isolamento entre empresas, upload, alertas, Excel e segurança.

```
backend/
  app/
    domain.py      regras puras: soma de meses, situação, qual marco de alerta disparar
    alerts.py      rotina diária de e-mail (SMTP ou modo simulação)
    models.py      Organization, User, Employee, DocumentType, Document, AlertLog
    routers/       auth, employees, doc_types, documents, dashboard (+Excel), alerts
  scripts/demo_data.py   empresa fictícia para demonstração
  tests/
frontend/src/
  pages/           Painel, Documentos, Colaboradores, Tipos, Alertas, Configurações, Login
```

## Como rodar (Windows)

1. **Uma vez:** dê dois cliques em `instalar.bat`. Ele precisa de Python 3.11+ e Node.js 18+; se faltar algum, mostra o comando `winget` para instalar. O script também pergunta se você quer criar uma empresa de demonstração.
2. **Sempre:** dê dois cliques em `iniciar.bat`. O navegador abre em http://127.0.0.1:8000.

Login da demonstração: `demo@example.com` / `demo12345` (dados fictícios).

### Desenvolvimento

```powershell
# backend (porta 8000)
cd backend
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload

# frontend com recarga automática (porta 5173, faz proxy de /api para o backend)
cd frontend
npm install
npm run dev
```

Testes: `cd backend; .venv\Scripts\python -m pytest`. A documentação interativa da API fica em http://127.0.0.1:8000/docs.

## E-mail

Sem configuração, os alertas rodam em **modo simulação**: cada e-mail é gravado como `.eml` em `data/outbox/` (abre no Outlook) e a tela Alertas avisa isso. Para enviar de verdade, copie `.env.example` para `.env` e preencha `PRAZO_SMTP_*`. No Gmail, use uma senha de app.

A rotina roda todo dia às 7h (`PRAZO_ALERT_HOUR`) e também **ao iniciar o servidor**. Se o PC estava desligado no horário, os avisos não se perdem, e o registro em `AlertLog` impede que saiam duplicados.

## Decisões de projeto

- **Um aviso por marco.** Se um documento é cadastrado faltando 5 dias, os marcos de 30, 15 e 7 dias já passaram. O sistema envia **um** aviso (o mais urgente) e registra os três, para não mandar três e-mails de uma vez.
- **Falha de envio não marca como enviado.** Se o SMTP falhar ou não houver destinatário, o aviso é tentado de novo na próxima execução.
- **Mudou a validade, recomeçam os avisos.** Editar a data de validade apaga o registro de alertas daquele documento.
- **Anexos verificados pelo conteúdo**, não só pela extensão: um `.exe` renomeado para `.pdf` é recusado.
- **Isolamento entre empresas** é testado: uma empresa não lê, edita, baixa nem usa os tipos de documento de outra.
- **Validades sugeridas são pontos de partida.** A periodicidade do ASO depende do PCMSO, e a do AVCB e do alvará depende do estado ou município. O sistema deixa isso claro e tudo é editável.

## Segurança

O sistema guarda dados pessoais de colaboradores e, no caso do ASO, **dados de saúde**, que a LGPD trata como dado sensível (art. 11). Por isso ele traz estas proteções, todas cobertas por testes automatizados (`tests/test_security.py`):

| Ameaça | Proteção |
|---|---|
| Roubo de sessão por script malicioso (XSS) | Token num cookie `httpOnly` + `SameSite=Strict` que o JavaScript não consegue ler. CSP restritiva (`script-src 'self'`), e o React escapa todo texto exibido. |
| Ação forjada por outro site (CSRF) | Cookie `SameSite=Strict` e cabeçalho `X-Requested-With` obrigatório em toda requisição que altera dados. |
| Força bruta / *password spraying* | Bloqueio após 5 senhas erradas por conta e 20 por IP em 15 min, e 5 cadastros por IP por hora. |
| Descobrir quais e-mails têm conta | Mesma mensagem e mesmo tempo de resposta (bcrypt "falso") para e-mail inexistente e senha errada. |
| Senha vazada / dispositivo perdido | Senhas com bcrypt. Trocar a senha ou usar "Sair de todos os dispositivos" invalida todos os tokens emitidos. |
| Acesso a dados de outra empresa | Toda consulta é filtrada pela empresa do usuário, com teste de isolamento para leitura, edição, exclusão e download. |
| Membro mal-intencionado | Excluir registros, mudar regras de validade, configurar alertas e criar usuários exige perfil administrador. |
| Arquivo malicioso disfarçado | Aceita só PDF, PNG e JPG, conferidos pela assinatura do conteúdo. O nome é trocado por um UUID e o download sai sempre como anexo, com `nosniff`. |
| Upload gigante (negação de serviço) | Corpo da requisição limitado a 11 MB antes de processar, e leitura em blocos com limite. |
| Injeção de fórmula no Excel | Textos que começam com `= + - @` são gravados como texto puro na planilha exportada. |
| Injeção de HTML no e-mail | Nomes e campos escapados no corpo HTML do alerta. |
| Clickjacking | `X-Frame-Options: DENY` e `frame-ancestors 'none'`. |
| Cadastro de estranhos | Por padrão, o cadastro de empresas fecha depois da primeira. Novos acessos são criados pelo administrador. |
| Exposição na rede | `iniciar.bat` escuta só em `127.0.0.1`, acessível apenas no próprio computador. |
| Dependências vulneráveis | `pip-audit` e `npm audit` sem vulnerabilidades conhecidas na data da revisão (28/11/2026). |

**Se for colocar na internet ou na rede da empresa:** use HTTPS (proxy reverso como Caddy ou Nginx) e defina `PRAZO_COOKIE_SECURE=1`. Ative a criptografia de disco (BitLocker) no servidor, porque os anexos de ASO são dados de saúde. Faça backup da pasta `data/`, mas **nunca** a coloque no Git: ela guarda o banco, os anexos e a chave secreta `secret.key`.

Para auditar as dependências de novo: `cd backend; .venv\Scripts\python -m pip_audit` e `cd frontend; npm audit`.

## Limitações conhecidas / próximos passos

- [ ] Lembrete recorrente para documentos que continuam vencidos (hoje o último aviso é no dia do vencimento).
- [ ] Recuperação de senha por e-mail (hoje o administrador redefine criando um novo acesso).
- [ ] Registro de auditoria (quem baixou ou excluiu cada documento).
- [ ] Os limitadores de tentativas ficam em memória (um processo só). Com vários servidores, mover para Redis.
- [ ] Para usar PostgreSQL, instale também `psycopg[binary]`. Migrações com Alembic ainda não foram configuradas (há uma migração mínima automática ao iniciar).
- [ ] Testes de interface automatizados (Playwright).

## Autor

**Vinicius Ciriaco**: [LinkedIn](https://www.linkedin.com/in/vinicius-ciriaco-ti/)

Licença [MIT](LICENSE).
