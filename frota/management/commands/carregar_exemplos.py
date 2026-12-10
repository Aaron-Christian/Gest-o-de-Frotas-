"""Carrega dados fictícios para demonstrar o sistema.

Uso:  python manage.py carregar_exemplos

Cria 6 veículos, 9 motoristas, vínculos (ativos e encerrados) e 12 manutenções
(preventivas e corretivas, abertas e concluídas), todos coerentes com as regras:

- veículo com manutenção aberta está "Em manutenção"; o inativo não tem vínculo ativo;
- cada motorista tem no máximo um vínculo ativo e cada veículo no máximo três;
- motorista inativo não tem vínculo ativo e nenhum custo é negativo.

O comando pode ser executado mais de uma vez: o que já existe não é duplicado.
"""

from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from frota.models import Manutencao, Motorista, Veiculo, Vinculo

VEICULOS = [
    # placa, marca, modelo, ano, categoria, combustivel, status final
    ("ABC1D23", "Fiat", "Strada", 2023, "LEVE", "FLEX", "ATIVO"),
    ("BRA2E19", "Volkswagen", "Gol", 2021, "LEVE", "FLEX", "ATIVO"),
    ("FRT3F45", "Toyota", "Hilux", 2022, "UTILITARIO", "DIESEL", "EM_MANUTENCAO"),
    ("KLM4G56", "Chevrolet", "Onix", 2024, "LEVE", "FLEX", "ATIVO"),
    ("NOP5H67", "Renault", "Master", 2020, "UTILITARIO", "DIESEL", "EM_MANUTENCAO"),
    ("QRS6J78", "Honda", "CG 160", 2019, "MOTO", "GASOLINA", "INATIVO"),
]

MOTORISTAS = [
    # nome, cpf, matricula, categoria CNH, tipo de transporte, status
    ("Ana Beatriz Lima", "100.000.000-01", "M001", "B", "PESSOAS", "ATIVO"),
    ("Bruno Carvalho", "100.000.000-02", "M002", "B", "AMBOS", "ATIVO"),
    ("Carla Menezes", "100.000.000-03", "M003", "C", "MATERIAIS", "ATIVO"),
    ("Daniel Souza", "100.000.000-04", "M004", "D", "PESSOAS", "ATIVO"),
    ("Elisa Ferreira", "100.000.000-05", "M005", "B", "AMBOS", "ATIVO"),
    ("Felipe Andrade", "100.000.000-06", "M006", "C", "MATERIAIS", "ATIVO"),
    ("Gabriela Rocha", "100.000.000-07", "M007", "A", "PESSOAS", "ATIVO"),
    ("Henrique Duarte", "100.000.000-08", "M008", "B", "AMBOS", "ATIVO"),
    ("Isabela Nunes", "100.000.000-09", "M009", "B", "PESSOAS", "INATIVO"),
]

VINCULOS = [
    # matricula, placa, inicio, termino (None = ativo)
    ("M001", "ABC1D23", date(2026, 9, 1), None),
    ("M002", "ABC1D23", date(2026, 9, 15), None),
    ("M003", "BRA2E19", date(2026, 10, 1), None),
    ("M004", "FRT3F45", date(2026, 10, 5), None),
    ("M005", "KLM4G56", date(2026, 11, 3), None),
    ("M006", "NOP5H67", date(2026, 10, 20), None),
    ("M007", "QRS6J78", date(2026, 6, 1), date(2026, 11, 20)),
    ("M009", "BRA2E19", date(2026, 7, 1), date(2026, 9, 30)),
    ("M008", "KLM4G56", date(2026, 8, 1), date(2026, 10, 31)),
]

PREV, CORR = "PREVENTIVA", "CORRETIVA"

MANUTENCOES = [
    # placa, tipo, descricao, abertura, conclusao (None = aberta), custo
    ("ABC1D23", PREV, "Revisão dos 10 mil km", date(2026, 9, 10), date(2026, 9, 11), "480.00"),
    ("ABC1D23", CORR, "Troca da bomba d'água", date(2026, 10, 18), date(2026, 10, 20), "1250.50"),
    ("BRA2E19", PREV, "Troca de óleo e filtros", date(2026, 10, 2), date(2026, 10, 2), "320.00"),
    ("BRA2E19", PREV, "Alinhamento e balanceamento", date(2026, 11, 12), date(2026, 11, 12), "180.00"),
    ("FRT3F45", PREV, "Revisão dos 20 mil km", date(2026, 8, 25), date(2026, 8, 27), "1890.00"),
    ("FRT3F45", CORR, "Reparo no sistema elétrico", date(2026, 12, 1), None, None),
    ("KLM4G56", PREV, "Troca de pneus", date(2026, 11, 20), date(2026, 11, 21), "2100.00"),
    ("NOP5H67", CORR, "Substituição da embreagem", date(2026, 9, 5), date(2026, 9, 9), "3450.00"),
    ("NOP5H67", PREV, "Revisão geral", date(2026, 12, 3), None, "900.00"),
    ("QRS6J78", CORR, "Troca do kit de transmissão", date(2026, 10, 7), date(2026, 10, 8), "560.00"),
    ("QRS6J78", PREV, "Revisão e troca de óleo", date(2026, 7, 14), date(2026, 7, 14), "150.00"),
    ("FRT3F45", PREV, "Troca de pastilhas de freio", date(2026, 12, 4), None, None),
]


class Command(BaseCommand):
    help = "Carrega veículos, motoristas, vínculos e manutenções fictícios para demonstração."

    @transaction.atomic
    def handle(self, *args, **options):
        veiculos = self.criar_veiculos()
        motoristas = self.criar_motoristas()
        self.criar_vinculos(veiculos, motoristas)
        self.criar_manutencoes(veiculos)

        self.stdout.write(
            self.style.SUCCESS(
                "Exemplos prontos: "
                f"{Veiculo.objects.count()} veículos, {Motorista.objects.count()} motoristas, "
                f"{Vinculo.objects.count()} vínculos e {Manutencao.objects.count()} manutenções."
            )
        )

    def criar_veiculos(self):
        veiculos = {}
        for placa, marca, modelo, ano, categoria, combustivel, status in VEICULOS:
            veiculo, criado = Veiculo.objects.get_or_create(
                placa=placa,
                defaults={
                    "marca": marca,
                    "modelo": modelo,
                    "ano": ano,
                    "categoria": categoria,
                    "combustivel": combustivel,
                    "status": status,
                },
            )
            veiculos[placa] = veiculo
        return veiculos

    def criar_motoristas(self):
        motoristas = {}
        for nome, cpf, matricula, cnh, transporte, status in MOTORISTAS:
            motorista, _ = Motorista.objects.get_or_create(
                matricula=matricula,
                defaults={
                    "nome": nome,
                    "cpf": cpf,
                    "categoria_cnh": cnh,
                    "tipo_transporte": transporte,
                    "status": status,
                },
            )
            motoristas[matricula] = motorista
        return motoristas

    def criar_vinculos(self, veiculos, motoristas):
        for matricula, placa, inicio, termino in VINCULOS:
            motorista = motoristas[matricula]
            veiculo = veiculos[placa]
            situacao = Vinculo.Situacao.ENCERRADO if termino else Vinculo.Situacao.ATIVO

            if Vinculo.objects.filter(
                motorista=motorista, veiculo=veiculo, data_inicio=inicio
            ).exists():
                continue

            if situacao == Vinculo.Situacao.ATIVO:
                if motorista.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists():
                    continue
                if veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count() >= 3:
                    continue

            Vinculo.objects.create(
                motorista=motorista,
                veiculo=veiculo,
                data_inicio=inicio,
                data_termino=termino,
                situacao=situacao,
            )

    def criar_manutencoes(self, veiculos):
        for placa, tipo, descricao, abertura, conclusao, custo in MANUTENCOES:
            status = Manutencao.Status.CONCLUIDA if conclusao else Manutencao.Status.ABERTA
            Manutencao.objects.get_or_create(
                veiculo=veiculos[placa],
                tipo=tipo,
                descricao=descricao,
                data_abertura=abertura,
                defaults={
                    "status": status,
                    "data_conclusao": conclusao,
                    "custo": Decimal(custo) if custo else None,
                },
            )