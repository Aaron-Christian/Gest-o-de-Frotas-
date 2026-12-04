from decimal import Decimal

from django.db.models import ProtectedError
from django.urls import reverse

from .models import Manutencao, Motorista, Veiculo, Vinculo
from .tests import UsuarioLogadoTestCase


class ManutencaoCicloTests(UsuarioLogadoTestCase):
    """Ciclo completo pelas telas: abertura, vínculos, conclusão, status e histórico."""

    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )

    def motorista(self, numero):
        return Motorista.objects.create(
            nome=f"Motorista {numero}",
            cpf=f"{numero}{numero}{numero}.{numero}{numero}{numero}.{numero}{numero}{numero}-{numero}{numero}",
            matricula=f"M00{numero}",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )

    def vincular(self, motorista):
        return self.client.post(
            reverse("vinculo_criar"),
            data={
                "motorista": motorista.pk,
                "veiculo": self.veiculo.pk,
                "data_inicio": "2026-12-04",
            },
        )

    def abrir(self, descricao="Troca de óleo", custo="200.00"):
        self.client.post(
            reverse("manutencao_criar"),
            data={
                "veiculo": self.veiculo.pk,
                "tipo": Manutencao.Tipo.PREVENTIVA,
                "descricao": descricao,
                "data_abertura": "2026-12-04",
                "custo": custo,
            },
        )
        return Manutencao.objects.latest("id")

    def concluir(self, manutencao, data_conclusao="2026-12-05", custo="250.00"):
        return self.client.post(
            reverse("manutencao_concluir", args=[manutencao.pk]),
            data={"data_conclusao": data_conclusao, "custo": custo},
        )

    def editar_veiculo(self, status):
        return self.client.post(
            reverse("veiculo_editar", args=[self.veiculo.pk]),
            data={
                "marca": "Fiat",
                "modelo": "Uno",
                "ano": 2020,
                "placa": "ABC1D23",
                "cor": "Prata",
                "status": status,
            },
        )

    def status_do_veiculo(self):
        self.veiculo.refresh_from_db()
        return self.veiculo.status

    def test_t06_vinculo_bloqueado_durante_manutencao_e_liberado_apos_conclusao(self):
        """T06 integrado: veículo vinculado entra em manutenção; novo vínculo só depois de concluir."""
        primeiro = self.motorista(1)
        segundo = self.motorista(2)
        self.vincular(primeiro)
        vinculo_existente = Vinculo.objects.get(motorista=primeiro)

        manutencao = self.abrir()
        self.assertEqual(self.status_do_veiculo(), Veiculo.Status.EM_MANUTENCAO)

        bloqueado = self.vincular(segundo)
        self.assertContains(bloqueado, "está em manutenção e não pode receber vínculos")
        self.assertFalse(Vinculo.objects.filter(motorista=segundo).exists())
        vinculo_existente.refresh_from_db()
        self.assertEqual(vinculo_existente.situacao, Vinculo.Situacao.ATIVO)

        self.concluir(manutencao)
        self.assertEqual(self.status_do_veiculo(), Veiculo.Status.ATIVO)

        liberado = self.vincular(segundo)
        self.assertRedirects(liberado, reverse("vinculo_lista"))
        self.assertEqual(
            Vinculo.objects.filter(veiculo=self.veiculo, situacao=Vinculo.Situacao.ATIVO).count(),
            2,
        )
        vinculo_existente.refresh_from_db()
        self.assertEqual(vinculo_existente.situacao, Vinculo.Situacao.ATIVO)

    def test_t08_lista_e_detalhe_do_veiculo_acompanham_o_status(self):
        """T08 revisado: com duas abertas, as telas só mostram Ativo depois da última conclusão."""
        detalhe = reverse("veiculo_detalhe", args=[self.veiculo.pk])
        lista = reverse("veiculo_lista")
        primeira = self.abrir(descricao="Troca de óleo")
        segunda = self.abrir(descricao="Alinhamento")

        self.concluir(primeira)
        self.assertContains(self.client.get(lista), "badge badge-em_manutencao")
        self.assertContains(self.client.get(detalhe), "badge badge-em_manutencao")
        self.assertContains(self.client.get(lista, {"status": "EM_MANUTENCAO"}), "ABC1D23")

        self.concluir(segunda)
        self.assertContains(self.client.get(lista), "badge badge-ativo")
        self.assertContains(self.client.get(detalhe), "badge badge-ativo")
        self.assertNotContains(self.client.get(lista, {"status": "EM_MANUTENCAO"}), "ABC1D23")

    def test_conclusao_recusada_nao_altera_nada(self):
        manutencao = self.abrir(custo="200.00")
        tentativas = {
            "data antes da abertura": {"data_conclusao": "2026-12-01", "custo": "300.00"},
            "custo negativo": {"data_conclusao": "2026-12-05", "custo": "-5.00"},
        }

        for nome, dados in tentativas.items():
            with self.subTest(nome):
                resposta = self.concluir(manutencao, **dados)

                self.assertEqual(resposta.status_code, 200)
                manutencao.refresh_from_db()
                self.assertEqual(manutencao.status, Manutencao.Status.ABERTA)
                self.assertIsNone(manutencao.data_conclusao)
                self.assertEqual(manutencao.custo, Decimal("200.00"))
                self.assertEqual(self.status_do_veiculo(), Veiculo.Status.EM_MANUTENCAO)

    def test_editar_veiculo_em_manutencao_nao_muda_o_status(self):
        """O status fica travado pelo fluxo de manutenção, mas os outros campos são salvos."""
        self.abrir()

        for status in [Veiculo.Status.ATIVO, Veiculo.Status.INATIVO]:
            with self.subTest(status=status):
                resposta = self.editar_veiculo(status)

                self.assertRedirects(resposta, reverse("veiculo_lista"))
                self.assertEqual(self.status_do_veiculo(), Veiculo.Status.EM_MANUTENCAO)
                self.assertEqual(self.veiculo.cor, "Prata")

    def test_historico_preservado_e_veiculo_protegido_contra_exclusao(self):
        concluida = self.abrir(descricao="Revisão dos 10 mil km")
        self.concluir(concluida, data_conclusao="2026-12-06", custo="1234.50")
        self.abrir(descricao="Troca de pastilhas", custo="")

        resposta = self.client.get(reverse("manutencao_lista"))

        self.assertEqual(Manutencao.objects.filter(veiculo=self.veiculo).count(), 2)
        self.assertContains(resposta, "Revisão dos 10 mil km")
        self.assertContains(resposta, "Troca de pastilhas")
        self.assertContains(resposta, "badge badge-ativo\">Concluída")
        self.assertContains(resposta, "badge badge-em_manutencao\">Aberta")
        self.assertContains(resposta, "06/12/2026")
        self.assertContains(resposta, "R$ 1.234,50")

        with self.assertRaises(ProtectedError):
            self.veiculo.delete()
        self.assertEqual(Manutencao.objects.count(), 2)

    def test_veiculo_inativado_durante_manutencao_so_volta_quando_reativado(self):
        manutencao = self.abrir()
        self.client.post(reverse("veiculo_inativar", args=[self.veiculo.pk]))
        self.assertEqual(self.status_do_veiculo(), Veiculo.Status.INATIVO)

        self.concluir(manutencao)
        self.assertEqual(self.status_do_veiculo(), Veiculo.Status.INATIVO)

        bloqueada = self.client.post(
            reverse("manutencao_criar"),
            data={
                "veiculo": self.veiculo.pk,
                "tipo": Manutencao.Tipo.CORRETIVA,
                "descricao": "Reparo elétrico",
                "data_abertura": "2026-12-06",
            },
        )
        self.assertContains(bloqueada, "está inativo e não pode receber manutenção")
        self.assertEqual(Manutencao.objects.count(), 1)

        self.editar_veiculo(Veiculo.Status.ATIVO)
        self.assertEqual(self.status_do_veiculo(), Veiculo.Status.ATIVO)