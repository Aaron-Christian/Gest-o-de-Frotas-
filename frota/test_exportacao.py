import csv
import io
from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Manutencao, Veiculo
from .relatorios import formatar_valor_csv
from .tests import UsuarioLogadoTestCase

CABECALHO = ["Veículo / placa", "Tipo", "Abertura", "Conclusão", "Status", "Custo"]


class ExportacaoAcessoTests(TestCase):
    def test_exportacao_exige_login(self):
        url = reverse("relatorio_exportar_csv")

        resposta = self.client.get(url)

        self.assertRedirects(resposta, f"{reverse('login')}?next={url}")


class ExportacaoCsvTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        uno = Veiculo.objects.create(placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020)
        onix = Veiculo.objects.create(placa="XYZ9K88", marca="Chevrolet", modelo="Onix", ano=2022)
        Manutencao.objects.create(
            veiculo=uno,
            tipo=Manutencao.Tipo.PREVENTIVA,
            descricao="Revisão dos 10 mil km",
            data_abertura="2026-12-01",
        )
        Manutencao.objects.create(
            veiculo=onix,
            tipo=Manutencao.Tipo.CORRETIVA,
            descricao="Troca de pastilhas",
            data_abertura="2026-12-10",
            status=Manutencao.Status.CONCLUIDA,
            data_conclusao="2026-12-12",
            custo=Decimal("1234.50"),
        )

    def exportar(self, **filtros):
        return self.client.get(reverse("relatorio_exportar_csv"), filtros)

    def ler_csv(self, resposta):
        """Lê o CSV da resposta: tira o BOM e devolve (cabeçalho, linhas como dicionários)."""
        conteudo = resposta.content.decode("utf-8-sig")
        leitor = csv.DictReader(io.StringIO(conteudo), delimiter=";")
        return leitor.fieldnames, list(leitor)

    def test_t10_exportacao_csv_com_cabecalho_linhas_e_filtros(self):
        """T10: o CSV traz as colunas do relatório e respeita os filtros de período e status."""
        resposta = self.exportar(
            data_inicial="2026-12-05", data_final="2026-12-31", status="CONCLUIDA"
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "text/csv; charset=utf-8")
        self.assertTrue(resposta["Content-Disposition"].startswith("attachment; filename="))
        self.assertIn("relatorio_manutencoes_", resposta["Content-Disposition"])
        self.assertTrue(resposta["Content-Disposition"].endswith('.csv"'))

        cabecalho, linhas = self.ler_csv(resposta)
        self.assertEqual(cabecalho, CABECALHO)
        self.assertEqual(
            linhas,
            [
                {
                    "Veículo / placa": "XYZ9K88 - Chevrolet Onix",
                    "Tipo": "Corretiva",
                    "Abertura": "10/12/2026",
                    "Conclusão": "12/12/2026",
                    "Status": "Concluída",
                    "Custo": "1234,50",
                }
            ],
        )

    def test_t10_exportacao_sem_filtros_traz_tudo_e_campos_vazios(self):
        _, linhas = self.ler_csv(self.exportar())

        self.assertEqual(len(linhas), 2)
        aberta = linhas[1]
        self.assertEqual(aberta["Veículo / placa"], "ABC1D23 - Fiat Uno")
        self.assertEqual(aberta["Abertura"], "01/12/2026")
        self.assertEqual(aberta["Conclusão"], "")
        self.assertEqual(aberta["Status"], "Aberta")
        self.assertEqual(aberta["Custo"], "")

    def test_csv_igual_ao_relatorio_da_tela(self):
        filtros = {"status": "ABERTA"}
        tela = self.client.get(reverse("relatorio_manutencoes"), filtros)

        _, linhas = self.ler_csv(self.exportar(**filtros))

        self.assertEqual(len(linhas), len(tela.context["linhas"]))
        self.assertEqual(
            [linha["Veículo / placa"] for linha in linhas],
            [linha["veiculo"] for linha in tela.context["linhas"]],
        )

    def test_bom_utf8_uma_unica_vez_para_o_excel(self):
        conteudo = self.exportar().content

        self.assertTrue(conteudo.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(conteudo.count(b"\xef\xbb\xbf"), 1)
        self.assertIn("Veículo".encode("utf-8"), conteudo)

    def test_periodo_sem_resultados_traz_so_o_cabecalho(self):
        cabecalho, linhas = self.ler_csv(
            self.exportar(data_inicial="2027-01-01", data_final="2027-01-31")
        )

        self.assertEqual(cabecalho, CABECALHO)
        self.assertEqual(linhas, [])

    def test_filtros_invalidos_voltam_para_o_relatorio_com_erro(self):
        resposta = self.exportar(data_inicial="2026-12-20", data_final="2026-12-01")

        self.assertRedirects(
            resposta,
            f"{reverse('relatorio_manutencoes')}?data_inicial=2026-12-20&data_final=2026-12-01",
        )
        pagina = self.client.get(resposta["Location"])
        self.assertContains(pagina, "A data final não pode ser anterior à data inicial.")

    def test_botao_exportar_leva_os_filtros_atuais(self):
        resposta = self.client.get(
            reverse("relatorio_manutencoes"), {"data_inicial": "2026-12-01", "status": "ABERTA"}
        )

        self.assertContains(
            resposta,
            f'href="{reverse("relatorio_exportar_csv")}?data_inicial=2026-12-01&amp;status=ABERTA"',
        )

    def test_formatacao_dos_valores(self):
        self.assertEqual(formatar_valor_csv("abertura", date(2026, 1, 5)), "05/01/2026")
        self.assertEqual(formatar_valor_csv("custo", Decimal("80")), "80,00")
        self.assertEqual(formatar_valor_csv("custo", None), "")
        self.assertEqual(formatar_valor_csv("tipo", "Preventiva"), "Preventiva")