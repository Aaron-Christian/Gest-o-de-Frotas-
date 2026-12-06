"""Leitura das configurações sensíveis a partir de variáveis de ambiente.

Variáveis aceitas (todas começam com DJANGO_):

- DJANGO_SECRET_KEY     chave secreta. Obrigatória quando DJANGO_DEBUG está desligado.
- DJANGO_DEBUG          "True" liga o modo de desenvolvimento. Padrão: desligado.
- DJANGO_ALLOWED_HOSTS  hosts permitidos, separados por vírgula. Padrão: 127.0.0.1,localhost.

Se existir um arquivo `.env` na raiz do projeto, ele é lido primeiro (veja `.env.example`);
variáveis já definidas no terminal têm prioridade sobre o arquivo.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# Chave usada SOMENTE quando DJANGO_DEBUG está ligado e nenhuma chave foi informada.
CHAVE_DE_DESENVOLVIMENTO = "django-insecure-chave-somente-para-desenvolvimento-local"

VALORES_VERDADEIROS = {"1", "true", "yes", "on", "sim"}
HOSTS_PADRAO = "127.0.0.1,localhost"


def carregar_arquivo_env(caminho, ambiente=None):
    """Lê linhas CHAVE=valor de um arquivo .env e as coloca no ambiente (sem sobrescrever)."""
    ambiente = os.environ if ambiente is None else ambiente
    caminho = Path(caminho)
    if not caminho.is_file():
        return

    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        valor = valor.strip().strip("'\"")
        ambiente.setdefault(chave.strip(), valor)


def carregar_configuracao(base_dir=None, ambiente=None):
    """Devolve SECRET_KEY, DEBUG e ALLOWED_HOSTS a partir do ambiente.

    Levanta ImproperlyConfigured se não houver uma chave secreta segura fora do modo debug.
    """
    ambiente = os.environ if ambiente is None else ambiente
    if base_dir is not None:
        carregar_arquivo_env(Path(base_dir) / ".env", ambiente)

    debug = ambiente.get("DJANGO_DEBUG", "").strip().lower() in VALORES_VERDADEIROS

    chave = ambiente.get("DJANGO_SECRET_KEY", "").strip()
    if not chave:
        if not debug:
            raise ImproperlyConfigured(
                "Defina a variável DJANGO_SECRET_KEY (ou ligue DJANGO_DEBUG=True só para "
                "desenvolvimento local). Para gerar uma chave: python -c \"from django.core."
                "management.utils import get_random_secret_key; print(get_random_secret_key())\""
            )
        chave = CHAVE_DE_DESENVOLVIMENTO
    elif not debug and chave.startswith("django-insecure-"):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY começa com 'django-insecure-' (chave de exemplo ou exposta). "
            "Gere uma chave nova para usar com DJANGO_DEBUG desligado."
        )

    hosts = ambiente.get("DJANGO_ALLOWED_HOSTS", "").strip() or HOSTS_PADRAO
    allowed_hosts = [host.strip() for host in hosts.split(",") if host.strip()]

    return {"SECRET_KEY": chave, "DEBUG": debug, "ALLOWED_HOSTS": allowed_hosts}