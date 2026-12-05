import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Manutencao, Motorista, Veiculo
from .tests import UsuarioLogadoTestCase


class PainelAcessoTests(TestCase):
    def test_t09_painel_exige_login(self):
        """T09 para a tela 02: sem login, o painel manda para a tela de login."""
        resposta = self.client.get(reverse("inicio"))

        self.assertRedirects(resposta, f"{reverse('login')}?next={reverse('inicio')}")

    def test_login_leva_para_o_painel(self):
        User.objects.create_user(username="gestor", password="SenhaTeste123!")

        resposta = self.client.post(
            reverse("login"),
            data={"username": "gestor", "password": "SenhaTeste123!"},
            follow=True,
        )

        self.assertRedirects(resposta, reverse("inicio"))
        self.assertTemplateUsed(resposta, "frota/painel.html")
        self.assertContains(resposta, "Painel inicial")


class PainelIndicadoresTests(UsuarioLogadoTestCase):
    def valor_do_cartao(self, resposta, cartao):
        """Lê o número mostrado no cartão do painel, pelo id do cartão."""
        html = resposta.content.decode()
        achado = re.search(
            rf'id="{cartao}".*?class="indicador-valor">([^<]+)<', html, re.DOTALL
        )
        self.assertIsNotNone(achado, f"Cartão {cartao} não encontrado no painel.")
        return achado.group(1).strip()

    def veiculo(self, placa, status=Veiculo.Status.ATIVO):
        return Veiculo.objects.create(
            placa=placa, marca="Fiat", modelo="Uno", ano=2020, status=status
        )

    def motorista(self, numero, status=Motorista.Status.ATIVO):
        return Motorista.objects.create(
            nome=f"Motorista {numero}",
            cpf=f"{numero}{numero}{numero}.{numero}{numero}{numero}.{numero}{numero}{numero}-{numero}{numero}",
            matricula=f"M00{numero}",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
            status=status,
        )

    def abrir(self, veiculo, custo=""):
        self.client.post(
            reverse("manutencao_criar"),
            data={
                "veiculo": veiculo.pk,
                "tipo": Manutencao.Tipo.PREVENTIVA,
                "descricao": "Revisão periódica",
                "data_abertura": "2026-12-04",
                "custo": custo,
            },
        )
        return Manutencao.objects.latest("id")

    def concluir(self, manutencao, custo):
        self.client.post(
            reverse("manutencao_concluir", args=[manutencao.pk]),
            data={"data_conclusao": "2026-12-05", "custo": custo},
        )

    def test_painel_vazio_mostra_zeros(self):
        resposta = self.client.get(reverse("inicio"))

        self.assertEqual(resposta.status_code, 200)
        for cartao in [
            "total-veiculos",
            "veiculos-ativos",
            "veiculos-em-manutencao",
            "motoristas-ativos",
            "manutencoes-abertas",
        ]:
            with self.subTest(cartao=cartao):
                self.assertEqual(self.valor_do_cartao(resposta, cartao), "0")
        self.assertEqual(self.valor_do_cartao(resposta, "custo-concluidas"), "R$ 0,00")

    def test_seis_indicadores_coerentes_com_o_banco(self):
        uno, onix, hilux, strada = (
            self.veiculo("AAA1A11"),
            self.veiculo("BBB2B22"),
            self.veiculo("CCC3C33"),
            self.veiculo("DDD4D44"),
        )
        self.veiculo("EEE5E55", status=Veiculo.Status.INATIVO)
        for numero in [1, 2, 3]:
            self.motorista(numero)
        self.motorista(4, status=Motorista.Status.INATIVO)

        # Duas manutenções concluídas com custo, uma concluída sem custo e duas abertas.
        self.concluir(self.abrir(uno), custo="1234.50")
        self.concluir(self.abrir(onix), custo="100.00")
        self.concluir(self.abrir(onix), custo="")
        self.abrir(hilux, custo="999.00")
        self.abrir(strada)

        resposta = self.client.get(reverse("inicio"))

        esperado = {
            "total_veiculos": 5,
            "veiculos_ativos": 2,
            "veiculos_em_manutencao": 2,
            "motoristas_ativos": 3,
            "manutencoes_abertas": 2,
            "custo_manutencoes_concluidas": Decimal("1334.50"),
        }
        self.assertEqual(resposta.context["indicadores"], esperado)

        # Confere com o banco, contando de outro jeito.
        self.assertEqual(Veiculo.objects.count(), 5)
        self.assertEqual(Veiculo.objects.filter(status=Veiculo.Status.ATIVO).count(), 2)
        self.assertEqual(Veiculo.objects.filter(status=Veiculo.Status.EM_MANUTENCAO).count(), 2)
        self.assertEqual(Motorista.objects.filter(status=Motorista.Status.ATIVO).count(), 3)
        self.assertEqual(Manutencao.objects.filter(status=Manutencao.Status.ABERTA).count(), 2)
        custos = Manutencao.objects.filter(
            status=Manutencao.Status.CONCLUIDA, custo__isnull=False
        ).values_list("custo", flat=True)
        self.assertEqual(sum(custos), Decimal("1334.50"))

        cartoes = {
            "total-veiculos": "5",
            "veiculos-ativos": "2",
            "veiculos-em-manutencao": "2",
            "motoristas-ativos": "3",
            "manutencoes-abertas": "2",
            "custo-concluidas": "R$ 1.334,50",
        }
        for cartao, valor in cartoes.items():
            with self.subTest(cartao=cartao):
                self.assertEqual(self.valor_do_cartao(resposta, cartao), valor)

    def test_indicadores_mudam_ao_concluir_manutencao(self):
        veiculo = self.veiculo("AAA1A11")
        manutencao = self.abrir(veiculo, custo="200.00")

        antes = self.client.get(reverse("inicio")).context["indicadores"]
        self.assertEqual(antes["veiculos_em_manutencao"], 1)
        self.assertEqual(antes["manutencoes_abertas"], 1)
        self.assertEqual(antes["custo_manutencoes_concluidas"], Decimal("0.00"))

        self.concluir(manutencao, custo="250.00")

        depois = self.client.get(reverse("inicio")).context["indicadores"]
        self.assertEqual(depois["veiculos_ativos"], 1)
        self.assertEqual(depois["veiculos_em_manutencao"], 0)
        self.assertEqual(depois["manutencoes_abertas"], 0)
        self.assertEqual(depois["custo_manutencoes_concluidas"], Decimal("250.00"))

    def test_cartoes_levam_para_as_listas_filtradas(self):
        resposta = self.client.get(reverse("inicio"))

        self.assertContains(resposta, f'href="{reverse("veiculo_lista")}?status=EM_MANUTENCAO"')
        self.assertContains(resposta, f'href="{reverse("motorista_lista")}?status=ATIVO"')
        self.assertContains(resposta, f'href="{reverse("manutencao_lista")}?status=ABERTA"')