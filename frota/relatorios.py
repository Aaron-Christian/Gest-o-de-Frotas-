"""Regras do relatório de manutenções (tela 10).

O período filtra pela DATA DE ABERTURA da manutenção (decisão do projeto, pois o PDF
não fixa qual data usar). Tudo aqui é usado pela tela e pela exportação CSV, para que
os dois mostrem exatamente os mesmos filtros e as mesmas colunas.
"""

import csv

from .models import Manutencao

# Excel em português usa ";" como separador de colunas (a vírgula é o separador decimal).
DELIMITADOR_CSV = ";"

# Colunas do relatório, na ordem em que aparecem: (chave, título).
COLUNAS_RELATORIO = [
    ("veiculo", "Veículo / placa"),
    ("tipo", "Tipo"),
    ("abertura", "Abertura"),
    ("conclusao", "Conclusão"),
    ("status", "Status"),
    ("custo", "Custo"),
]


def filtrar_manutencoes_relatorio(data_inicial=None, data_final=None, status=""):
    """Devolve as manutenções do relatório, da abertura mais recente para a mais antiga.

    - data_inicial / data_final: limites (inclusive) da data de abertura; podem ser None.
    - status: "ABERTA", "CONCLUIDA" ou vazio para todos.
    """
    manutencoes = Manutencao.objects.select_related("veiculo")

    if data_inicial:
        manutencoes = manutencoes.filter(data_abertura__gte=data_inicial)
    if data_final:
        manutencoes = manutencoes.filter(data_abertura__lte=data_final)
    if status in Manutencao.Status.values:
        manutencoes = manutencoes.filter(status=status)

    return manutencoes


def linhas_do_relatorio(manutencoes):
    """Transforma as manutenções em uma lista de dicionários, uma por linha do relatório."""
    return [
        {
            "veiculo": f"{m.veiculo.placa} - {m.veiculo.marca} {m.veiculo.modelo}",
            "tipo": m.get_tipo_display(),
            "abertura": m.data_abertura,
            "conclusao": m.data_conclusao,
            "status": m.get_status_display(),
            "custo": m.custo,
        }
        for m in manutencoes
    ]


def formatar_valor_csv(chave, valor):
    """Formata um valor da linha para o CSV: datas dd/mm/aaaa, custo com vírgula, vazio se faltar."""
    if valor is None or valor == "":
        return ""
    if chave in ("abertura", "conclusao"):
        return valor.strftime("%d/%m/%Y")
    if chave == "custo":
        return f"{valor:.2f}".replace(".", ",")
    return str(valor)


def escrever_csv_relatorio(arquivo, linhas):
    """Escreve o cabeçalho e as linhas do relatório em `arquivo` usando o módulo csv."""
    escritor = csv.writer(arquivo, delimiter=DELIMITADOR_CSV)
    escritor.writerow([titulo for _, titulo in COLUNAS_RELATORIO])
    for linha in linhas:
        escritor.writerow(
            [formatar_valor_csv(chave, linha[chave]) for chave, _ in COLUNAS_RELATORIO]
        )