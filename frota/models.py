from django.db import models, transaction
from django.utils import timezone


class Veiculo(models.Model):
    class Status(models.TextChoices):
        ATIVO = "ATIVO", "Ativo"
        EM_MANUTENCAO = "EM_MANUTENCAO", "Em manutenção"
        INATIVO = "INATIVO", "Inativo"

    class Combustivel(models.TextChoices):
        FLEX = "FLEX", "Flex"
        GASOLINA = "GASOLINA", "Gasolina"
        ETANOL = "ETANOL", "Etanol"
        DIESEL = "DIESEL", "Diesel"
        ELETRICO = "ELETRICO", "Elétrico"
        HIBRIDO = "HIBRIDO", "Híbrido"

    class Categoria(models.TextChoices):
        LEVE = "LEVE", "Leve"
        UTILITARIO = "UTILITARIO", "Utilitário"
        PESADO = "PESADO", "Pesado"
        MOTO = "MOTO", "Moto"

    placa = models.CharField("placa", max_length=10, unique=True)
    marca = models.CharField("marca", max_length=50)
    modelo = models.CharField("modelo", max_length=50)
    ano = models.PositiveSmallIntegerField("ano do modelo")
    cor = models.CharField("cor", max_length=30, blank=True, default="")
    renavam = models.CharField("RENAVAM", max_length=20, blank=True, default="")
    chassi = models.CharField("chassi", max_length=30, blank=True, default="")
    combustivel = models.CharField(
        "combustível",
        max_length=15,
        choices=Combustivel.choices,
        blank=True,
        default="",
    )
    categoria = models.CharField(
        "categoria",
        max_length=15,
        choices=Categoria.choices,
        blank=True,
        default="",
    )
    tipo = models.CharField("tipo", max_length=30, blank=True, default="")
    status = models.CharField(
        "status",
        max_length=20,
        choices=Status.choices,
        default=Status.ATIVO,
    )
    observacoes = models.TextField("observações", blank=True, default="")

    class Meta:
        verbose_name = "veículo"
        verbose_name_plural = "veículos"
        ordering = ["placa"]

    def __str__(self):
        return f"{self.placa} - {self.marca} {self.modelo}"


class Motorista(models.Model):
    class CategoriaCNH(models.TextChoices):
        A = "A", "A"
        B = "B", "B"
        C = "C", "C"
        D = "D", "D"
        E = "E", "E"

    class TipoTransporte(models.TextChoices):
        PESSOAS = "PESSOAS", "Pessoas"
        MATERIAIS = "MATERIAIS", "Materiais"
        AMBOS = "AMBOS", "Ambos"

    class Status(models.TextChoices):
        ATIVO = "ATIVO", "Ativo"
        INATIVO = "INATIVO", "Inativo"

    nome = models.CharField("nome", max_length=100)
    cpf = models.CharField("CPF", max_length=14, unique=True)
    matricula = models.CharField("matrícula", max_length=20, unique=True)
    categoria_cnh = models.CharField(
        "categoria da CNH",
        max_length=1,
        choices=CategoriaCNH.choices,
    )
    tipo_transporte = models.CharField(
        "tipo de transporte",
        max_length=10,
        choices=TipoTransporte.choices,
    )
    status = models.CharField(
        "status",
        max_length=10,
        choices=Status.choices,
        default=Status.ATIVO,
    )

    class Meta:
        verbose_name = "motorista"
        verbose_name_plural = "motoristas"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.matricula})"


class Vinculo(models.Model):
    class Situacao(models.TextChoices):
        ATIVO = "ATIVO", "Ativo"
        ENCERRADO = "ENCERRADO", "Encerrado"

    veiculo = models.ForeignKey(
        Veiculo,
        on_delete=models.PROTECT,
        related_name="vinculos",
        verbose_name="veículo",
    )
    motorista = models.ForeignKey(
        Motorista,
        on_delete=models.PROTECT,
        related_name="vinculos",
        verbose_name="motorista",
    )
    data_inicio = models.DateField("data de início", default=timezone.localdate)
    data_termino = models.DateField("data de término", null=True, blank=True)
    situacao = models.CharField(
        "situação",
        max_length=10,
        choices=Situacao.choices,
        default=Situacao.ATIVO,
    )

    class Meta:
        verbose_name = "vínculo"
        verbose_name_plural = "vínculos"
        ordering = ["-data_inicio", "-id"]

    def __str__(self):
        return f"{self.motorista.nome} - {self.veiculo.placa} ({self.get_situacao_display()})"

    def encerrar(self):
        """Desvincula sem apagar: registra a data de término e muda a situação."""
        self.data_termino = timezone.localdate()
        self.situacao = self.Situacao.ENCERRADO
        self.save(update_fields=["data_termino", "situacao"])


class Manutencao(models.Model):
    class Tipo(models.TextChoices):
        PREVENTIVA = "PREVENTIVA", "Preventiva"
        CORRETIVA = "CORRETIVA", "Corretiva"

    class Status(models.TextChoices):
        ABERTA = "ABERTA", "Aberta"
        CONCLUIDA = "CONCLUIDA", "Concluída"

    veiculo = models.ForeignKey(
        Veiculo,
        on_delete=models.PROTECT,
        related_name="manutencoes",
        verbose_name="veículo",
    )
    tipo = models.CharField("tipo", max_length=10, choices=Tipo.choices)
    descricao = models.TextField("descrição")
    data_abertura = models.DateField("data de abertura", default=timezone.localdate)
    status = models.CharField(
        "status",
        max_length=10,
        choices=Status.choices,
        default=Status.ABERTA,
    )
    data_conclusao = models.DateField("data de conclusão", null=True, blank=True)
    custo = models.DecimalField(
        "custo",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "manutenção"
        verbose_name_plural = "manutenções"
        ordering = ["-data_abertura", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(custo__isnull=True) | models.Q(custo__gte=0),
                name="manutencao_custo_nao_negativo",
            ),
            models.CheckConstraint(
                condition=models.Q(data_conclusao__isnull=True)
                | models.Q(data_conclusao__gte=models.F("data_abertura")),
                name="manutencao_conclusao_nao_antes_da_abertura",
            ),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.veiculo.placa} ({self.get_status_display()})"

    @property
    def esta_aberta(self):
        return self.status == self.Status.ABERTA

    def concluir(self, data_conclusao, custo=None):
        """Conclui a manutenção e, se era a última aberta, devolve o veículo para Ativo.

        Retorna False se a manutenção já estava concluída (não conclui duas vezes).
        Tudo acontece numa transação: ou muda a manutenção e o veículo, ou não muda nada.
        """
        with transaction.atomic():
            # Só atualiza se ainda estiver Aberta: protege contra dois cliques/abas ao mesmo tempo.
            atualizadas = Manutencao.objects.filter(
                pk=self.pk, status=self.Status.ABERTA
            ).update(
                status=self.Status.CONCLUIDA,
                data_conclusao=data_conclusao,
                custo=custo,
            )
            if atualizadas == 0:
                return False

            self.status = self.Status.CONCLUIDA
            self.data_conclusao = data_conclusao
            self.custo = custo

            veiculo = Veiculo.objects.select_for_update().get(pk=self.veiculo_id)
            ainda_abertas = veiculo.manutencoes.filter(status=self.Status.ABERTA).exists()
            # Inativado administrativamente continua Inativo.
            if not ainda_abertas and veiculo.status == Veiculo.Status.EM_MANUTENCAO:
                veiculo.status = Veiculo.Status.ATIVO
                veiculo.save(update_fields=["status"])
            self.veiculo = veiculo
        return True