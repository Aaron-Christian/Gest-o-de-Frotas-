from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from .models import Manutencao, Motorista, Veiculo, Vinculo


class CarregarExemplosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("carregar_exemplos", stdout=StringIO())

    def test_quantidades_minimas_do_pdf(self):
        self.assertGreaterEqual(Veiculo.objects.count(), 5)
        self.assertGreaterEqual(Motorista.objects.count(), 8)
        self.assertGreaterEqual(Manutencao.objects.count(), 10)

    def test_cobre_os_cenarios_da_demonstracao(self):
        self.assertEqual(set(Veiculo.objects.values_list("status", flat=True)),
                         {"ATIVO", "EM_MANUTENCAO", "INATIVO"})
        for tipo in (Manutencao.Tipo.PREVENTIVA, Manutencao.Tipo.CORRETIVA):
            for status in (Manutencao.Status.ABERTA, Manutencao.Status.CONCLUIDA):
                self.assertTrue(Manutencao.objects.filter(tipo=tipo, status=status).exists())
        self.assertTrue(Vinculo.objects.filter(situacao=Vinculo.Situacao.ENCERRADO).exists())
        self.assertTrue(Motorista.objects.filter(status=Motorista.Status.INATIVO).exists())

    def test_executar_de_novo_nao_duplica(self):
        antes = (Veiculo.objects.count(), Motorista.objects.count(),
                 Vinculo.objects.count(), Manutencao.objects.count())

        call_command("carregar_exemplos", stdout=StringIO())

        depois = (Veiculo.objects.count(), Motorista.objects.count(),
                  Vinculo.objects.count(), Manutencao.objects.count())
        self.assertEqual(antes, depois)

    def test_dados_respeitam_as_regras_do_sistema(self):
        for objeto in [*Veiculo.objects.all(), *Motorista.objects.all(),
                       *Vinculo.objects.all(), *Manutencao.objects.all()]:
            objeto.full_clean()

        for veiculo in Veiculo.objects.all():
            abertas = veiculo.manutencoes.filter(status=Manutencao.Status.ABERTA).exists()
            ativos = veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count()
            with self.subTest(veiculo=veiculo.placa):
                if veiculo.status == Veiculo.Status.EM_MANUTENCAO:
                    self.assertTrue(abertas)
                elif veiculo.status == Veiculo.Status.ATIVO:
                    self.assertFalse(abertas)
                else:
                    self.assertFalse(abertas)
                    self.assertEqual(ativos, 0)
                self.assertLessEqual(ativos, 3)

        for motorista in Motorista.objects.all():
            ativos = motorista.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count()
            with self.subTest(motorista=motorista.matricula):
                self.assertLessEqual(ativos, 1)
                if motorista.status == Motorista.Status.INATIVO:
                    self.assertEqual(ativos, 0)

        for vinculo in Vinculo.objects.all():
            self.assertEqual(
                vinculo.situacao == Vinculo.Situacao.ENCERRADO, vinculo.data_termino is not None
            )

        for manutencao in Manutencao.objects.all():
            self.assertEqual(
                manutencao.status == Manutencao.Status.CONCLUIDA,
                manutencao.data_conclusao is not None,
            )