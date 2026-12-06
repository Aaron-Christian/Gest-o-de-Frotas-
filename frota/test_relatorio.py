from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Manutencao, Veiculo
from .relatorios import COLUNAS_RELATORIO, filtrar_manutencoes_relatorio, linhas_do_relatorio
from .tests import UsuarioLogadoTestCase


class RelatorioAcessoTests(TestCase):
    def test_relatorio_exige_login(self):
        url = reverse("relatorio_manutencoes")

        resposta = self.client.get(url)

        self.assertRedirects(resposta, f"{reverse('login')}?next={url}")


class RelatorioBaseTestCase(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.uno = Veiculo.objects.create(placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020)
        self.onix = Veiculo.objects.create(
            placa="XYZ9K88", marca="Chevrolet", modelo="Onix", ano=2022
        )
        # Preventiva aberta em 01/12 (ainda aberta).
        self.m_aberta = Manutencao.objects.create(
            veiculo=self.uno,
            tipo=Manutencao.Tipo.PREVENTIVA,
            descricao="Revisão dos 10 mil km",
            data_abertura="2026-12-01",
        )
        # Corretiva aberta em 10/12 e concluída em 12/12 com custo.
        self.m_concluida = Manutencao.objects.create(
            veiculo=self.onix,
            tipo=Manutencao.Tipo.CORRETIVA,
            descricao="Troca de pastilhas",
            data_abertura="2026-12-10",
            status=Manutencao.Status.CONCLUIDA,
            data_conclusao="2026-12-12",
            custo=Decimal("1234.50"),
        )
        # Preventiva concluída em 20/12 sem custo informado.
        self.m_sem_custo = Manutencao.objects.create(
            veiculo=self.uno,
            tipo=Manutencao.Tipo.PREVENTIVA,
            descricao="Alinhamento",
            data_abertura="2026-12-20",
            status=Manutencao.Status.CONCLUIDA,
            data_conclusao="2026-12-21",
        )


class FiltrarManutencoesRelatorioTests(RelatorioBaseTestCase):
    """A função reutilizável que a tela e a exportação CSV vão compartilhar."""

    def test_sem_filtros_traz_tudo_da_mais_recente_para_a_mais_antiga(self):
        resultado = list(filtrar_manutencoes_relatorio())

        self.assertEqual(resultado, [self.m_sem_custo, self.m_concluida, self.m_aberta])

    def test_periodo_filtra_pela_data_de_abertura_inclusive(self):
        resultado = list(filtrar_manutencoes_relatorio("2026-12-01", "2026-12-10"))

        self.assertEqual(resultado, [self.m_concluida, self.m_aberta])

    def test_so_data_inicial_ou_so_data_final(self):
        a_partir = list(filtrar_manutencoes_relatorio(data_inicial="2026-12-10"))
        ate = list(filtrar_manutencoes_relatorio(data_final="2026-12-09"))

        self.assertEqual(a_partir, [self.m_sem_custo, self.m_concluida])
        self.assertEqual(ate, [self.m_aberta])

    def test_a_data_de_conclusao_nao_define_o_periodo(self):
        """Aberta em 10/12 e concluída em 12/12: fora de um período que só cobre 11 a 15/12."""
        resultado = list(filtrar_manutencoes_relatorio("2026-12-11", "2026-12-15"))

        self.assertEqual(resultado, [])

    def test_filtra_por_status(self):
        abertas = list(filtrar_manutencoes_relatorio(status="ABERTA"))
        concluidas = list(filtrar_manutencoes_relatorio(status="CONCLUIDA"))

        self.assertEqual(abertas, [self.m_aberta])
        self.assertEqual(concluidas, [self.m_sem_custo, self.m_concluida])

    def test_periodo_e_status_juntos(self):
        resultado = list(filtrar_manutencoes_relatorio("2026-12-05", "2026-12-31", "CONCLUIDA"))

        self.assertEqual(resultado, [self.m_sem_custo, self.m_concluida])
        self.assertEqual(
            list(filtrar_manutencoes_relatorio("2026-12-05", "2026-12-15", "CONCLUIDA")),
            [self.m_concluida],
        )

    def test_status_desconhecido_e_ignorado(self):
        self.assertEqual(len(filtrar_manutencoes_relatorio(status="QUALQUER")), 3)

    def test_linhas_trazem_as_colunas_do_pdf(self):
        chaves = [chave for chave, _ in COLUNAS_RELATORIO]
        self.assertEqual(
            [titulo for _, titulo in COLUNAS_RELATORIO],
            ["Veículo / placa", "Tipo", "Abertura", "Conclusão", "Status", "Custo"],
        )

        linhas = linhas_do_relatorio(filtrar_manutencoes_relatorio(status="CONCLUIDA"))

        self.assertEqual(list(linhas[1].keys()), chaves)
        self.assertEqual(linhas[1]["veiculo"], "XYZ9K88 - Chevrolet Onix")
        self.assertEqual(linhas[1]["tipo"], "Corretiva")
        self.assertEqual(str(linhas[1]["abertura"]), "2026-12-10")
        self.assertEqual(str(linhas[1]["conclusao"]), "2026-12-12")
        self.assertEqual(linhas[1]["status"], "Concluída")
        self.assertEqual(linhas[1]["custo"], Decimal("1234.50"))
        self.assertIsNone(linhas[0]["custo"])


class RelatorioTelaTests(RelatorioBaseTestCase):
    def test_tela_abre_com_todas_as_manutencoes_e_colunas(self):
        resposta = self.client.get(reverse("relatorio_manutencoes"))

        self.assertEqual(resposta.status_code, 200)
        for titulo in ["Veículo / placa", "Tipo", "Abertura", "Conclusão", "Status", "Custo"]:
            self.assertContains(resposta, f"<th>{titulo}</th>", html=True)
        self.assertContains(resposta, "ABC1D23 - Fiat Uno")
        self.assertContains(resposta, "XYZ9K88 - Chevrolet Onix")
        self.assertContains(resposta, "R$ 1.234,50")
        self.assertContains(resposta, "12/12/2026")
        self.assertContains(resposta, "<strong>3</strong> manutenções encontradas")
        self.assertContains(resposta, "data de abertura")

    def test_filtro_de_periodo_pela_tela(self):
        resposta = self.client.get(
            reverse("relatorio_manutencoes"),
            {"data_inicial": "2026-12-05", "data_final": "2026-12-15", "status": ""},
        )

        self.assertContains(resposta, "XYZ9K88 - Chevrolet Onix")
        self.assertNotContains(resposta, "ABC1D23 - Fiat Uno")
        self.assertContains(resposta, "<strong>1</strong> manutenção encontrada")
        # Os valores escolhidos continuam preenchidos nos campos.
        self.assertContains(resposta, 'value="2026-12-05"')
        self.assertContains(resposta, 'value="2026-12-15"')

    def test_filtro_de_status_pela_tela(self):
        resposta = self.client.get(reverse("relatorio_manutencoes"), {"status": "ABERTA"})

        self.assertContains(resposta, "ABC1D23 - Fiat Uno")
        self.assertNotContains(resposta, "XYZ9K88 - Chevrolet Onix")
        self.assertContains(resposta, "badge badge-em_manutencao")

    def test_data_final_antes_da_inicial_mostra_mensagem_amigavel(self):
        resposta = self.client.get(
            reverse("relatorio_manutencoes"),
            {"data_inicial": "2026-12-20", "data_final": "2026-12-01"},
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "A data final não pode ser anterior à data inicial.")
        self.assertContains(resposta, "Corrija os filtros antes de gerar o relatório.")
        self.assertNotContains(resposta, "ABC1D23 - Fiat Uno")
        self.assertContains(resposta, "Ajuste os filtros acima para gerar o relatório.")
        self.assertNotContains(resposta, "Nenhuma manutenção encontrada")

    def test_data_invalida_nao_quebra_a_pagina(self):
        resposta = self.client.get(reverse("relatorio_manutencoes"), {"data_inicial": "32/13/2026"})

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Corrija os filtros antes de gerar o relatório.")

    def test_status_invalido_e_recusado(self):
        resposta = self.client.get(reverse("relatorio_manutencoes"), {"status": "XPTO"})

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Corrija os filtros antes de gerar o relatório.")

    def test_sem_resultados_mostra_aviso(self):
        resposta = self.client.get(
            reverse("relatorio_manutencoes"),
            {"data_inicial": "2027-01-01", "data_final": "2027-01-31"},
        )

        self.assertContains(resposta, "Nenhuma manutenção encontrada para os filtros informados.")

    def test_querystring_dos_filtros_fica_disponivel_para_a_exportacao(self):
        resposta = self.client.get(
            reverse("relatorio_manutencoes"),
            {"data_inicial": "2026-12-01", "status": "ABERTA"},
        )

        self.assertEqual(
            resposta.context["querystring"], "data_inicial=2026-12-01&status=ABERTA"
        )

    def test_link_do_relatorio_no_menu(self):
        resposta = self.client.get(reverse("inicio"))

        self.assertContains(resposta, f'href="{reverse("relatorio_manutencoes")}"')