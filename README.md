<h1 align="center">💰 Life Manager</h1>

<p align="center">
Sistema web para organizar a vida financeira: controle de gastos, receitas e metas de economia em um só lugar.
</p>

<p align="center">
<img src="https://img.shields.io/badge/status-em%20desenvolvimento-yellow?style=flat" alt="Status: em desenvolvimento">
<img src="https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white" alt="Python">
<img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=flat&logo=javascript&logoColor=black" alt="JavaScript">
<img src="https://img.shields.io/badge/HTML5-E34F26?style=flat&logo=html5&logoColor=white" alt="HTML5">
<img src="https://img.shields.io/badge/CSS3-1572B6?style=flat&logo=css3&logoColor=white" alt="CSS3">
</p>

---

## 🎯 Sobre o projeto

O **Life Manager** nasceu como um script em Python no terminal, durante o curso de Análise e Desenvolvimento de Sistemas na UNICID. A ideia é evoluir esse protótipo para uma aplicação **Full Stack** completa, com interface web, API e banco de dados.

## ✨ Funcionalidades planejadas

- 💸 Cadastro de **despesas e receitas**, com data, valor e descrição
- 🏷️ Organização por **categorias** (alimentação, transporte, lazer...)
- 🎯 **Metas de economia**, mostrando quanto já foi guardado e quanto falta
- 📊 **Painel** com saldo atual e gráfico de gastos por categoria
- 📅 Filtro de movimentações por mês

## 🛠️ Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Front-end | HTML, CSS e JavaScript |
| Back-end | Python (API REST com Flask) |
| Banco de dados | SQLite |

## 🗄️ Modelo de dados (inicial)

- **Usuario**: id, nome, email
- **Categoria**: id, nome, tipo (despesa ou receita)
- **Transacao**: id, usuario_id, categoria_id, descricao, valor, data
- **Meta**: id, usuario_id, nome, valor_alvo, valor_atual, prazo

## 🗺️ Roadmap

- [x] Protótipo em terminal: comparação entre saldo e meta (`prototipo/life_manager.py`)
- [ ] Modelagem do banco de dados (DER)
- [ ] API em Python com rotas de transações, categorias e metas
- [ ] Interface web com cadastro e listagem de movimentações
- [ ] Painel com saldo e gráfico por categoria
- [ ] Publicação online

## 🗂️ Estrutura

```
life-manager/
└── prototipo/
    └── life_manager.py   # primeira versão, em terminal
```

## ▶️ Como executar o protótipo

```bash
git clone https://github.com/SouKlay/life-manager.git
cd life-manager
python prototipo/life_manager.py
```

## 👤 Autor

**Kaique Silva** · Estudante de ADS na UNICID

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kaique-silva-5834963b1)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/SouKlay)
