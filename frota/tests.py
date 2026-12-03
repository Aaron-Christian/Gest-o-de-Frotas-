from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .forms import VeiculoForm
from .models import Motorista, Veiculo, Vinculo


class UsuarioLogadoTestCase(TestCase):
    """Base para os testes das telas internas: cria um usuário e já entra com ele."""

    def setUp(self):
        self.usuario = User.objects.create_user(username="gestor", password="SenhaTeste123!")
        self.client.force_login(self.usuario)


class AutenticacaoTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(username="gestor", password="SenhaTeste123!")

    def test_t09_bloquear_acesso_sem_login(self):
        """T09: quem não está logado deve ser mandado para a tela de login."""
        paginas = [
            reverse("inicio"),
            reverse("veiculo_lista"),
            reverse("veiculo_criar"),
            reverse("motorista_lista"),
            reverse("motorista_criar"),
            reverse("vinculo_lista"),
            reverse("vinculo_criar"),
        ]

        for pagina in paginas:
            with self.subTest(pagina=pagina):
                resposta = self.client.get(pagina)
                self.assertRedirects(resposta, f"{reverse('login')}?next={pagina}")

    def test_tela_de_login_abre_sem_estar_logado(self):
        resposta = self.client.get(reverse("login"))

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Entrar")

    def test_login_com_dados_corretos(self):
        resposta = self.client.post(
            reverse("login"),
            data={"username": "gestor", "password": "SenhaTeste123!"},
        )

        self.assertRedirects(resposta, reverse("inicio"), fetch_redirect_response=False)

    def test_login_com_senha_errada_mostra_mensagem(self):
        resposta = self.client.post(
            reverse("login"),
            data={"username": "gestor", "password": "senhaerrada"},
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Usuário ou senha incorretos. Tente novamente.")

    def test_logout_encerra_a_sessao(self):
        self.client.force_login(self.usuario)

        resposta = self.client.post(reverse("logout"))
        self.assertRedirects(resposta, reverse("login"))

        depois = self.client.get(reverse("veiculo_lista"))
        self.assertEqual(depois.status_code, 302)


class VeiculoTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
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


class MotoristaListaTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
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


class MotoristaFormTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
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


class VinculoTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23",
            marca="Fiat",
            modelo="Uno",
            ano=2020,
        )
        self.carlos = Motorista.objects.create(
            nome="Carlos Pereira",
            cpf="333.333.333-33",
            matricula="M003",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )

    def test_criar_vinculo(self):
        resposta = self.client.post(
            reverse("vinculo_criar"),
            data={
                "motorista": self.carlos.pk,
                "veiculo": self.veiculo.pk,
                "data_inicio": "2026-12-03",
            },
        )

        self.assertRedirects(resposta, reverse("vinculo_lista"))
        vinculo = Vinculo.objects.get()
        self.assertEqual(vinculo.situacao, Vinculo.Situacao.ATIVO)
        self.assertIsNone(vinculo.data_termino)

    def test_listar_vinculos_com_busca(self):
        Vinculo.objects.create(motorista=self.carlos, veiculo=self.veiculo)

        resposta = self.client.get(reverse("vinculo_lista"), {"busca": "abc1"})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Carlos Pereira")

        sem_resultado = self.client.get(reverse("vinculo_lista"), {"busca": "ZZZ"})
        self.assertContains(sem_resultado, "Nenhum vínculo encontrado.")

    def test_desvincular_mantem_historico(self):
        vinculo = Vinculo.objects.create(motorista=self.carlos, veiculo=self.veiculo)

        resposta = self.client.post(reverse("vinculo_desvincular", args=[vinculo.pk]))

        self.assertRedirects(resposta, reverse("vinculo_lista"))
        vinculo.refresh_from_db()
        self.assertEqual(vinculo.situacao, Vinculo.Situacao.ENCERRADO)
        self.assertIsNotNone(vinculo.data_termino)
        self.assertEqual(Vinculo.objects.count(), 1)

    def test_desvincular_so_aceita_post(self):
        vinculo = Vinculo.objects.create(motorista=self.carlos, veiculo=self.veiculo)

        resposta = self.client.get(reverse("vinculo_desvincular", args=[vinculo.pk]))

        self.assertEqual(resposta.status_code, 405)
        vinculo.refresh_from_db()
        self.assertEqual(vinculo.situacao, Vinculo.Situacao.ATIVO)

    def test_nao_inativa_motorista_com_vinculo_ativo(self):
        Vinculo.objects.create(motorista=self.carlos, veiculo=self.veiculo)

        resposta = self.client.post(
            reverse("motorista_inativar", args=[self.carlos.pk]), follow=True
        )

        self.assertContains(resposta, "tem vínculo ativo")
        self.carlos.refresh_from_db()
        self.assertEqual(self.carlos.status, Motorista.Status.ATIVO)

    def test_nao_inativa_veiculo_com_vinculo_ativo(self):
        Vinculo.objects.create(motorista=self.carlos, veiculo=self.veiculo)

        resposta = self.client.post(
            reverse("veiculo_inativar", args=[self.veiculo.pk]), follow=True
        )

        self.assertContains(resposta, "tem vínculo ativo")
        self.veiculo.refresh_from_db()
        self.assertEqual(self.veiculo.status, Veiculo.Status.ATIVO)


class VinculoLimitesTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020)
        self.outro_veiculo = Veiculo.objects.create(placa="GHI4J56", marca="Toyota", modelo="Hilux", ano=2023)
        self.motoristas = [
            Motorista.objects.create(
                nome=f"Motorista {numero}",
                cpf=f"{numero}{numero}{numero}.{numero}{numero}{numero}.{numero}{numero}{numero}-{numero}{numero}",
                matricula=f"M00{numero}",
                categoria_cnh=Motorista.CategoriaCNH.B,
                tipo_transporte=Motorista.TipoTransporte.AMBOS,
            )
            for numero in range(1, 6)
        ]

    def vincular(self, motorista, veiculo):
        return self.client.post(
            reverse("vinculo_criar"),
            data={"motorista": motorista.pk, "veiculo": veiculo.pk, "data_inicio": "2026-12-03"},
        )

    def test_t04_impedir_dois_vinculos_ativos_para_o_mesmo_motorista(self):
        """T04: um motorista não pode ter dois vínculos ativos."""
        motorista = self.motoristas[0]
        Vinculo.objects.create(motorista=motorista, veiculo=self.veiculo)

        resposta = self.vincular(motorista, self.outro_veiculo)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "já possui um vínculo ativo")
        self.assertEqual(motorista.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count(), 1)

    def test_t05_impedir_mais_de_tres_motoristas_ativos_por_veiculo(self):
        """T05: um veículo não pode ter mais de três motoristas ativos."""
        for motorista in self.motoristas[:3]:
            Vinculo.objects.create(motorista=motorista, veiculo=self.veiculo)

        resposta = self.vincular(self.motoristas[3], self.veiculo)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "que é o limite")
        self.assertEqual(self.veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count(), 3)

    def test_vinculo_encerrado_nao_conta_no_limite(self):
        motorista = self.motoristas[0]
        antigo = Vinculo.objects.create(motorista=motorista, veiculo=self.veiculo)
        antigo.encerrar()

        resposta = self.vincular(motorista, self.outro_veiculo)

        self.assertRedirects(resposta, reverse("vinculo_lista"))
        self.assertEqual(motorista.vinculos.count(), 2)

    def test_desvincular_libera_vaga_no_veiculo(self):
        vinculos = [
            Vinculo.objects.create(motorista=motorista, veiculo=self.veiculo)
            for motorista in self.motoristas[:3]
        ]
        vinculos[0].encerrar()

        resposta = self.vincular(self.motoristas[3], self.veiculo)

        self.assertRedirects(resposta, reverse("vinculo_lista"))
        self.assertEqual(self.veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count(), 3)
        self.assertEqual(self.veiculo.vinculos.count(), 4)


class VinculoElegibilidadeTests(UsuarioLogadoTestCase):
    def setUp(self):
        super().setUp()
        self.veiculo = Veiculo.objects.create(
            placa="ABC1D23", marca="Fiat", modelo="Uno", ano=2020
        )
        self.motorista = Motorista.objects.create(
            nome="Carlos Pereira",
            cpf="333.333.333-33",
            matricula="M003",
            categoria_cnh=Motorista.CategoriaCNH.B,
            tipo_transporte=Motorista.TipoTransporte.AMBOS,
        )

    def vincular(self):
        return self.client.post(
            reverse("vinculo_criar"),
            data={
                "motorista": self.motorista.pk,
                "veiculo": self.veiculo.pk,
                "data_inicio": "2026-12-03",
            },
        )

    def test_t06_impedir_vinculo_com_veiculo_em_manutencao(self):
        """T06: veículo em manutenção não pode receber vínculo."""
        self.veiculo.status = Veiculo.Status.EM_MANUTENCAO
        self.veiculo.save()

        resposta = self.vincular()

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "está em manutenção e não pode receber vínculos")
        self.assertEqual(Vinculo.objects.count(), 0)

    def test_impedir_vinculo_com_veiculo_inativo(self):
        self.veiculo.status = Veiculo.Status.INATIVO
        self.veiculo.save()

        resposta = self.vincular()

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "está inativo e não pode receber vínculos")
        self.assertEqual(Vinculo.objects.count(), 0)

    def test_impedir_vinculo_com_motorista_inativo(self):
        self.motorista.status = Motorista.Status.INATIVO
        self.motorista.save()

        resposta = self.vincular()

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "está inativo e não pode receber vínculos")
        self.assertEqual(Vinculo.objects.count(), 0)

    def test_vincular_motorista_e_veiculo_ativos(self):
        resposta = self.vincular()

        self.assertRedirects(resposta, reverse("vinculo_lista"))
        self.assertEqual(Vinculo.objects.count(), 1)


class FluxoCompletoTests(TestCase):
    """Revisão: percorre o fluxo inteiro, do login ao logout, como o gestor faria."""

    def test_fluxo_login_vinculo_desvinculo_historico_logout(self):
        User.objects.create_user(username="gestor", password="SenhaTeste123!")

        # 1. Login com usuário e senha
        login = self.client.post(
            reverse("login"),
            data={"username": "gestor", "password": "SenhaTeste123!"},
        )
        self.assertRedirects(login, reverse("inicio"), fetch_redirect_response=False)

        # 2. Cadastro de veículo e motorista pelas telas
        self.client.post(
            reverse("veiculo_criar"),
            data={
                "marca": "Toyota",
                "modelo": "Hilux",
                "ano": 2023,
                "placa": "ghi4j56",
                "status": Veiculo.Status.ATIVO,
            },
        )
        self.client.post(
            reverse("motorista_criar"),
            data={
                "nome": "Daniel Barros",
                "cpf": "44444444444",
                "matricula": "m004",
                "categoria_cnh": Motorista.CategoriaCNH.B,
                "tipo_transporte": Motorista.TipoTransporte.AMBOS,
                "status": Motorista.Status.ATIVO,
            },
        )
        veiculo = Veiculo.objects.get(placa="GHI4J56")
        motorista = Motorista.objects.get(matricula="M004")

        # 3. Vínculo
        vincular = self.client.post(
            reverse("vinculo_criar"),
            data={
                "motorista": motorista.pk,
                "veiculo": veiculo.pk,
                "data_inicio": "2026-12-03",
            },
            follow=True,
        )
        self.assertContains(vincular, "Motorista Daniel Barros vinculado ao veículo GHI4J56.")
        vinculo = Vinculo.objects.get()

        # 4. Desvínculo
        desvincular = self.client.post(
            reverse("vinculo_desvincular", args=[vinculo.pk]), follow=True
        )
        self.assertContains(desvincular, "Motorista Daniel Barros desvinculado do veículo GHI4J56.")

        # 5. Histórico: o vínculo continua na lista, encerrado e com data de término
        vinculo.refresh_from_db()
        historico = self.client.get(reverse("vinculo_lista"), {"busca": "Daniel"})
        self.assertContains(historico, "Daniel Barros")
        self.assertContains(historico, "Encerrado")
        self.assertContains(historico, vinculo.data_termino.strftime("%d/%m/%Y"))
        self.assertEqual(Vinculo.objects.count(), 1)

        # 6. Logout: depois de sair, as telas voltam a pedir login
        self.client.post(reverse("logout"))
        depois = self.client.get(reverse("vinculo_lista"))
        self.assertRedirects(depois, f"{reverse('login')}?next={reverse('vinculo_lista')}")