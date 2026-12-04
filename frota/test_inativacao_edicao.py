from django.urls import reverse

from .models import Motorista, Veiculo, Vinculo
from .tests import UsuarioLogadoTestCase


class InativacaoPelaEdicaoTests(UsuarioLogadoTestCase):
    """A tela de edição segue a mesma regra do botão Inativar: com vínculo ativo, não inativa."""

    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )
        self.motorista = Motorista.objects.create(
            nome="Ana Lima",
            cpf="111.111.111-11",
            matricula="M001",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )
        self.vinculo = Vinculo.objects.create(veiculo=self.veiculo, motorista=self.motorista)

    def editar_veiculo(self, status):
        return self.client.post(
            reverse("veiculo_editar", args=[self.veiculo.pk]),
            data={
                "marca": "Fiat",
                "modelo": "Uno",
                "ano": 2020,
                "placa": "ABC1D23",
                "status": status,
            },
        )

    def editar_motorista(self, status):
        return self.client.post(
            reverse("motorista_editar", args=[self.motorista.pk]),
            data={
                "nome": "Ana Lima",
                "cpf": "111.111.111-11",
                "matricula": "M001",
                "categoria_cnh": Motorista.CategoriaCNH.B,
                "tipo_transporte": Motorista.TipoTransporte.AMBOS,
                "status": status,
            },
        )

    def desvincular(self):
        self.client.post(reverse("vinculo_desvincular", args=[self.vinculo.pk]))

    def test_nao_inativa_veiculo_com_vinculo_ativo_pela_edicao(self):
        resposta = self.editar_veiculo(Veiculo.Status.INATIVO)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta, "O veículo tem vínculo ativo. Desvincule os motoristas antes de inativar."
        )
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.ATIVO)

    def test_inativa_veiculo_pela_edicao_depois_de_desvincular(self):
        self.desvincular()

        resposta = self.editar_veiculo(Veiculo.Status.INATIVO)

        self.assertRedirects(resposta, reverse("veiculo_lista"))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.INATIVO)

    def test_nao_inativa_motorista_com_vinculo_ativo_pela_edicao(self):
        resposta = self.editar_motorista(Motorista.Status.INATIVO)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "O motorista tem vínculo ativo. Desvincule antes de inativar.")
        self.motorista.refresh_from_db()
        self.assertEqual(self.motorista.status, Motorista.Status.ATIVO)

    def test_inativa_motorista_pela_edicao_depois_de_desvincular(self):
        self.desvincular()

        resposta = self.editar_motorista(Motorista.Status.INATIVO)

        self.assertRedirects(resposta, reverse("motorista_lista"))
        self.motorista.refresh_from_db()
        self.assertEqual(self.motorista.status, Motorista.Status.INATIVO)

    def test_editar_outros_campos_com_vinculo_ativo_continua_permitido(self):
        resposta = self.editar_veiculo(Veiculo.Status.ATIVO)
        self.assertRedirects(resposta, reverse("veiculo_lista"))

        resposta = self.editar_motorista(Motorista.Status.ATIVO)
        self.assertRedirects(resposta, reverse("motorista_lista"))