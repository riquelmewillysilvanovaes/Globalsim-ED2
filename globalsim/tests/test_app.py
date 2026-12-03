"""Testes das rotas Flask e da consulta integrada, com JSONs próprios (não mexe em arquivos/).

Inclui testes das Etapas 1, 2 e 3 (Rede, Grafo, Dijkstra, falhas)."""
import json
import re

import pytest

from app import criar_app


PAISES_TESTE = [
    {"codigo": "BR", "pais": "Brasil", "regiao": "América do Sul", "operadora": "Operadora BR", "tecnologia": "5G"},
    {"codigo": "IT", "pais": "Itália", "regiao": "Europa", "operadora": "Operadora IT", "tecnologia": "5G"},
    {"codigo": "JP", "pais": "Japão", "regiao": "Ásia", "operadora": "Operadora JP", "tecnologia": "5G"},
    {"codigo": "PT", "pais": "Portugal", "regiao": "Europa", "operadora": "Operadora PT", "tecnologia": "5G"},
    {"codigo": "FR", "pais": "França", "regiao": "Europa", "operadora": "Operadora FR", "tecnologia": "5G"},
    {"codigo": "ES", "pais": "Espanha", "regiao": "Europa", "operadora": "Operadora ES", "tecnologia": "5G"},
    {"codigo": "US", "pais": "Estados Unidos", "regiao": "América do Norte", "operadora": "Operadora US", "tecnologia": "5G"},
    {"codigo": "CA", "pais": "Canadá", "regiao": "América do Norte", "operadora": "Operadora CA", "tecnologia": "5G"},
    {"codigo": "AR", "pais": "Argentina", "regiao": "America do Sul", "operadora": "Operadora AR", "tecnologia": "5G"},
]

REDE_TESTE = {
    "posicoes": {"BR": [270,330], "US": [180,170], "PT": [450,190], "ES": [480,260],
                 "FR": [540,150], "IT": [630,220], "CA": [170,70], "JP": [850,130], "AR": [250,450]},
    "conexoes": [
        {"origem": "BR", "destino": "US", "latencia": 80, "ativa": True},
        {"origem": "BR", "destino": "PT", "latencia": 120, "ativa": True},
        {"origem": "PT", "destino": "ES", "latencia": 30, "ativa": True},
        {"origem": "PT", "destino": "FR", "latencia": 40, "ativa": True},
        {"origem": "FR", "destino": "IT", "latencia": 25, "ativa": True},
        {"origem": "US", "destino": "CA", "latencia": 20, "ativa": True},
        {"origem": "CA", "destino": "JP", "latencia": 110, "ativa": True},
        {"origem": "ES", "destino": "FR", "latencia": 35, "ativa": True},
        {"origem": "US", "destino": "PT", "latencia": 90, "ativa": True},
        {"origem": "BR", "destino": "AR", "latencia": 45, "ativa": True},
    ],
}


@pytest.fixture
def cliente_http(tmp_path):
    pacotes = [
        {"codigo": 102, "nome": "Europa Plus", "dados_gb": 10, "validade_dias": 30, "cobertura": "Europa"},
        {"codigo": 301, "nome": "Global", "dados_gb": 20, "validade_dias": 30, "cobertura": "Global"},
    ]
    clientes = [
        {"id": 58372, "nome": "Maria Silva", "email": "maria@email.com",
         "esim": "ESIM-83921", "pacote": 102, "status": "ativo"},
        {"id": 11111, "nome": "João Inativo", "email": "joao@email.com",
         "esim": "ESIM-11111", "pacote": 301, "status": "inativo"},
    ]
    for nome, dados in [("paises", PAISES_TESTE), ("pacotes", pacotes), ("clientes", clientes),
                         ("rede", REDE_TESTE)]:
        (tmp_path / f"{nome}.json").write_text(json.dumps(dados), encoding="utf-8")

    app = criar_app(
        caminho_paises=str(tmp_path / "paises.json"),
        caminho_clientes=str(tmp_path / "clientes.json"),
        caminho_pacotes=str(tmp_path / "pacotes.json"),
        caminho_rede=str(tmp_path / "rede.json"),
    )
    app.testing = True
    return app.test_client()


def pagina(resposta):
    return resposta.get_data(as_text=True)


# ========== Testes existentes (Etapas 1 e 2) ==========
@pytest.mark.parametrize("url", [
    "/", "/paises", "/paises/novo", "/cobertura?codigo=IT", "/metricas",
    "/clientes", "/clientes?pagina=abc", "/clientes/novo", "/clientes/58372",
    "/clientes/58372/editar", "/clientes/58372/esim", "/consulta",
    "/rede",
])
def test_paginas_abrem(cliente_http, url):
    assert cliente_http.get(url).status_code == 200


def test_detalhe_mostra_caminho_da_busca(cliente_http):
    html = pagina(cliente_http.get("/clientes/58372"))
    assert "Maria Silva" in html
    assert "buscar(58372)" in html
    assert "nós visitados" in html


def test_cliente_inexistente_redireciona(cliente_http):
    resposta = cliente_http.get("/clientes/99999", follow_redirects=True)
    assert "Cliente 99999 não encontrado" in pagina(resposta)


def test_buscar_por_id_redireciona(cliente_http):
    resposta = cliente_http.get("/clientes/buscar?id=58372")
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/clientes/58372")


def test_cadastro_segue_prg(cliente_http):
    resposta = cliente_http.post("/clientes/novo", data={
        "id": "22222", "nome": "Ana Costa", "email": "ana@email.com",
        "status": "ativo", "esim": "", "pacote": "",
    })
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/clientes/22222")
    html = pagina(cliente_http.get("/clientes/22222"))
    assert "Ana Costa" in html
    assert "cadastrado com sucesso" in html


def test_cadastro_invalido_reexibe_formulario(cliente_http):
    resposta = cliente_http.post("/clientes/novo", data={
        "id": "58372", "nome": "Duplicada", "email": "d@email.com", "status": "ativo",
    })
    assert resposta.status_code == 200
    html = pagina(resposta)
    assert "Já existe um cliente" in html
    assert "Duplicada" in html  # mantém o que foi digitado


def test_editar_e_associar_esim(cliente_http):
    resposta = cliente_http.post("/clientes/58372/editar", data={
        "nome": "Maria S. Silva", "email": "maria@email.com", "status": "suspenso",
    })
    assert resposta.status_code == 302
    resposta = cliente_http.post("/clientes/58372/esim", data={"esim": "ESIM-00001", "pacote": "301"})
    assert resposta.status_code == 302
    html = pagina(cliente_http.get("/clientes/58372"))
    assert "Maria S. Silva" in html and "ESIM-00001" in html and "Global" in html


def test_rotas_de_alteracao_nao_aceitam_get_para_alterar(cliente_http):
    # GET em editar/esim só mostra o formulário; nada muda
    cliente_http.get("/clientes/58372/editar?nome=Hacker")
    assert "Hacker" not in pagina(cliente_http.get("/clientes/58372"))


def test_consulta_integrada_ok(cliente_http):
    html = pagina(cliente_http.get("/consulta?cliente=58372&destino=it"))
    assert "buscar(58372)" in html
    assert 'buscar(&#34;IT&#34;)' in html or 'buscar("IT")' in html
    assert "Maria Silva" in html and "Itália" in html and "Europa Plus" in html


def test_consulta_pacote_nao_cobre(cliente_http):
    html = pagina(cliente_http.get("/consulta?cliente=58372&destino=JP"))
    assert "não cobre a região" in html


def test_consulta_cliente_inativo(cliente_http):
    html = pagina(cliente_http.get("/consulta?cliente=11111&destino=JP"))
    assert "inativo" in html


def test_consulta_erros(cliente_http):
    assert "Cliente 99999 não encontrado" in pagina(cliente_http.get("/consulta?cliente=99999&destino=IT"))
    assert "não é atendido" in pagina(cliente_http.get("/consulta?cliente=58372&destino=XX"))
    assert "número inteiro" in pagina(cliente_http.get("/consulta?cliente=abc&destino=IT"))


def test_metricas_mostram_arvore_b(cliente_http):
    html = pagina(cliente_http.get("/metricas"))
    assert "Métricas da Tabela Hash" in html
    assert "Métricas da Árvore B" in html
    assert "Nós por nível" in html


# ========== Testes da Etapa 3 (Rede) ==========
def test_rede_abre(cliente_http):
    html = pagina(cliente_http.get("/rede"))
    assert "Rede de Conexões" in html
    assert "BR" in html


def test_rede_post_falhar_segue_prg(cliente_http):
    resposta = cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    assert resposta.status_code == 302


def test_rede_post_restaurar_segue_prg(cliente_http):
    # Primeiro falha, depois restaura
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    resposta = cliente_http.post("/rede/conexoes/restaurar", data={"origem": "PT", "destino": "FR"})
    assert resposta.status_code == 302


def test_falhar_persiste_no_json(cliente_http, tmp_path):
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    # Verifica no JSON
    rede_json = json.loads((tmp_path / "rede.json").read_text(encoding="utf-8"))
    for con in rede_json["conexoes"]:
        if (con["origem"] == "PT" and con["destino"] == "FR") or \
           (con["origem"] == "FR" and con["destino"] == "PT"):
            assert con["ativa"] is False
            break
    else:
        pytest.fail("Conexão PT–FR não encontrada no JSON")


def test_restaurar_tudo_prg(cliente_http):
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    resposta = cliente_http.post("/rede/restaurar-tudo")
    assert resposta.status_code == 302


def test_get_em_rotas_post_retorna_405(cliente_http):
    for url in ["/rede/conexoes/nova", "/rede/conexoes/remover",
                "/rede/conexoes/falhar", "/rede/conexoes/restaurar",
                "/rede/falha-aleatoria", "/rede/restaurar-tudo"]:
        resposta = cliente_http.get(url)
        assert resposta.status_code == 405


def test_consulta_com_rota_normal(cliente_http):
    """Consulta integrada deve mostrar rota BR→PT→FR→IT (185 ms)."""
    html = pagina(cliente_http.get("/consulta?cliente=58372&destino=IT"))
    assert "185" in html
    assert "Portugal" in html or "PT" in html


def test_consulta_com_rota_alternativa(cliente_http):
    """Falhar PT–FR deve dar rota alternativa na consulta."""
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    html = pagina(cliente_http.get("/consulta?cliente=58372&destino=IT"))
    assert "210" in html or "alternativa" in html.lower()


def test_consulta_destino_inalcancavel(cliente_http):
    """Falhar PT–FR e ES–FR torna IT inalcançável."""
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "ES", "destino": "FR"})
    html = pagina(cliente_http.get("/consulta?cliente=58372&destino=IT"))
    assert "inalcançável" in html.lower() or "inalcanc" in html.lower()


def test_remover_pais_remove_arestas(cliente_http, tmp_path):
    """Remover um país deve remover suas arestas no grafo."""
    cliente_http.post("/paises/AR/remover")
    rede_json = json.loads((tmp_path / "rede.json").read_text(encoding="utf-8"))
    for con in rede_json["conexoes"]:
        assert con["origem"] != "AR" and con["destino"] != "AR"


def test_cadastrar_pais_adiciona_vertice(cliente_http):
    """Cadastrar um país novo adiciona vértice isolado ao grafo."""
    cliente_http.post("/paises/novo", data={
        "codigo": "DE", "pais": "Alemanha", "regiao": "Europa",
        "operadora": "Operadora DE", "tecnologia": "5G",
    })
    html = pagina(cliente_http.get("/rede"))
    assert "DE" in html


def test_nova_conexao_pais_fora_da_hash(cliente_http):
    """Não deve criar conexão para país que não está na hash."""
    resposta = cliente_http.post("/rede/conexoes/nova", data={
        "origem": "BR", "destino": "ZZ", "latencia": "50",
    }, follow_redirects=True)
    html = pagina(resposta)
    assert "não existe" in html.lower()


def test_nova_conexao_latencia_invalida(cliente_http):
    resposta = cliente_http.post("/rede/conexoes/nova", data={
        "origem": "BR", "destino": "IT", "latencia": "0",
    }, follow_redirects=True)
    html = pagina(resposta)
    assert "maior que zero" in html.lower()


def test_nova_conexao_duplicada(cliente_http):
    resposta = cliente_http.post("/rede/conexoes/nova", data={
        "origem": "BR", "destino": "US", "latencia": "50",
    }, follow_redirects=True)
    html = pagina(resposta)
    assert "já existe" in html.lower() or "duplicad" in html.lower()


def test_metricas_mostra_grafo(cliente_http):
    html = pagina(cliente_http.get("/metricas"))
    assert "Métricas do Grafo" in html
    assert "Vértices" in html


def test_rede_dijkstra(cliente_http):
    html = pagina(cliente_http.get("/rede?algoritmo=dijkstra&origem=BR&destino=IT"))
    assert "185" in html


def test_rede_bfs(cliente_http):
    html = pagina(cliente_http.get("/rede?algoritmo=bfs&origem=BR"))
    assert "BFS" in html.upper() or "bfs" in html


def test_rede_destaca_arestas_da_rota_dijkstra(cliente_http):
    html = pagina(cliente_http.get("/rede?algoritmo=dijkstra&origem=BR&destino=IT"))
    # BR → PT → FR → IT: três arestas destacadas no SVG
    assert html.count('class="aresta-rota"') == 3


def test_rede_destaca_rota_alternativa_apos_falha(cliente_http):
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    html = pagina(cliente_http.get("/rede?algoritmo=dijkstra&origem=BR&destino=IT"))
    # BR → PT → ES → FR → IT: quatro arestas destacadas
    assert html.count('class="aresta-rota"') == 4


def test_rede_mostra_ordem_de_visita_bfs(cliente_http):
    html = pagina(cliente_http.get("/rede?algoritmo=bfs&origem=BR"))
    # Todos os 9 vértices são alcançáveis e recebem o número da ordem de visita
    assert html.count('class="ordem-visita"') == 9
    assert re.search(r'class="ordem-visita" data-vertice="BR"[^>]*>1<', html)


def test_rede_mostra_ordem_de_visita_dfs(cliente_http):
    html = pagina(cliente_http.get("/rede?algoritmo=dfs&origem=BR"))
    assert html.count('class="ordem-visita"') == 9


def test_rede_destaca_vertices_de_pontes(cliente_http):
    html = pagina(cliente_http.get("/rede"))
    destacados = re.findall(r'class="vertice-ponte" data-vertice="(\w+)"', html)
    # Pontes da rede de teste: AR–BR, CA–JP, CA–US, FR–IT
    assert sorted(destacados) == ["AR", "BR", "CA", "FR", "IT", "JP", "US"]


def test_rede_mostra_mapa_de_fundo(cliente_http):
    html = pagina(cliente_http.get("/rede"))
    assert 'class="mapa-fundo"' in html
    assert "img/mapa_mundi.svg" in html
    resposta = cliente_http.get("/static/img/mapa_mundi.svg")
    assert resposta.status_code == 200
    assert b"<svg" in resposta.data


def dados_mapa(html):
    """Extrai o JSON que a página entrega ao Leaflet."""
    trecho = re.search(r'<script type="application/json" id="dados-mapa">(.*?)</script>', html, re.S)
    assert trecho, "bloco dados-mapa não encontrado"
    return json.loads(trecho.group(1))


def test_rede_tem_aba_do_mapa_leaflet(cliente_http):
    html = pagina(cliente_http.get("/rede"))
    assert 'id="mapa-leaflet"' in html
    assert "leaflet@1.9.4/dist/leaflet.js" in html
    assert 'integrity="sha256-' in html
    mapa = dados_mapa(html)
    assert len(mapa["vertices"]) == 9          # os 9 países de teste têm coordenada
    assert len(mapa["arestas"]) == 10
    assert mapa["sem_coordenadas"] == []


def test_mapa_marca_rota_do_dijkstra(cliente_http):
    mapa = dados_mapa(pagina(cliente_http.get("/rede?algoritmo=dijkstra&origem=BR&destino=IT")))
    rota = sorted(tuple(sorted((a["a"], a["b"]))) for a in mapa["arestas"] if a["na_rota"])
    assert rota == [("BR", "PT"), ("FR", "IT"), ("FR", "PT")]
    na_rota = sorted(v["codigo"] for v in mapa["vertices"] if v["na_rota"])
    assert na_rota == ["BR", "FR", "IT", "PT"]


def test_mapa_mostra_ordem_bfs(cliente_http):
    mapa = dados_mapa(pagina(cliente_http.get("/rede?algoritmo=bfs&origem=BR")))
    ordem = {v["codigo"]: v["ordem_visita"] for v in mapa["vertices"]}
    assert ordem["BR"] == 1
    assert sorted(ordem.values()) == list(range(1, 10))


def test_mapa_mostra_conexao_em_falha(cliente_http):
    cliente_http.post("/rede/conexoes/falhar", data={"origem": "PT", "destino": "FR"})
    mapa = dados_mapa(pagina(cliente_http.get("/rede")))
    estado = {tuple(sorted((a["a"], a["b"]))): a["ativa"] for a in mapa["arestas"]}
    assert estado[("FR", "PT")] is False
    assert estado[("BR", "PT")] is True


def test_mapa_lista_pais_sem_coordenada(cliente_http):
    cliente_http.post("/paises/novo", data={
        "codigo": "ZZ", "pais": "Zelândia", "regiao": "Oceania",
        "operadora": "Operadora ZZ", "tecnologia": "5G",
    })
    html = pagina(cliente_http.get("/rede"))
    mapa = dados_mapa(html)
    assert mapa["sem_coordenadas"] == ["ZZ"]
    assert "ZZ" not in [v["codigo"] for v in mapa["vertices"]]
    assert "Sem coordenadas, fora do mapa: ZZ" in html


def test_falha_aleatoria(cliente_http):
    resposta = cliente_http.post("/rede/falha-aleatoria", data={"n": "2"})
    assert resposta.status_code == 302
