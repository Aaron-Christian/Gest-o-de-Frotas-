# Evidências visuais

Prints das principais telas do sistema, rodando localmente com os dados de exemplo
(`python manage.py carregar_exemplos`). Nenhum print mostra senha ou dados sensíveis.

| Arquivo | O que mostra |
|---|---|
| `01-login.png` | Tela de login |
| `02-painel.png` | Painel inicial com os indicadores da frota e de manutenção |
| `03-veiculos.png` | Listagem de veículos com busca, filtro por status e ações |
| `04-motoristas.png` | Listagem de motoristas com busca, filtro por status e ações |
| `05-manutencao.png` | Manutenções e histórico, com abertura e conclusão |
| `06-vinculos.png` | Vínculos ativos e encerrados, preservando o histórico |
| `07-relatorio.png` | Relatório de manutenções com filtros e botão Exportar CSV |

Os testes automatizados podem ser conferidos rodando `python manage.py test`.