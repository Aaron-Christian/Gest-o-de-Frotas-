import re
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.ambiente import (
    CHAVE_DE_DESENVOLVIMENTO,
    carregar_arquivo_env,
    carregar_configuracao,
)

CHAVE_FICTICIA = "chave-ficticia-so-para-teste-0123456789"


class ConfiguracaoDoAmbienteTests(SimpleTestCase):
    def test_chave_informada_e_usada(self):
        config = carregar_configuracao(ambiente={"DJANGO_SECRET_KEY": CHAVE_FICTICIA})

        self.assertEqual(config["SECRET_KEY"], CHAVE_FICTICIA)

    def test_debug_vem_desligado_por_padrao(self):
        config = carregar_configuracao(ambiente={"DJANGO_SECRET_KEY": CHAVE_FICTICIA})

        self.assertFalse(config["DEBUG"])

    def test_debug_ligado_por_variavel(self):
        for valor in ("True", "true", "1", "yes"):
            with self.subTest(valor=valor):
                config = carregar_configuracao(
                    ambiente={"DJANGO_SECRET_KEY": CHAVE_FICTICIA, "DJANGO_DEBUG": valor}
                )
                self.assertTrue(config["DEBUG"])

    def test_sem_chave_e_sem_debug_recusa_iniciar(self):
        with self.assertRaises(ImproperlyConfigured) as erro:
            carregar_configuracao(ambiente={})

        self.assertIn("DJANGO_SECRET_KEY", str(erro.exception))

    def test_sem_chave_com_debug_usa_chave_de_desenvolvimento(self):
        config = carregar_configuracao(ambiente={"DJANGO_DEBUG": "True"})

        self.assertEqual(config["SECRET_KEY"], CHAVE_DE_DESENVOLVIMENTO)

    def test_chave_vazia_conta_como_ausente(self):
        with self.assertRaises(ImproperlyConfigured):
            carregar_configuracao(ambiente={"DJANGO_SECRET_KEY": "   "})

    def test_chave_insegura_e_recusada_fora_do_debug(self):
        with self.assertRaises(ImproperlyConfigured):
            carregar_configuracao(ambiente={"DJANGO_SECRET_KEY": "django-insecure-qualquer"})

    def test_hosts_padrao_e_personalizados(self):
        base = {"DJANGO_SECRET_KEY": CHAVE_FICTICIA}

        padrao = carregar_configuracao(ambiente=dict(base))
        personalizado = carregar_configuracao(
            ambiente={**base, "DJANGO_ALLOWED_HOSTS": "frota.exemplo.com, localhost"}
        )

        self.assertEqual(padrao["ALLOWED_HOSTS"], ["127.0.0.1", "localhost"])
        self.assertEqual(personalizado["ALLOWED_HOSTS"], ["frota.exemplo.com", "localhost"])

    def test_arquivo_env_e_lido_sem_sobrescrever_o_terminal(self):
        with tempfile.TemporaryDirectory() as pasta:
            (Path(pasta) / ".env").write_text(
                "# comentário\n"
                "DJANGO_DEBUG=True\n"
                f"DJANGO_SECRET_KEY={CHAVE_FICTICIA}\n"
                "DJANGO_ALLOWED_HOSTS=\n",
                encoding="utf-8",
            )
            ambiente = {"DJANGO_DEBUG": "False"}  # já definida no terminal: tem prioridade

            config = carregar_configuracao(base_dir=pasta, ambiente=ambiente)

        self.assertFalse(config["DEBUG"])
        self.assertEqual(config["SECRET_KEY"], CHAVE_FICTICIA)
        self.assertEqual(config["ALLOWED_HOSTS"], ["127.0.0.1", "localhost"])

    def test_arquivo_env_inexistente_e_ignorado(self):
        ambiente = {}

        carregar_arquivo_env("/caminho/que/nao/existe/.env", ambiente)

        self.assertEqual(ambiente, {})


class SegurancaDoProjetoTests(SimpleTestCase):
    def test_settings_nao_tem_chave_secreta_escrita_no_codigo(self):
        codigo = (Path(settings.BASE_DIR) / "config" / "settings.py").read_text(encoding="utf-8")

        self.assertIsNone(re.search(r"SECRET_KEY\s*=\s*['\"]", codigo))
        self.assertNotIn("django-insecure-", codigo)

    def test_env_nao_e_versionado_e_exemplo_nao_tem_segredo(self):
        gitignore = (Path(settings.BASE_DIR) / ".gitignore").read_text(encoding="utf-8")
        exemplo = (Path(settings.BASE_DIR) / ".env.example").read_text(encoding="utf-8")

        self.assertIn(".env", gitignore.splitlines())
        valor = re.search(r"^DJANGO_SECRET_KEY=(.*)$", exemplo, re.MULTILINE).group(1)
        self.assertEqual(valor.strip(), "")