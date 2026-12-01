from django.test import TestCase
from django.urls import reverse

from .forms import VeiculoForm
from .models import Motorista, Veiculo


class VeiculoTests(TestCase):
    def setUp(self):
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23",
            marca="Fiat",
            modelo="Uno",
            ano=2020,
            status=Veiculo.Status.ATIVO,
        )

    def test_t01_rejeitar_placa_duplicada(self):
        """T01: não deve permitir cadastrar dois veículos com a mesma placa."""
        dados = {
            "marca": "Toyota",
            "modelo": "Hilux",
            "ano": 2023,
            "placa": "abc1d23",
            "status": Veiculo.Status.ATIVO,
        }
        resposta = self.client.post(reverse("veiculo_criar"), data=dados)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um veículo cadastrado com esta placa.")
        self.assertEqual(Veiculo.objects.count(), 1)

    def test_cadastrar_veiculo_valido(self):
        dados = {
            "marca": "Toyota",
            "modelo": "Hilux",
            "ano": 2023,
            "placa": "ghi4j56",
            "cor": "Prata",
            "combustivel": Veiculo.Combustivel.DIESEL,
            "categoria": Veiculo.Categoria.UTILITARIO,
            "tipo": "Caminhonete",
            "status": Veiculo.Status.ATIVO,
            "observacoes": "Uso em viagens.",
        }
        resposta = self.client.post(reverse("veiculo_criar"), data=dados)

        self.assertRedirects(resposta, reverse("veiculo_lista"))
        novo = Veiculo.objects.get(placa="GHI4J56")
        self.assertEqual(novo.modelo, "Hilux")
        self.assertEqual(Veiculo.objects.count(), 2)

    def test_visualizar_e_editar_veiculo(self):
        detalhe = self.client.get(reverse("veiculo_detalhe", args=[self.veiculo.pk]))
        self.assertEqual(detalhe.status_code, 200)
        self.assertContains(detalhe, "ABC1D23")

        dados = {
            "marca": "Fiat",
            "modelo": "Mobi",
            "ano": 2021,
            "placa": "ABC1D23",
            "status": Veiculo.Status.ATIVO,
        }
        resposta = self.client.post(
            reverse("veiculo_editar", args=[self.veiculo.pk]), data=dados
        )

        self.assertRedirects(resposta, reverse("veiculo_lista"))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.modelo, "Mobi")
        self.assertEqual(self.veiculo.ano, 2021)

    def test_inativar_veiculo_sem_excluir_historico(self):
        resposta = self.client.post(reverse("veiculo_inativar", args=[self.veiculo.pk]))

        self.assertRedirects(resposta, reverse("veiculo_lista"))
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.INATIVO)
        self.assertEqual(Veiculo.objects.count(), 1)

    def test_nao_permite_em_manutencao_manualmente(self):
        form = VeiculoForm(
            data={
                "marca": "Ford",
                "modelo": "Ranger",
                "ano": 2022,
                "placa": "XYZ9K87",
                "status": Veiculo.Status.EM_MANUTENCAO,
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)


class MotoristaListaTests(TestCase):
    def setUp(self):
        self.joao = Motorista.objects.create(
            nome="João Silva",
            cpf="111.111.111-11",
            matricula="M001",
            categoria_cnh=Motorista.CategoriaCNH.D,
            tipo_transporte=Motorista.TipoTransporte.PESSOAS,
        )
        self.maria = Motorista.objects.create(
            nome="Maria Souza",
            cpf="222.222.222-22",
            matricula="M002",
            categoria_cnh=Motorista.CategoriaCNH.C,
            tipo_transporte=Motorista.TipoTransporte.MATERIAIS,
            status=Motorista.Status.INATIVO,
        )

    def test_listar_motoristas(self):
        resposta = self.client.get(reverse("motorista_lista"))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "João Silva")
        self.assertContains(resposta, "Maria Souza")

    def test_pesquisar_por_nome_cpf_e_matricula(self):
        por_nome = self.client.get(reverse("motorista_lista"), {"busca": "joão"})
        self.assertContains(por_nome, "João Silva")
        self.assertNotContains(por_nome, "Maria Souza")

        por_cpf = self.client.get(reverse("motorista_lista"), {"busca": "222.222"})
        self.assertContains(por_cpf, "Maria Souza")
        self.assertNotContains(por_cpf, "João Silva")

        por_matricula = self.client.get(reverse("motorista_lista"), {"busca": "M001"})
        self.assertContains(por_matricula, "João Silva")
        self.assertNotContains(por_matricula, "Maria Souza")

    def test_filtrar_por_status(self):
        resposta = self.client.get(
            reverse("motorista_lista"), {"status": Motorista.Status.INATIVO}
        )

        self.assertContains(resposta, "Maria Souza")
        self.assertNotContains(resposta, "João Silva")

    def test_visualizar_motorista(self):
        resposta = self.client.get(reverse("motorista_detalhe", args=[self.joao.pk]))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "M001")

    def test_inativar_motorista_sem_excluir_historico(self):
        resposta = self.client.post(reverse("motorista_inativar", args=[self.joao.pk]))

        self.assertRedirects(resposta, reverse("motorista_lista"))
        self.joao.refresh_from_db()
        self.assertEqual(self.joao.status, Motorista.Status.INATIVO)
        self.assertEqual(Motorista.objects.count(), 2)


class MotoristaFormTests(TestCase):
    def setUp(self):
        self.joao = Motorista.objects.create(
            nome="João Silva",
            cpf="111.111.111-11",
            matricula="M001",
            categoria_cnh=Motorista.CategoriaCNH.D,
            tipo_transporte=Motorista.TipoTransporte.PESSOAS,
        )

    def dados_motorista(self, **alteracoes):
        dados = {
            "nome": "Carlos Pereira",
            "cpf": "333.333.333-33",
            "matricula": "M003",
            "categoria_cnh": Motorista.CategoriaCNH.B,
            "tipo_transporte": Motorista.TipoTransporte.AMBOS,
            "status": Motorista.Status.ATIVO,
        }
        dados.update(alteracoes)
        return dados

    def test_t02_rejeitar_cpf_duplicado(self):
        """T02: não deve permitir cadastrar dois motoristas com o mesmo CPF."""
        resposta = self.client.post(
            reverse("motorista_criar"),
            data=self.dados_motorista(cpf="11111111111"),
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um motorista cadastrado com este CPF.")
        self.assertEqual(Motorista.objects.count(), 1)

    def test_t03_rejeitar_matricula_duplicada(self):
        """T03: não deve permitir cadastrar dois motoristas com a mesma matrícula."""
        resposta = self.client.post(
            reverse("motorista_criar"),
            data=self.dados_motorista(matricula="m001"),
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um motorista cadastrado com esta matrícula.")
        self.assertEqual(Motorista.objects.count(), 1)

    def test_cadastrar_motorista_valido(self):
        resposta = self.client.post(
            reverse("motorista_criar"),
            data=self.dados_motorista(cpf="33333333333", matricula="m003"),
        )

        self.assertRedirects(resposta, reverse("motorista_lista"))
        novo = Motorista.objects.get(matricula="M003")
        self.assertEqual(novo.cpf, "333.333.333-33")
        self.assertEqual(Motorista.objects.count(), 2)

    def test_editar_motorista_mantendo_cpf_e_matricula(self):
        resposta = self.client.post(
            reverse("motorista_editar", args=[self.joao.pk]),
            data=self.dados_motorista(
                nome="João Silva Santos",
                cpf="111.111.111-11",
                matricula="M001",
            ),
        )

        self.assertRedirects(resposta, reverse("motorista_lista"))
        self.joao.refresh_from_db()
        self.assertEqual(self.joao.nome, "João Silva Santos")
        self.assertEqual(self.joao.categoria_cnh, Motorista.CategoriaCNH.B)