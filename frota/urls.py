from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("veiculos/", views.veiculo_lista, name="veiculo_lista"),
    path("veiculos/novo/", views.veiculo_criar, name="veiculo_criar"),
    path("veiculos/<int:pk>/", views.veiculo_detalhe, name="veiculo_detalhe"),
    path("veiculos/<int:pk>/editar/", views.veiculo_editar, name="veiculo_editar"),
    path("veiculos/<int:pk>/inativar/", views.veiculo_inativar, name="veiculo_inativar"),
    path("motoristas/", views.motorista_lista, name="motorista_lista"),
    path("motoristas/novo/", views.motorista_criar, name="motorista_criar"),
    path("motoristas/<int:pk>/", views.motorista_detalhe, name="motorista_detalhe"),
    path("motoristas/<int:pk>/editar/", views.motorista_editar, name="motorista_editar"),
    path("motoristas/<int:pk>/inativar/", views.motorista_inativar, name="motorista_inativar"),
    path("vinculos/", views.vinculo_lista, name="vinculo_lista"),
    path("vinculos/novo/", views.vinculo_criar, name="vinculo_criar"),
    path("vinculos/<int:pk>/desvincular/", views.vinculo_desvincular, name="vinculo_desvincular"),
    path("manutencoes/", views.manutencao_lista, name="manutencao_lista"),
    path("manutencoes/nova/", views.manutencao_criar, name="manutencao_criar"),
    path("manutencoes/<int:pk>/concluir/", views.manutencao_concluir, name="manutencao_concluir"),
    path("relatorio/", views.relatorio_manutencoes, name="relatorio_manutencoes"),
    path("relatorio/exportar/", views.relatorio_exportar_csv, name="relatorio_exportar_csv"),
]