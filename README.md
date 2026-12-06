# Gestão de Frotas

Sistema web de gestão de frotas corporativas feito com **Python e Django** (Django Templates, sem API REST).
Permite cadastrar veículos e motoristas, controlar vínculos, registrar manutenções preventivas e corretivas,
consultar indicadores no painel e exportar um relatório de manutenções em CSV.

## O que o sistema faz

| Tela | Endereço | Função |
|---|---|---|
| 01 Login | `/login/` | Entrada por usuário e senha (sessão); saída por botão (POST) |
| 02 Painel inicial | `/` | Seis indicadores: veículos (total, ativos, em manutenção), motoristas ativos, manutenções abertas e custo das concluídas |
| 03 Listagem de veículos | `/veiculos/` | Busca por placa/marca/modelo e filtro por status |
| 04 Cadastro/edição de veículos | `/veiculos/novo/` | Cadastro, edição e inativação sem apagar o histórico |
| 05 Listagem de motoristas | `/motoristas/` | Busca por nome/CPF/matrícula e filtro por status |
| 06 Cadastro/edição de motoristas | `/motoristas/novo/` | Cadastro, edição e inativação |
| 07 Vínculos | `/vinculos/` | Vincular, desvincular e histórico |
| 08 Manutenções | `/manutencoes/` | Listagem, filtros e abertura de manutenção |
| 09 Conclusão de manutenção | `/manutencoes/<id>/concluir/` | Data de conclusão e custo |
| 10 Relatório de manutenções | `/relatorio/` | Filtros por período e status; exportação em `/relatorio/exportar/` |

O cadastro também pode ser feito pelo **Django Admin** (`/admin/`), configurado para as quatro entidades.

## Requisitos

- Python 3.12 ou mais novo (desenvolvido com Python 3.14)
- Git
- Nenhum banco extra: usa **SQLite** (arquivo `db.sqlite3`, criado na primeira migration)

## Instalação

```powershell
# Windows (PowerShell)
git clone https://github.com/Aaron-Christian/Gest-o-de-Frotas-.git
cd Gest-o-de-Frotas-
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# Linux / macOS
git clone https://github.com/Aaron-Christian/Gest-o-de-Frotas-.git
cd Gest-o-de-Frotas-
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuração

Esta versão usa as configurações padrão de `config/settings.py` e **não lê variáveis de ambiente**;
por isso não há arquivo `.env.example` (ele só é necessário quando existem variáveis de ambiente).

## Banco de dados e usuário

```bash
python manage.py migrate
python manage.py createsuperuser
```

O `createsuperuser` pede usuário e senha (à sua escolha). Esse usuário entra no sistema pela tela de login
e também no Django Admin.

## Dados de exemplo

```bash
python manage.py carregar_exemplos
```

Cria 6 veículos, 9 motoristas, 9 vínculos (ativos e encerrados) e 12 manutenções (preventivas e corretivas,
abertas e concluídas), todos coerentes com as regras do sistema. Pode ser executado mais de uma vez sem duplicar.

## Executar

```bash
python manage.py runserver
```

Abra <http://127.0.0.1:8000/> e entre com o usuário criado. Sem login, todas as páginas internas
redirecionam para a tela de login.

## Testes

```bash
python manage.py test
```

Os testes cobrem os cenários T01 a T10 do desafio:

| Teste | Cenário | Arquivo |
|---|---|---|
| T01 | Impedir placa duplicada | `frota/tests.py` |
| T02 | Impedir CPF duplicado | `frota/tests.py` |
| T03 | Impedir matrícula duplicada | `frota/tests.py` |
| T04 | Impedir dois vínculos ativos para o mesmo motorista | `frota/tests.py` |
| T05 | Impedir mais de três motoristas ativos por veículo | `frota/tests.py` |
| T06 | Impedir vínculo com veículo em manutenção | `frota/tests.py` e `frota/test_ciclo_manutencoes.py` |
| T07 | Atualizar status ao abrir manutenção | `frota/test_manutencoes.py` |
| T08 | Atualizar status ao concluir manutenção | `frota/test_manutencoes.py` e `frota/test_ciclo_manutencoes.py` |
| T09 | Negar acesso anônimo às páginas protegidas | `frota/test_integracao.py` (todas as rotas) |
| T10 | Validar a geração do relatório CSV | `frota/test_exportacao.py` |

## Estrutura do projeto

```
config/               configurações do projeto Django (settings, urls)
frota/                aplicação: models, forms, views, urls, regras do relatório e testes
  management/commands/carregar_exemplos.py   carga dos dados de exemplo
  relatorios.py       filtros e colunas do relatório, usados pela tela e pelo CSV
frontend/templates/   páginas HTML (herdam de base.html)
frontend/static/css/  estilos (style.css)
docs/evidencias/      prints das telas
```

## Decisões de projeto

- **Ano do veículo:** o campo `ano` guarda o ano do modelo.
- **Status do veículo:** "Em manutenção" só é definido pelo fluxo de manutenção (abrir/concluir); a edição do
  veículo não permite escolher esse status.
- **Inativar sem apagar:** motoristas e veículos são inativados, nunca excluídos. Não é possível inativar (pelo
  botão ou pela edição) enquanto houver vínculo ativo, e não se abre manutenção em veículo inativo.
- **Vínculos:** situação Ativo ou Encerrado; o histórico é preservado. Máximo de 1 vínculo ativo por motorista e
  3 por veículo; não vincula veículo em manutenção ou inativo, nem motorista inativo.
- **Manutenções:** um veículo pode ter mais de uma manutenção aberta; ele só volta a Ativo ao concluir a última
  (e se não tiver sido inativado). Uma manutenção não é concluída duas vezes, a data de conclusão não antecede a
  abertura e o custo não é negativo. As regras também valem no banco (`CheckConstraint`).
- **Relatório:** o período filtra pela **data de abertura** da manutenção (o PDF não fixa a data). O CSV usa os
  mesmos filtros e colunas da tela, separador `;`, UTF-8 com BOM (acentos corretos no Excel em português),
  datas `dd/mm/aaaa` e custo com vírgula.
- **Dados padronizados:** CPF no formato `000.000.000-00` e matrícula em maiúsculas.
- **Segurança:** `LoginRequiredMiddleware` protege todas as páginas; formulários usam CSRF e validação no servidor;
  ações que alteram dados (inativar, desvincular, sair) aceitam apenas POST.

## Git

Cada funcionalidade foi desenvolvida em uma branch própria (`feat/...`, `fix/...`, `test/...`, `chore/...`,
`docs/...`) com commits no padrão Conventional Commits; a `main` recebe as entregas por semana.

## Evidências visuais

Os prints das telas ficam em [`docs/evidencias/`](docs/evidencias/LEIAME.md).