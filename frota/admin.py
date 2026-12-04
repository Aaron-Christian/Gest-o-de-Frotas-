from django.contrib import admin

from .models import Manutencao, Motorista, Veiculo, Vinculo


@admin.register(Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ("placa", "marca", "modelo", "ano", "status")
    list_filter = ("status", "marca")
    search_fields = ("placa", "marca", "modelo")


@admin.register(Motorista)
class MotoristaAdmin(admin.ModelAdmin):
    list_display = ("nome", "cpf", "matricula", "categoria_cnh", "tipo_transporte", "status")
    list_filter = ("status", "categoria_cnh", "tipo_transporte")
    search_fields = ("nome", "cpf", "matricula")


@admin.register(Vinculo)
class VinculoAdmin(admin.ModelAdmin):
    list_display = ("motorista", "veiculo", "data_inicio", "data_termino", "situacao")
    list_filter = ("situacao",)
    search_fields = ("motorista__nome", "motorista__matricula", "veiculo__placa")


@admin.register(Manutencao)
class ManutencaoAdmin(admin.ModelAdmin):
    list_display = ("veiculo", "tipo", "data_abertura", "data_conclusao", "status", "custo")
    list_filter = ("status", "tipo")
    search_fields = ("veiculo__placa", "descricao")