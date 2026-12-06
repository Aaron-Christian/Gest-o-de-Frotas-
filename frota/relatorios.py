"""Regras do relatório de manutenções (tela 10).

O período filtra pela DATA DE ABERTURA da manutenção (decisão do projeto, pois o PDF
não fixa qual data usar). Tudo aqui é reaproveitado pela exportação CSV do próximo dia,
para que a tela e o arquivo mostrem exatamente os mesmos filtros e as mesmas colunas.
"""

from .models import Manutencao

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