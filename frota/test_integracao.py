from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import URLPattern, reverse

from . import urls as frota_urls
from .models import Manutencao, Motorista, Veiculo, Vinculo
from .tests import UsuarioLogadoTestCase


def rotas_internas():
    """Monta a URL de todas as rotas do app frota (as com <pk> usam o id 1)."""
    rotas = []
    for padrao in frota_urls.urlpatterns:
        if isinstance(padrao, URLPattern):
            argumentos = [1] if "pk" in padrao.pattern.converters else []
            rotas.append(reverse(padrao.name, args=argumentos))
    return rotas


class ProtecaoDasRotasTests(TestCase):
    def test_t09_todas_as_rotas_internas_exigem_login(self):
        """T09 completo: GET e POST anônimos em qualquer rota do app vão para o login."""
        rotas = rotas_internas()
        self.assertEqual(len(rotas), 19)

        for rota in rotas:
            for metodo in ("get", "post"):
                with self.subTest(rota=rota, metodo=metodo):
                    resposta = getattr(self.client, metodo)(rota)
                    self.assertRedirects(
                        resposta,
                        f"{reverse('login')}?next={rota}",
                        fetch_redirect_response=False,
                    )

    def test_post_sem_token_csrf_e_recusado(self):
        """Os formulários dependem do token CSRF: sem ele, o POST é recusado (403)."""
        User.objects.create_user(username="gestor", password="SenhaTeste123!")
        veiculo = Veiculo.objects.create(placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020)
        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username="gestor", password="SenhaTeste123!")

        resposta = cliente.post(
            reverse("manutencao_criar"),
            data={
                "veiculo": veiculo.pk,
                "tipo": Manutencao.Tipo.CORRETIVA,
                "descricao": "Reparo elétrico",
                "data_abertura": "2026-12-06",
            },
        )

        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(Manutencao.objects.count(), 0)
        veiculo.refresh_from_db()
        self.assertEqual(veiculo.status, Veiculo.Status.ATIVO)


class IntegracaoPainelManutencoesTests(UsuarioLogadoTestCase):
    """Percorre as telas 02 (painel), 08 (manutenções) e 09 (conclusão) como o gestor faria."""

    def setUp(self):
        super().setUp()
        self.uno = Veiculo.objects.create(placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020)
        self.onix = Veiculo.objects.create(
            placa="XYZ9K88", marca="Chevrolet", modelo="Onix", ano=2022
        )
        motorista = Motorista.objects.create(
            nome="Carlos Pereira",
            cpf="333.333.333-33",
            matricula="M003",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )
        Vinculo.objects.create(veiculo=self.uno, motorista=motorista)

    def painel(self):
        return self.client.get(reverse("inicio")).context["indicadores"]

    def abrir(self, veiculo, tipo, custo=""):
        return self.client.post(
            reverse("manutencao_criar"),
            data={
                "veiculo": veiculo.pk,
                "tipo": tipo,
                "descricao": "Serviço registrado pelo gestor",
                "data_abertura": "2026-12-06",
                "custo": custo,
            },
            follow=True,
        )

    def concluir(self, manutencao, custo, data_conclusao="2026-12-07"):
        return self.client.post(
            reverse("manutencao_concluir", args=[manutencao.pk]),
            data={"data_conclusao": data_conclusao, "custo": custo},
            follow=True,
        )

    def test_painel_acompanha_abertura_e_conclusao(self):
        inicial = self.painel()
        self.assertEqual(inicial["veiculos_ativos"], 2)
        self.assertEqual(inicial["veiculos_em_manutencao"], 0)
        self.assertEqual(inicial["manutencoes_abertas"], 0)
        self.assertEqual(inicial["motoristas_ativos"], 1)

        # Tela 08: abre uma preventiva no Uno e uma corretiva no Onix.
        aberta = self.abrir(self.uno, Manutencao.Tipo.PREVENTIVA, custo="150.00")
        self.assertContains(aberta, "O veículo agora está em manutenção.")
        self.abrir(self.onix, Manutencao.Tipo.CORRETIVA)

        durante = self.painel()
        self.assertEqual(durante["total_veiculos"], 2)
        self.assertEqual(durante["veiculos_ativos"], 0)
        self.assertEqual(durante["veiculos_em_manutencao"], 2)
        self.assertEqual(durante["manutencoes_abertas"], 2)
        self.assertEqual(durante["custo_manutencoes_concluidas"], Decimal("0.00"))

        # Tela 09: conclui a do Uno; o custo entra no painel e o Uno volta a Ativo.
        preventiva = Manutencao.objects.get(veiculo=self.uno)
        concluida = self.concluir(preventiva, custo="1234.50")
        self.assertContains(concluida, "Status atual do veículo: ativo.")

        depois = self.painel()
        self.assertEqual(depois["veiculos_ativos"], 1)
        self.assertEqual(depois["veiculos_em_manutencao"], 1)
        self.assertEqual(depois["manutencoes_abertas"], 1)
        self.assertEqual(depois["custo_manutencoes_concluidas"], Decimal("1234.50"))
        self.assertContains(self.client.get(reverse("inicio")), "R$ 1.234,50")

        # O vínculo do Uno não foi afetado pela manutenção.
        self.assertTrue(self.uno.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists())

    def test_conclusao_recusada_nao_altera_o_painel(self):
        self.abrir(self.uno, Manutencao.Tipo.CORRETIVA, custo="80.00")
        manutencao = Manutencao.objects.get()
        antes = self.painel()

        resposta = self.concluir(manutencao, custo="300.00", data_conclusao="2026-12-01")

        self.assertContains(resposta, "Corrija os erros no formulário antes de salvar.")
        self.assertEqual(self.painel(), antes)

    def test_veiculo_inativado_durante_manutencao_nao_conta_como_ativo(self):
        self.abrir(self.onix, Manutencao.Tipo.CORRETIVA)
        self.client.post(reverse("veiculo_inativar", args=[self.onix.pk]))

        self.concluir(Manutencao.objects.get(), custo="500.00")

        indicadores = self.painel()
        self.assertEqual(indicadores["veiculos_ativos"], 1)
        self.assertEqual(indicadores["veiculos_em_manutencao"], 0)
        self.assertEqual(indicadores["manutencoes_abertas"], 0)
        self.assertEqual(indicadores["custo_manutencoes_concluidas"], Decimal("500.00"))