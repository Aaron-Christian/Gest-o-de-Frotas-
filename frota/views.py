from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    ManutencaoConclusaoForm,
    ManutencaoForm,
    MotoristaForm,
    RelatorioManutencaoForm,
    VeiculoForm,
    VinculoForm,
)
from .models import Manutencao, Motorista, Veiculo, Vinculo
from .relatorios import (
    COLUNAS_RELATORIO,
    escrever_csv_relatorio,
    filtrar_manutencoes_relatorio,
    linhas_do_relatorio,
)


def calcular_indicadores():
    """Calcula os seis indicadores do painel com consultas do ORM (uma por tabela)."""
    veiculos = Veiculo.objects.aggregate(
        total=Count("id"),
        ativos=Count("id", filter=Q(status=Veiculo.Status.ATIVO)),
        em_manutencao=Count("id", filter=Q(status=Veiculo.Status.EM_MANUTENCAO)),
    )
    motoristas_ativos = Motorista.objects.filter(status=Motorista.Status.ATIVO).count()
    manutencoes = Manutencao.objects.aggregate(
        abertas=Count("id", filter=Q(status=Manutencao.Status.ABERTA)),
        custo_concluidas=Coalesce(
            Sum("custo", filter=Q(status=Manutencao.Status.CONCLUIDA)),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        ),
    )

    return {
        "total_veiculos": veiculos["total"],
        "veiculos_ativos": veiculos["ativos"],
        "veiculos_em_manutencao": veiculos["em_manutencao"],
        "motoristas_ativos": motoristas_ativos,
        "manutencoes_abertas": manutencoes["abertas"],
        "custo_manutencoes_concluidas": manutencoes["custo_concluidas"],
    }


def inicio(request):
    """Tela 02 - Painel inicial com os indicadores da frota e das manutenções."""
    return render(request, "frota/painel.html", {"indicadores": calcular_indicadores()})


def veiculo_lista(request):
    veiculos = Veiculo.objects.all()
    busca = request.GET.get("busca", "").strip()
    status_atual = request.GET.get("status", "").strip()

    if busca:
        veiculos = veiculos.filter(
            Q(placa__icontains=busca)
            | Q(marca__icontains=busca)
            | Q(modelo__icontains=busca)
        )

    if status_atual in Veiculo.Status.values:
        veiculos = veiculos.filter(status=status_atual)

    contexto = {
        "veiculos": veiculos,
        "busca": busca,
        "status_atual": status_atual,
        "status_opcoes": Veiculo.Status.choices,
    }
    return render(request, "frota/veiculo_lista.html", contexto)


def veiculo_criar(request):
    if request.method == "POST":
        form = VeiculoForm(request.POST)
        if form.is_valid():
            veiculo = form.save()
            messages.success(request, f"Veículo {veiculo.placa} cadastrado com sucesso.")
            return redirect("veiculo_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = VeiculoForm()

    contexto = {
        "form": form,
        "titulo": "Novo veículo",
        "botao": "Cadastrar veículo",
    }
    return render(request, "frota/veiculo_form.html", contexto)


def veiculo_detalhe(request, pk):
    veiculo = get_object_or_404(Veiculo, pk=pk)
    return render(request, "frota/veiculo_detalhe.html", {"veiculo": veiculo})


def veiculo_editar(request, pk):
    veiculo = get_object_or_404(Veiculo, pk=pk)

    if request.method == "POST":
        form = VeiculoForm(request.POST, instance=veiculo)
        if form.is_valid():
            veiculo = form.save()
            messages.success(request, f"Veículo {veiculo.placa} atualizado com sucesso.")
            return redirect("veiculo_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = VeiculoForm(instance=veiculo)

    contexto = {
        "form": form,
        "veiculo": veiculo,
        "titulo": f"Editar veículo {veiculo.placa}",
        "botao": "Salvar alterações",
    }
    return render(request, "frota/veiculo_form.html", contexto)


@require_POST
def veiculo_inativar(request, pk):
    veiculo = get_object_or_404(Veiculo, pk=pk)

    if veiculo.status == Veiculo.Status.INATIVO:
        messages.info(request, f"O veículo {veiculo.placa} já está inativo.")
    elif veiculo.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists():
        messages.error(
            request,
            f"O veículo {veiculo.placa} tem vínculo ativo. Desvincule os motoristas antes de inativar.",
        )
    else:
        veiculo.status = Veiculo.Status.INATIVO
        veiculo.save(update_fields=["status"])
        messages.success(request, f"Veículo {veiculo.placa} inativado com sucesso.")

    return redirect("veiculo_lista")


def motorista_lista(request):
    motoristas = Motorista.objects.all()
    busca = request.GET.get("busca", "").strip()
    status_atual = request.GET.get("status", "").strip()

    if busca:
        motoristas = motoristas.filter(
            Q(nome__icontains=busca)
            | Q(cpf__icontains=busca)
            | Q(matricula__icontains=busca)
        )

    if status_atual in Motorista.Status.values:
        motoristas = motoristas.filter(status=status_atual)

    contexto = {
        "motoristas": motoristas,
        "busca": busca,
        "status_atual": status_atual,
        "status_opcoes": Motorista.Status.choices,
    }
    return render(request, "frota/motorista_lista.html", contexto)


def motorista_criar(request):
    if request.method == "POST":
        form = MotoristaForm(request.POST)
        if form.is_valid():
            motorista = form.save()
            messages.success(request, f"Motorista {motorista.nome} cadastrado com sucesso.")
            return redirect("motorista_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = MotoristaForm()

    contexto = {
        "form": form,
        "titulo": "Novo motorista",
        "botao": "Cadastrar motorista",
    }
    return render(request, "frota/motorista_form.html", contexto)


def motorista_detalhe(request, pk):
    motorista = get_object_or_404(Motorista, pk=pk)
    return render(request, "frota/motorista_detalhe.html", {"motorista": motorista})


def motorista_editar(request, pk):
    motorista = get_object_or_404(Motorista, pk=pk)

    if request.method == "POST":
        form = MotoristaForm(request.POST, instance=motorista)
        if form.is_valid():
            motorista = form.save()
            messages.success(request, f"Motorista {motorista.nome} atualizado com sucesso.")
            return redirect("motorista_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = MotoristaForm(instance=motorista)

    contexto = {
        "form": form,
        "motorista": motorista,
        "titulo": f"Editar motorista {motorista.nome}",
        "botao": "Salvar alterações",
    }
    return render(request, "frota/motorista_form.html", contexto)


@require_POST
def motorista_inativar(request, pk):
    motorista = get_object_or_404(Motorista, pk=pk)

    if motorista.status == Motorista.Status.INATIVO:
        messages.info(request, f"O motorista {motorista.nome} já está inativo.")
    elif motorista.vinculos.filter(situacao=Vinculo.Situacao.ATIVO).exists():
        messages.error(
            request,
            f"O motorista {motorista.nome} tem vínculo ativo. Desvincule antes de inativar.",
        )
    else:
        motorista.status = Motorista.Status.INATIVO
        motorista.save(update_fields=["status"])
        messages.success(request, f"Motorista {motorista.nome} inativado com sucesso.")

    return redirect("motorista_lista")


def vinculo_lista(request):
    vinculos = Vinculo.objects.select_related("motorista", "veiculo")
    busca = request.GET.get("busca", "").strip()
    situacao_atual = request.GET.get("situacao", "").strip()

    if busca:
        vinculos = vinculos.filter(
            Q(motorista__nome__icontains=busca)
            | Q(motorista__matricula__icontains=busca)
            | Q(veiculo__placa__icontains=busca)
        )

    if situacao_atual in Vinculo.Situacao.values:
        vinculos = vinculos.filter(situacao=situacao_atual)

    contexto = {
        "vinculos": vinculos,
        "busca": busca,
        "situacao_atual": situacao_atual,
        "situacao_opcoes": Vinculo.Situacao.choices,
    }
    return render(request, "frota/vinculo_lista.html", contexto)


def vinculo_criar(request):
    if request.method == "POST":
        form = VinculoForm(request.POST)
        if form.is_valid():
            vinculo = form.save()
            messages.success(
                request,
                f"Motorista {vinculo.motorista.nome} vinculado ao veículo {vinculo.veiculo.placa}.",
            )
            return redirect("vinculo_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = VinculoForm()

    contexto = {
        "form": form,
        "titulo": "Novo vínculo",
        "botao": "Vincular",
    }
    return render(request, "frota/vinculo_form.html", contexto)


@require_POST
def vinculo_desvincular(request, pk):
    vinculo = get_object_or_404(Vinculo, pk=pk)

    if vinculo.situacao == Vinculo.Situacao.ENCERRADO:
        messages.info(request, "Este vínculo já está encerrado.")
    else:
        vinculo.encerrar()
        messages.success(
            request,
            f"Motorista {vinculo.motorista.nome} desvinculado do veículo {vinculo.veiculo.placa}.",
        )

    return redirect("vinculo_lista")


def manutencao_lista(request):
    manutencoes = Manutencao.objects.select_related("veiculo")
    busca = request.GET.get("busca", "").strip()
    status_atual = request.GET.get("status", "").strip()
    tipo_atual = request.GET.get("tipo", "").strip()

    if busca:
        manutencoes = manutencoes.filter(
            Q(veiculo__placa__icontains=busca) | Q(descricao__icontains=busca)
        )

    if status_atual in Manutencao.Status.values:
        manutencoes = manutencoes.filter(status=status_atual)

    if tipo_atual in Manutencao.Tipo.values:
        manutencoes = manutencoes.filter(tipo=tipo_atual)

    contexto = {
        "manutencoes": manutencoes,
        "busca": busca,
        "status_atual": status_atual,
        "tipo_atual": tipo_atual,
        "status_opcoes": Manutencao.Status.choices,
        "tipo_opcoes": Manutencao.Tipo.choices,
    }
    return render(request, "frota/manutencao_lista.html", contexto)


def manutencao_criar(request):
    if request.method == "POST":
        form = ManutencaoForm(request.POST)
        if form.is_valid():
            manutencao = form.save()
            messages.success(
                request,
                f"Manutenção {manutencao.get_tipo_display().lower()} aberta para o veículo "
                f"{manutencao.veiculo.placa}. O veículo agora está em manutenção.",
            )
            return redirect("manutencao_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = ManutencaoForm()

    contexto = {
        "form": form,
        "titulo": "Abrir manutenção",
        "botao": "Abrir manutenção",
    }
    return render(request, "frota/manutencao_form.html", contexto)


def manutencao_concluir(request, pk):
    manutencao = get_object_or_404(Manutencao.objects.select_related("veiculo"), pk=pk)

    if not manutencao.esta_aberta:
        messages.info(request, "Esta manutenção já foi concluída.")
        return redirect("manutencao_lista")

    if request.method == "POST":
        form = ManutencaoConclusaoForm(request.POST, manutencao=manutencao)
        if form.is_valid():
            concluiu = manutencao.concluir(
                form.cleaned_data["data_conclusao"],
                form.cleaned_data["custo"],
            )
            if not concluiu:
                messages.info(request, "Esta manutenção já foi concluída.")
            else:
                status = manutencao.veiculo.get_status_display().lower()
                messages.success(
                    request,
                    f"Manutenção do veículo {manutencao.veiculo.placa} concluída. "
                    f"Status atual do veículo: {status}.",
                )
            return redirect("manutencao_lista")
        messages.error(request, "Corrija os erros no formulário antes de salvar.")
    else:
        form = ManutencaoConclusaoForm(manutencao=manutencao)

    contexto = {
        "form": form,
        "manutencao": manutencao,
        "titulo": "Concluir manutenção",
        "botao": "Concluir manutenção",
    }
    return render(request, "frota/manutencao_conclusao.html", contexto)


def relatorio_manutencoes(request):
    """Tela 10 - Relatório de manutenções, com filtros por período de abertura e status."""
    filtrado = bool(request.GET)
    form = RelatorioManutencaoForm(request.GET or None)
    linhas = []

    if not filtrado or form.is_valid():
        dados = form.cleaned_data if filtrado else {}
        manutencoes = filtrar_manutencoes_relatorio(
            data_inicial=dados.get("data_inicial"),
            data_final=dados.get("data_final"),
            status=dados.get("status", ""),
        )
        linhas = linhas_do_relatorio(manutencoes)
    else:
        messages.error(request, "Corrija os filtros antes de gerar o relatório.")

    contexto = {
        "form": form,
        "colunas": COLUNAS_RELATORIO,
        "linhas": linhas,
        "filtrado": filtrado,
        # Filtros em forma de URL, levados pelo botão "Exportar CSV".
        "querystring": request.GET.urlencode(),
    }
    return render(request, "frota/relatorio_manutencoes.html", contexto)


def relatorio_exportar_csv(request):
    """Exporta o relatório em CSV com os mesmos filtros e colunas da tela 10."""
    form = RelatorioManutencaoForm(request.GET)

    if not form.is_valid():
        # Volta para o relatório com os mesmos filtros: a tela mostra os erros.
        url = reverse("relatorio_manutencoes")
        if request.GET:
            url = f"{url}?{request.GET.urlencode()}"
        return redirect(url)

    manutencoes = filtrar_manutencoes_relatorio(
        data_inicial=form.cleaned_data.get("data_inicial"),
        data_final=form.cleaned_data.get("data_final"),
        status=form.cleaned_data.get("status", ""),
    )
    linhas = linhas_do_relatorio(manutencoes)

    nome_arquivo = f"relatorio_manutencoes_{timezone.localdate():%Y%m%d}.csv"
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f'attachment; filename="{nome_arquivo}"'
    # BOM (o mesmo do "utf-8-sig") gravado uma única vez no início:
    # assim o Excel em português abre os acentos corretamente.
    resposta.write("\ufeff")
    escrever_csv_relatorio(resposta, linhas)
    return resposta