from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Manutencao, Motorista, Veiculo, Vinculo
from .tests import UsuarioLogadoTestCase


class ManutencaoLoginTests(TestCase):
    def test_t09_telas_de_manutencao_exigem_login(self):
        """T09 para as telas de manutenção: sem login, vai para a tela de login."""
        paginas = [
            reverse("manutencao_lista"),
            reverse("manutencao_criar"),
            reverse("manutencao_concluir", args=[1]),
        ]
        for pagina in paginas:
            with self.subTest(pagina=pagina):
                resposta = self.client.get(pagina)
                self.assertRedirects(resposta, f"{reverse('login')}?next={pagina}")


class ManutencaoAberturaTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )

    def abrir(self, **extra):
        dados = {
            "veiculo": self.veiculo.pk,
            "tipo": Manutencao.Tipo.PREVENTIVA,
            "descricao": "Troca de óleo e filtros",
            "data_abertura": "2026-12-04",
            "custo": "350.00",
        }
        dados.update(extra)
        return self.client.post(reverse("manutencao_criar"), data=dados)

    def test_t07_abrir_manutencao_muda_status_do_veiculo(self):
        """T07: ao abrir uma manutenção, o veículo passa a 'Em manutenção'."""
        resposta = self.abrir()

        self.assertRedirects(resposta, reverse("manutencao_lista"))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

        manutencao = Manutencao.objects.get()
        self.assertEqual(manutencao.veiculo, self.veiculo)
        self.assertEqual(manutencao.status, Manutencao.Status.ABERTA)
        self.assertIsNone(manutencao.data_conclusao)
        self.assertEqual(manutencao.custo, Decimal("350.00"))

    def test_abrir_manutencao_preventiva(self):
        self.abrir(tipo=Manutencao.Tipo.PREVENTIVA)

        self.assertEqual(Manutencao.objects.get().tipo, Manutencao.Tipo.PREVENTIVA)

    def test_abrir_manutencao_corretiva(self):
        self.abrir(tipo=Manutencao.Tipo.CORRETIVA, descricao="Troca da bomba d'água")

        manutencao = Manutencao.objects.get()
        self.assertEqual(manutencao.tipo, Manutencao.Tipo.CORRETIVA)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

    def test_abrir_sem_custo_e_permitido(self):
        self.abrir(custo="")

        self.assertIsNone(Manutencao.objects.get().custo)

    def test_rejeitar_custo_negativo(self):
        resposta = self.abrir(custo="-10.00")

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "O custo informado não pode ser negativo.")
        self.assertEqual(Manutencao.objects.count(), 0)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.ATIVO)

    def test_rejeitar_veiculo_inativo(self):
        self.veiculo.status = Veiculo.Status.INATIVO
        self.veiculo.save()

        resposta = self.abrir()

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "está inativo e não pode receber manutenção")
        self.assertEqual(Manutencao.objects.count(), 0)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.INATIVO)

    def test_rejeitar_sem_data_de_abertura(self):
        resposta = self.abrir(data_abertura="")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Manutencao.objects.count(), 0)

    def test_rejeitar_sem_veiculo_ou_tipo(self):
        resposta = self.abrir(veiculo="", tipo="")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Manutencao.objects.count(), 0)

    def test_veiculo_ja_em_manutencao_aceita_outra_abertura(self):
        self.abrir()
        self.abrir(tipo=Manutencao.Tipo.CORRETIVA, descricao="Reparo elétrico")

        self.assertEqual(Manutencao.objects.count(), 2)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

    def test_veiculo_com_vinculo_ativo_pode_entrar_em_manutencao(self):
        motorista = Motorista.objects.create(
            nome="Carlos Pereira",
            cpf="333.333.333-33",
            matricula="M003",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )
        Vinculo.objects.create(veiculo=self.veiculo, motorista=motorista)

        self.abrir()

        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

    def test_banco_recusa_custo_negativo_e_conclusao_antes_da_abertura(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Manutencao.objects.create(
                veiculo=self.veiculo,
                tipo=Manutencao.Tipo.CORRETIVA,
                descricao="Teste",
                data_abertura="2026-12-04",
                custo=Decimal("-1.00"),
            )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Manutencao.objects.create(
                veiculo=self.veiculo,
                tipo=Manutencao.Tipo.CORRETIVA,
                descricao="Teste",
                data_abertura="2026-12-04",
                data_conclusao="2026-12-03",
            )


class ManutencaoListaTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.uno = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )
        self.onix = Veiculo.objects.create(
            placa="XYZ9K88", marca="Chevrolet", modelo="Onix", ano=2022
        )
        Manutencao.objects.create(
            veiculo=self.uno,
            tipo=Manutencao.Tipo.PREVENTIVA,
            descricao="Revisão dos 10 mil km",
            data_abertura="2026-12-01",
        )
        Manutencao.objects.create(
            veiculo=self.onix,
            tipo=Manutencao.Tipo.CORRETIVA,
            descricao="Troca de pastilhas",
            data_abertura="2026-12-02",
            status=Manutencao.Status.CONCLUIDA,
            data_conclusao="2026-12-03",
            custo=Decimal("420.50"),
        )

    def test_listar_manutencoes(self):
        resposta = self.client.get(reverse("manutencao_lista"))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "ABC1D23")
        self.assertContains(resposta, "XYZ9K88")
        self.assertContains(resposta, "Troca de pastilhas")

    def test_filtrar_por_tipo_status_e_busca(self):
        corretivas = self.client.get(reverse("manutencao_lista"), {"tipo": "CORRETIVA"})
        self.assertContains(corretivas, "XYZ9K88")
        self.assertNotContains(corretivas, "ABC1D23")

        abertas = self.client.get(reverse("manutencao_lista"), {"status": "ABERTA"})
        self.assertContains(abertas, "ABC1D23")
        self.assertNotContains(abertas, "XYZ9K88")

        busca = self.client.get(reverse("manutencao_lista"), {"busca": "pastilhas"})
        self.assertContains(busca, "XYZ9K88")
        self.assertNotContains(busca, "ABC1D23")

    def test_lista_exige_login(self):
        self.client.logout()
        url = reverse("manutencao_lista")

        resposta = self.client.get(url)

        self.assertRedirects(resposta, f"{reverse('login')}?next={url}")


class ManutencaoConclusaoTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )
        self.manutencao = self.abrir_manutencao()

    def abrir_manutencao(self, descricao="Troca de óleo", custo="200.00"):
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

    def concluir(self, manutencao=None, **extra):
        manutencao = manutencao or self.manutencao
        dados = {"data_conclusao": "2026-12-05", "custo": "250.00"}
        dados.update(extra)
        return self.client.post(
            reverse("manutencao_concluir", args=[manutencao.pk]), data=dados
        )

    def test_t08_concluir_manutencao_volta_veiculo_para_ativo(self):
        """T08: ao concluir a última manutenção aberta, o veículo volta para Ativo."""
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

        resposta = self.concluir()

        self.assertRedirects(resposta, reverse("manutencao_lista"))
        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.CONCLUIDA)
        self.assertEqual(str(self.manutencao.data_conclusao), "2026-12-05")
        self.assertEqual(self.manutencao.custo, Decimal("250.00"))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.ATIVO)

    def test_tela_de_conclusao_abre_com_custo_da_abertura(self):
        resposta = self.client.get(reverse("manutencao_concluir", args=[self.manutencao.pk]))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Concluir manutenção")
        self.assertContains(resposta, 'value="200.00"')
        self.assertContains(resposta, "csrfmiddlewaretoken")

    def test_lista_mostra_concluir_so_para_abertas(self):
        url_concluir = reverse("manutencao_concluir", args=[self.manutencao.pk])
        self.assertContains(self.client.get(reverse("manutencao_lista")), url_concluir)

        self.concluir()

        self.assertNotContains(self.client.get(reverse("manutencao_lista")), url_concluir)

    def test_nao_concluir_duas_vezes(self):
        self.concluir()

        resposta = self.concluir(data_conclusao="2026-12-10", custo="999.00")
        self.assertRedirects(resposta, reverse("manutencao_lista"))
        self.manutencao.refresh_from_db()
        self.assertEqual(str(self.manutencao.data_conclusao), "2026-12-05")
        self.assertEqual(self.manutencao.custo, Decimal("250.00"))

        pagina = self.client.get(reverse("manutencao_concluir", args=[self.manutencao.pk]), follow=True)
        self.assertContains(pagina, "Esta manutenção já foi concluída.")

    def test_metodo_concluir_retorna_false_na_segunda_vez(self):
        self.assertTrue(self.manutencao.concluir(date(2026, 12, 5)))
        self.assertFalse(self.manutencao.concluir(date(2026, 12, 6)))
        self.manutencao.refresh_from_db()
        self.assertEqual(str(self.manutencao.data_conclusao), "2026-12-05")

    def test_rejeitar_conclusao_antes_da_abertura(self):
        resposta = self.concluir(data_conclusao="2026-12-03")

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "não pode ser anterior à data de abertura")
        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.ABERTA)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

    def test_concluir_no_mesmo_dia_da_abertura(self):
        self.concluir(data_conclusao="2026-12-04")

        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.CONCLUIDA)

    def test_rejeitar_custo_negativo_na_conclusao(self):
        resposta = self.concluir(custo="-1.00")

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "O custo informado não pode ser negativo.")
        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.ABERTA)

    def test_rejeitar_sem_data_de_conclusao(self):
        resposta = self.concluir(data_conclusao="")

        self.assertEqual(resposta.status_code, 200)
        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.ABERTA)

    def test_veiculo_continua_em_manutencao_se_houver_outra_aberta(self):
        segunda = self.abrir_manutencao(descricao="Troca de pneus")

        self.concluir()
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

        self.concluir(manutencao=segunda)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.ATIVO)

    def test_veiculo_inativado_continua_inativo_apos_conclusao(self):
        self.client.post(reverse("veiculo_inativar", args=[self.veiculo.pk]))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.INATIVO)

        self.concluir()

        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.CONCLUIDA)
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.INATIVO)

    def test_reativar_veiculo_com_manutencao_aberta_volta_para_em_manutencao(self):
        self.client.post(reverse("veiculo_inativar", args=[self.veiculo.pk]))

        self.client.post(
            reverse("veiculo_editar", args=[self.veiculo.pk]),
            data={
                "marca": "Fiat",
                "modelo": "Uno",
                "ano": 2020,
                "placa": "ABC1D23",
                "status": Veiculo.Status.ATIVO,
            },
        )

        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.EM_MANUTENCAO)

    def test_concluir_sem_login_vai_para_login(self):
        self.client.logout()
        url = reverse("manutencao_concluir", args=[self.manutencao.pk])

        resposta = self.client.post(url, data={"data_conclusao": "2026-12-05"})

        self.assertRedirects(resposta, f"{reverse('login')}?next={url}")
        self.manutencao.refresh_from_db()
        self.assertEqual(self.manutencao.status, Manutencao.Status.ABERTA)