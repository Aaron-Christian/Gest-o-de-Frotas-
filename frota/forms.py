import re

from django import forms
from django.db import transaction
from django.utils import timezone

from .models import Manutencao, Motorista, Veiculo, Vinculo

LIMITE_MOTORISTAS_POR_VEICULO = 3


class VeiculoForm(forms.ModelForm):
    class Meta:
        model = Veiculo
        fields = [
            "marca",
            "modelo",
            "ano",
            "placa",
            "cor",
            "renavam",
            "chassi",
            "combustivel",
            "categoria",
            "tipo",
            "status",
            "observacoes",
        ]
        widgets = {
            "marca": forms.TextInput(attrs={"placeholder": "Ex.: Fiat"}),
            "modelo": forms.TextInput(attrs={"placeholder": "Ex.: Strada"}),
            "ano": forms.NumberInput(attrs={"placeholder": "Ex.: 2024"}),
            "placa": forms.TextInput(attrs={"placeholder": "Ex.: ABC1D23"}),
            "cor": forms.TextInput(attrs={"placeholder": "Ex.: Prata"}),
            "renavam": forms.TextInput(attrs={"placeholder": "Ex.: 12345678901"}),
            "chassi": forms.TextInput(attrs={"placeholder": "Ex.: 9BWZZZ377VT004251"}),
            "tipo": forms.TextInput(attrs={"placeholder": "Ex.: Passeio, Van, Caminhonete"}),
            "observacoes": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Observações opcionais sobre o veículo",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk and self.instance.status == Veiculo.Status.EM_MANUTENCAO:
            self.fields["status"].disabled = True
            self.fields["status"].help_text = (
                "Veículo em manutenção: o status muda automaticamente ao concluir a manutenção."
            )
        else:
            self.fields["status"].choices = [
                (Veiculo.Status.ATIVO, Veiculo.Status.ATIVO.label),
                (Veiculo.Status.INATIVO, Veiculo.Status.INATIVO.label),
            ]

    def clean_placa(self):
        placa = self.cleaned_data["placa"].strip().upper()
        consulta = Veiculo.objects.filter(placa__iexact=placa)
        if self.instance.pk:
            consulta = consulta.exclude(pk=self.instance.pk)
        if consulta.exists():
            raise forms.ValidationError("Já existe um veículo cadastrado com esta placa.")
        return placa

    def clean_chassi(self):
        return self.cleaned_data.get("chassi", "").strip().upper()

    def clean_ano(self):
        ano = self.cleaned_data["ano"]
        if ano < 1900 or ano > 2100:
            raise forms.ValidationError("Informe um ano válido entre 1900 e 2100.")
        return ano

    def clean_status(self):
        if self.instance.pk and self.instance.status == Veiculo.Status.EM_MANUTENCAO:
            return Veiculo.Status.EM_MANUTENCAO
        status = self.cleaned_data["status"]
        if status == Veiculo.Status.EM_MANUTENCAO:
            raise forms.ValidationError(
                "O status 'Em manutenção' só pode ser definido ao abrir uma manutenção."
            )
        if (
            status == Veiculo.Status.ATIVO
            and self.instance.pk
            and self.instance.manutencoes.filter(status=Manutencao.Status.ABERTA).exists()
        ):
            # Reativar um veículo que ainda tem manutenção aberta: ele volta para Em manutenção.
            return Veiculo.Status.EM_MANUTENCAO
        if (
            status == Veiculo.Status.INATIVO
            and self.instance.pk
            and self.instance.status != Veiculo.Status.INATIVO
            and self.instance.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists()
        ):
            # Mesma regra do botão Inativar: com vínculo ativo, não inativa.
            raise forms.ValidationError(
                "O veículo tem vínculo ativo. Desvincule os motoristas antes de inativar."
            )
        return status


class MotoristaForm(forms.ModelForm):
    class Meta:
        model = Motorista
        fields = [
            "nome",
            "cpf",
            "matricula",
            "categoria_cnh",
            "tipo_transporte",
            "status",
        ]
        widgets = {
            "nome": forms.TextInput(attrs={"placeholder": "Ex.: João da Silva"}),
            "cpf": forms.TextInput(attrs={"placeholder": "Ex.: 123.456.789-09"}),
            "matricula": forms.TextInput(attrs={"placeholder": "Ex.: M003"}),
        }

    def clean_nome(self):
        nome = " ".join(self.cleaned_data["nome"].split())
        if len(nome) < 3:
            raise forms.ValidationError("Informe o nome completo do motorista.")
        return nome

    def clean_cpf(self):
        numeros = re.sub(r"\D", "", self.cleaned_data["cpf"])
        if len(numeros) != 11:
            raise forms.ValidationError("O CPF deve ter 11 números.")

        cpf = f"{numeros[:3]}.{numeros[3:6]}.{numeros[6:9]}-{numeros[9:]}"

        consulta = Motorista.objects.filter(cpf=cpf)
        if self.instance.pk:
            consulta = consulta.exclude(pk=self.instance.pk)
        if consulta.exists():
            raise forms.ValidationError("Já existe um motorista cadastrado com este CPF.")
        return cpf

    def clean_matricula(self):
        matricula = self.cleaned_data["matricula"].strip().upper()
        consulta = Motorista.objects.filter(matricula__iexact=matricula)
        if self.instance.pk:
            consulta = consulta.exclude(pk=self.instance.pk)
        if consulta.exists():
            raise forms.ValidationError("Já existe um motorista cadastrado com esta matrícula.")
        return matricula

    def clean_status(self):
        status = self.cleaned_data["status"]
        if (
            status == Motorista.Status.INATIVO
            and self.instance.pk
            and self.instance.status != Motorista.Status.INATIVO
            and self.instance.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists()
        ):
            # Mesma regra do botão Inativar: com vínculo ativo, não inativa.
            raise forms.ValidationError(
                "O motorista tem vínculo ativo. Desvincule antes de inativar."
            )
        return status


class VinculoForm(forms.ModelForm):
    class Meta:
        model = Vinculo
        fields = ["motorista", "veiculo", "data_inicio"]
        widgets = {
            "data_inicio": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["motorista"].empty_label = "Selecione o motorista"
        self.fields["veiculo"].empty_label = "Selecione o veículo"

    def clean(self):
        dados = super().clean()
        motorista = dados.get("motorista")
        veiculo = dados.get("veiculo")

        if motorista and motorista.status != Motorista.Status.ATIVO:
            self.add_error(
                "motorista",
                f"O motorista {motorista.nome} está inativo e não pode receber vínculos.",
            )
        elif motorista and motorista.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists():
            self.add_error(
                "motorista",
                f"O motorista {motorista.nome} já possui um vínculo ativo. "
                "Desvincule antes de criar um novo.",
            )

        if veiculo and veiculo.status == Veiculo.Status.EM_MANUTENCAO:
            self.add_error(
                "veiculo",
                f"O veículo {veiculo.placa} está em manutenção e não pode receber vínculos.",
            )
        elif veiculo and veiculo.status != Veiculo.Status.ATIVO:
            self.add_error(
                "veiculo",
                f"O veículo {veiculo.placa} está inativo e não pode receber vínculos.",
            )
        elif veiculo:
            ativos = veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).count()
            if ativos >= LIMITE_MOTORISTAS_POR_VEICULO:
                self.add_error(
                    "veiculo",
                    f"O veículo {veiculo.placa} já possui "
                    f"{LIMITE_MOTORISTAS_POR_VEICULO} motoristas vinculados, que é o limite.",
                )

        return dados


class ManutencaoForm(forms.ModelForm):
    """Abertura de manutenção.

    A conclusão (status, data de conclusão) fica de fora: ela tem tela própria (tela 09).
    """

    class Meta:
        model = Manutencao
        fields = ["veiculo", "tipo", "descricao", "data_abertura", "custo"]
        widgets = {
            "descricao": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Ex.: Troca de óleo e filtros"}
            ),
            "data_abertura": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "custo": forms.NumberInput(attrs={"step": "0.01", "placeholder": "Ex.: 350.00"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["veiculo"].empty_label = "Selecione o veículo"
        self.fields["tipo"].choices = [("", "Selecione o tipo")] + list(Manutencao.Tipo.choices)
        self.fields["custo"].help_text = "Opcional. Pode ser informado agora ou na conclusão."

    def clean_descricao(self):
        descricao = " ".join(self.cleaned_data["descricao"].split())
        if len(descricao) < 3:
            raise forms.ValidationError("Descreva o serviço ou o problema.")
        return descricao

    def clean(self):
        dados = super().clean()
        veiculo = dados.get("veiculo")
        custo = dados.get("custo")

        if veiculo and veiculo.status == Veiculo.Status.INATIVO:
            self.add_error(
                "veiculo",
                f"O veículo {veiculo.placa} está inativo e não pode receber manutenção.",
            )

        if custo is not None and custo < 0:
            self.add_error("custo", "O custo informado não pode ser negativo.")

        return dados

    def save(self, commit=True):
        """Abre a manutenção e coloca o veículo em 'Em manutenção' na mesma transação."""
        manutencao = super().save(commit=False)
        manutencao.status = Manutencao.Status.ABERTA
        if not commit:
            return manutencao

        with transaction.atomic():
            manutencao.save()
            veiculo = manutencao.veiculo
            if veiculo.status != Veiculo.Status.EM_MANUTENCAO:
                veiculo.status = Veiculo.Status.EM_MANUTENCAO
                veiculo.save(update_fields=["status"])
        return manutencao


class ManutencaoConclusaoForm(forms.Form):
    """Conclusão de manutenção (tela 09): data de conclusão e custo final."""

    data_conclusao = forms.DateField(
        label="Data de conclusão",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    custo = forms.DecimalField(
        label="Custo",
        max_digits=10,
        decimal_places=2,
        required=False,
        widget=forms.NumberInput(attrs={"step": "0.01", "placeholder": "Ex.: 350.00"}),
        help_text="Opcional. Se já foi informado na abertura, confira ou ajuste o valor final.",
    )

    def __init__(self, *args, manutencao, **kwargs):
        self.manutencao = manutencao
        kwargs.setdefault(
            "initial",
            {"data_conclusao": timezone.localdate(), "custo": manutencao.custo},
        )
        super().__init__(*args, **kwargs)

    def clean(self):
        dados = super().clean()
        data_conclusao = dados.get("data_conclusao")
        custo = dados.get("custo")

        if not self.manutencao.esta_aberta:
            raise forms.ValidationError("Esta manutenção já foi concluída.")

        if data_conclusao and data_conclusao < self.manutencao.data_abertura:
            self.add_error(
                "data_conclusao",
                "A data de conclusão não pode ser anterior à data de abertura "
                f"({self.manutencao.data_abertura:%d/%m/%Y}).",
            )

        if custo is not None and custo < 0:
            self.add_error("custo", "O custo informado não pode ser negativo.")

        return dados


class RelatorioManutencaoForm(forms.Form):
    """Filtros do relatório de manutenções (tela 10): período de abertura e status."""

    data_inicial = forms.DateField(
        label="Abertura a partir de",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    data_final = forms.DateField(
        label="Abertura até",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    status = forms.ChoiceField(
        label="Status",
        required=False,
        choices=[("", "Todos os status")] + list(Manutencao.Status.choices),
    )

    def clean(self):
        dados = super().clean()
        data_inicial = dados.get("data_inicial")
        data_final = dados.get("data_final")

        if data_inicial and data_final and data_final < data_inicial:
            self.add_error(
                "data_final",
                "A data final não pode ser anterior à data inicial.",
            )

        return dados