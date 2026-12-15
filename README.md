<h1 align="center">💰 Life Manager</h1>

<p align="center">
Sistema web para organizar a vida financeira: controle de gastos, receitas e metas de economia em um só lugar.
</p>

<p align="center">
<img src="https://img.shields.io/badge/status-em%20desenvolvimento-yellow?style=flat" alt="Status: em desenvolvimento">
<img src="https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white" alt="Python">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/SQLite-003B57?style=flat&logo=sqlite&logoColor=white" alt="SQLite">
<img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=flat&logo=javascript&logoColor=black" alt="JavaScript">
<img src="https://img.shields.io/badge/HTML5-E34F26?style=flat&logo=html5&logoColor=white" alt="HTML5">
<img src="https://img.shields.io/badge/CSS3-1572B6?style=flat&logo=css3&logoColor=white" alt="CSS3">
</p>

---

## 🎯 Sobre o projeto

O **Life Manager** nasceu como um script em Python no terminal, durante o curso de Análise e Desenvolvimento de Sistemas na UNICID. Agora ele evoluiu para uma aplicação **Full Stack**, com API, banco de dados, login e interface web.

## ✨ Funcionalidades

- 🔐 **Cadastro e login** de usuários: cada pessoa só vê os próprios dados
- 💸 Cadastro de **receitas e despesas**, com data, valor, descrição e categoria
- 🔁 Lançamentos **fixos** (salário, aluguel...) que se repetem todo mês automaticamente
- ✅ Controle de despesas **pagas e pendentes**, com contas fixas controladas **mês a mês**
- 📆 **Calendário** do mês com compromissos, contas a pagar, receitas e prazos de metas
- ⏰ **Prazos**: compromissos únicos, mensais ou anuais (aniversários), com lista de **atrasados** e **próximos 15 dias**
- 🎯 **Metas de vida**, mostrando quanto já foi guardado, quanto falta e **quanto guardar por mês** para bater o prazo
- 📊 **Painel** com saldo do mês, % da renda que sobrou e gastos por categoria
- ⚠️ **Alertas automáticos** (gastando mais do que ganha, categoria pesando demais, meta atrasada, conta vencendo, prazos atrasados...)
- 📅 Navegação **mês a mês**

## 🛠️ Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Front-end | HTML, CSS e JavaScript (sem framework) |
| Back-end | Python, API REST com **FastAPI** |
| Banco de dados | SQLite com SQLAlchemy |
| Autenticação | Token JWT, senhas com hash PBKDF2-SHA256 |
| Testes | pytest |

## ▶️ Como executar

```powershell
git clone https://github.com/SouKlay/life-manager.git
cd life-manager

# criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\Activate.ps1

# instalar dependências
pip install -r requirements.txt

# subir o servidor
uvicorn life_manager.main:app --reload
```

Abra **http://127.0.0.1:8000**: é o site do Life Manager. Crie sua conta, cadastre receitas,
despesas e metas, e navegue pelos meses com as setas ◀ ▶. Na aba **Calendário**, clique em um dia
para ver o que tem nele e adicionar compromissos ou prazos.

Para testar a API diretamente, use **http://127.0.0.1:8000/docs**.
Os dados ficam salvos em `life_manager.db` (SQLite).

## 🔐 Login

Todas as rotas (menos `/auth/register` e `/auth/login`) exigem login. Cada usuário só vê os próprios dados.

**Pelo navegador (/docs):**
1. `POST /auth/register` → crie sua conta (`name`, `email`, `password` com 8+ caracteres).
2. Clique no botão **Authorize** 🔒 no topo da página, digite seu e-mail em *username* e sua senha.
3. Pronto: as outras rotas já vão com o seu token.

**Por código / outro app:** faça `POST /auth/login` (formulário com `username` = e-mail e `password`),
pegue o `access_token` e envie em todas as requisições no cabeçalho
`Authorization: Bearer <token>`. O token vale 24 horas.

A chave que assina os tokens fica no arquivo `.secret_key` (criado sozinho na primeira execução, **não compartilhe**).
Em produção, defina a variável de ambiente `LIFE_MANAGER_SECRET`.

## 🔌 Rotas da API

| Área | Método e rota | O que faz |
|---|---|---|
| Conta | `POST /auth/register` | Cria conta |
| | `POST /auth/login` | Devolve o token de acesso |
| | `GET` / `DELETE /auth/me` | Dados do usuário / apaga a conta e todos os dados |
| Receitas | `POST /incomes` | Cadastra receita (`recurring: true` = repete todo mês, ex.: salário) |
| | `GET /incomes?year=2026&month=12` | Lista (filtro por mês inclui as recorrentes) |
| | `PATCH` / `DELETE /incomes/{id}` | Edita / apaga |
| Despesas | `POST /expenses` | Cadastra despesa (categoria, data, fixa/recorrente, paga) |
| | `GET /expenses?year=&month=&category=&paid=` | Lista com filtros |
| | `POST /expenses/{id}/pay?year=&month=` | Marca como paga (conta fixa: só naquele mês; `paid=false` desmarca) |
| | `GET /expenses/categories` | Categorias usadas |
| Metas | `POST /goals` | Cria meta (valor alvo, prazo, prioridade 1-3) |
| | `GET /goals` | Lista com progresso, quanto falta e **quanto guardar por mês** |
| | `POST /goals/{id}/contributions` | Guarda dinheiro na meta (valor negativo = retirada) |
| | `GET /goals/{id}` | Detalhes + histórico de aportes |
| Eventos | `POST /events` | Cria compromisso/prazo (data, hora, categoria, `recurrence`: `none`, `monthly` ou `yearly`) |
| | `GET /events?done=&category=` | Lista |
| | `PATCH` / `DELETE /events/{id}` | Edita / apaga |
| | `POST /events/{id}/done` | Marca como concluído (`done=false` desfaz) |
| Calendário | `GET /calendar?year=&month=` | Tudo do mês: eventos, contas, receitas e prazos de metas |
| | `GET /calendar/deadlines?days=30` | Prazos **atrasados** e os que vencem nos próximos dias |
| Resumo | `GET /summary?year=&month=` | Receitas, despesas, saldo, % de sobra, gastos por categoria e **alertas** |
| | `GET /history?months=6` | Receitas x despesas dos últimos meses |
| | `GET /dashboard` | Tudo de uma vez |

### Exemplo de alertas automáticos
- "Atenção: você está gastando R$ 200.00 a mais do que recebe."
- "'Moradia' consome 75% da sua renda."
- "Suas metas pedem R$ 900.00/mês, mas sobram R$ 500.00."
- "A meta 'Viagem' está atrasada no ritmo atual de aportes."
- "A conta 'Luz' (R$ 180.00) vence em 2 dias."
- "Você tem 3 prazo(s) atrasado(s)."

## 🗄️ Modelo de dados

- **User**: id, name, email, password_hash, created_at
- **Income** (receita): id, user_id, description, amount, category, date, recurring
- **Expense** (despesa): id, user_id, description, amount, category, date, recurring, paid
- **ExpensePayment** (pagamento de conta fixa): id, expense_id, year, month
- **Event** (compromisso/prazo): id, user_id, title, date, time, category, notes, recurrence, done
- **Goal** (meta): id, user_id, title, description, target_amount, deadline, priority, created_at
- **Contribution** (aporte em meta): id, goal_id, amount, date, note

## 🧪 Testes

```powershell
python -m pytest
```

## 🗺️ Roadmap

- [x] Protótipo em terminal: comparação entre saldo e meta (`prototipo/life_manager.py`)
- [x] Modelagem do banco de dados
- [x] API em Python com rotas de receitas, despesas, metas e resumo
- [x] Login e separação de dados por usuário
- [x] Interface web com cadastro e listagem de movimentações
- [x] Painel com saldo e gastos por categoria
- [x] Calendário e prazos
- [ ] Diagrama do banco (DER)
- [ ] Gráficos no painel
- [ ] Publicação online

## 🗂️ Estrutura

```
life-manager/
├── life_manager/
│   ├── main.py          # cria a API e registra as rotas
│   ├── auth.py          # senhas, token JWT e usuário logado
│   ├── database.py      # conexão SQLite
│   ├── models.py        # tabelas (User, Income, Expense, Goal, Contribution)
│   ├── schemas.py       # validação de entrada/saída
│   ├── services.py      # cálculos: resumo do mês, progresso das metas, alertas
│   ├── calendar_service.py  # calendário, recorrências e prazos
│   ├── routers/         # rotas HTTP
│   └── static/          # site (index.html, style.css, app.js)
├── tests/               # test_api.py, test_calendar.py
├── prototipo/
│   └── life_manager.py  # primeira versão, em terminal
└── requirements.txt
```

## 👤 Autor

**Kaique Silva** · Estudante de ADS na UNICID

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kaique-silva-5834963b1)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/SouKlay)
