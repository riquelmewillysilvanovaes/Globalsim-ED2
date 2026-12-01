"""Testes do Grafo (Etapa 3): BFS, DFS, Dijkstra, falhas, pontes."""
import pytest

from estruturas.grafo import Grafo


def _criar_rede_padrao():
    """Cria o grafo da rede do enunciado (com as 3 arestas extras)."""
    g = Grafo()
    for v in ["BR", "US", "PT", "ES", "FR", "IT", "CA", "JP", "AR"]:
        g.adicionar_vertice(v)
    # 7 do enunciado + 3 extras
    arestas = [
        ("BR", "US", 80), ("BR", "PT", 120), ("PT", "ES", 30), ("PT", "FR", 40),
        ("FR", "IT", 25), ("US", "CA", 20), ("CA", "JP", 110),
        ("ES", "FR", 35), ("US", "PT", 90), ("BR", "AR", 45),
    ]
    for a, b, lat in arestas:
        g.adicionar_aresta(a, b, lat)
    return g


# ========== Vértices e arestas ==========
def test_adicionar_vertice():
    g = Grafo()
    assert g.adicionar_vertice("BR")
    assert g.tem_vertice("BR")
    assert not g.adicionar_vertice("BR")  # duplicado


def test_remover_vertice():
    g = Grafo()
    g.adicionar_vertice("BR")
    g.adicionar_vertice("US")
    g.adicionar_aresta("BR", "US", 80)
    assert g.remover_vertice("BR")
    assert not g.tem_vertice("BR")
    assert g.arestas() == []  # aresta removida junto


def test_adicionar_aresta_rejeicoes():
    g = Grafo()
    g.adicionar_vertice("BR")
    g.adicionar_vertice("US")
    assert g.adicionar_aresta("BR", "US", 80)
    # Duplicada
    assert not g.adicionar_aresta("BR", "US", 80)
    assert not g.adicionar_aresta("US", "BR", 80)
    # Laço
    assert not g.adicionar_aresta("BR", "BR", 10)
    # Latência inválida
    assert not g.adicionar_aresta("BR", "US", 0)
    assert not g.adicionar_aresta("BR", "US", -5)
    # Vértice inexistente
    assert not g.adicionar_aresta("BR", "XX", 10)


# ========== BFS ==========
def test_bfs_ordem_deterministica():
    g = _criar_rede_padrao()
    visitados = g.bfs("BR")
    ordem = [v["vertice"] for v in visitados]
    # BR -> vizinhos em ordem alfa: AR, PT, US -> depois os vizinhos desses etc.
    assert ordem[0] == "BR"
    assert set(ordem) == {"BR", "US", "PT", "ES", "FR", "IT", "CA", "JP", "AR"}


def test_bfs_vertice_inexistente():
    g = _criar_rede_padrao()
    assert g.bfs("XX") == []


def test_bfs_vertice_isolado():
    g = Grafo()
    g.adicionar_vertice("ZZ")
    visitados = g.bfs("ZZ")
    assert len(visitados) == 1
    assert visitados[0]["vertice"] == "ZZ"


# ========== DFS ==========
def test_dfs_ordem_deterministica():
    g = _criar_rede_padrao()
    visitados = g.dfs("BR")
    ordem = [v["vertice"] for v in visitados]
    assert ordem[0] == "BR"
    assert set(ordem) == {"BR", "US", "PT", "ES", "FR", "IT", "CA", "JP", "AR"}


def test_dfs_vertice_inexistente():
    g = _criar_rede_padrao()
    assert g.dfs("XX") == []


# ========== Dijkstra ==========
def test_dijkstra_br_it_185():
    g = _criar_rede_padrao()
    resultado = g.dijkstra("BR", "IT")
    assert resultado is not None
    caminho, custo = resultado
    assert caminho == ["BR", "PT", "FR", "IT"]
    assert custo == 185


def test_dijkstra_br_jp_210():
    g = _criar_rede_padrao()
    resultado = g.dijkstra("BR", "JP")
    assert resultado is not None
    caminho, custo = resultado
    assert caminho == ["BR", "US", "CA", "JP"]
    assert custo == 210


def test_dijkstra_origem_igual_destino():
    g = _criar_rede_padrao()
    resultado = g.dijkstra("BR", "BR")
    assert resultado is not None
    caminho, custo = resultado
    assert caminho == ["BR"]
    assert custo == 0


def test_dijkstra_inalcancavel():
    g = Grafo()
    g.adicionar_vertice("A")
    g.adicionar_vertice("B")
    # Sem aresta entre eles
    assert g.dijkstra("A", "B") is None


def test_dijkstra_vertice_inexistente():
    g = _criar_rede_padrao()
    assert g.dijkstra("BR", "XX") is None
    assert g.dijkstra("XX", "BR") is None


# ========== Falhas e restaurações ==========
def test_falhar_e_restaurar():
    g = _criar_rede_padrao()
    assert g.falhar_conexao("PT", "FR")
    aresta = g.obter_aresta("PT", "FR")
    assert aresta[1] is False  # inativa
    assert g.restaurar_conexao("PT", "FR")
    aresta = g.obter_aresta("PT", "FR")
    assert aresta[1] is True  # ativa novamente


def test_vizinhos_ativos_ignora_inativas():
    g = _criar_rede_padrao()
    g.falhar_conexao("BR", "US")
    vizinhos = g.vizinhos_ativos("BR")
    codigos = [v[0] for v in vizinhos]
    assert "US" not in codigos
    # Com ignorar_falhas=True, US aparece
    vizinhos_todos = g.vizinhos_ativos("BR", ignorar_falhas=True)
    codigos_todos = [v[0] for v in vizinhos_todos]
    assert "US" in codigos_todos


def test_restaurar_todas():
    g = _criar_rede_padrao()
    g.falhar_conexao("BR", "US")
    g.falhar_conexao("PT", "FR")
    qtd = g.restaurar_todas()
    assert qtd == 2
    # Todas ativas agora
    for _, _, _, ativa in g.arestas():
        assert ativa


def test_falhar_aleatoria_reproduzivel():
    g = _criar_rede_padrao()
    falhadas1 = g.falhar_aleatoria(2, seed=42)
    g.restaurar_todas()
    falhadas2 = g.falhar_aleatoria(2, seed=42)
    assert falhadas1 == falhadas2


# ========== Cenário de demonstração: 185 → 210 → inalcançável → 185 ==========
def test_cenario_demonstracao_completo():
    g = _criar_rede_padrao()

    # 1. Rede normal: BR→IT = 185
    r = g.dijkstra("BR", "IT")
    assert r == (["BR", "PT", "FR", "IT"], 185)

    # 2. Falhar PT–FR → rota via ES–FR: 210
    g.falhar_conexao("PT", "FR")
    r = g.dijkstra("BR", "IT")
    assert r is not None
    assert r == (["BR", "PT", "ES", "FR", "IT"], 210)

    # 3. Falhar ES–FR também → IT inalcançável a partir de BR
    g.falhar_conexao("ES", "FR")
    r = g.dijkstra("BR", "IT")
    assert r is None
    # BFS a partir de BR não contém IT nem FR
    comp = g.componente_alcancavel("BR")
    assert "IT" not in comp
    assert "FR" not in comp

    # 4. Restaurar tudo → volta a 185
    g.restaurar_todas()
    r = g.dijkstra("BR", "IT")
    assert r == (["BR", "PT", "FR", "IT"], 185)


def test_falhar_br_pt_dijkstra_br_it_235():
    """Falhar BR–PT → dijkstra("BR","IT") = BR→US→PT→FR→IT, 235."""
    g = _criar_rede_padrao()
    g.falhar_conexao("BR", "PT")
    r = g.dijkstra("BR", "IT")
    assert r is not None
    assert r == (["BR", "US", "PT", "FR", "IT"], 235)


# ========== Pontes (conexões críticas) ==========
def test_pontes_arvore():
    """Numa árvore (grafo sem ciclos), toda aresta é ponte."""
    g = Grafo()
    for v in ["A", "B", "C", "D"]:
        g.adicionar_vertice(v)
    g.adicionar_aresta("A", "B", 1)
    g.adicionar_aresta("B", "C", 1)
    g.adicionar_aresta("C", "D", 1)
    p = g.pontes()
    assert len(p) == 3
    assert ("A", "B") in p
    assert ("B", "C") in p
    assert ("C", "D") in p


def test_pontes_com_ciclo():
    """Com um ciclo A-B-C-A, nenhuma dessas 3 é ponte. D-C é ponte."""
    g = Grafo()
    for v in ["A", "B", "C", "D"]:
        g.adicionar_vertice(v)
    g.adicionar_aresta("A", "B", 1)
    g.adicionar_aresta("B", "C", 1)
    g.adicionar_aresta("A", "C", 1)
    g.adicionar_aresta("C", "D", 1)
    p = g.pontes()
    assert ("C", "D") in p
    assert ("A", "B") not in p
    assert ("B", "C") not in p
    assert ("A", "C") not in p


def test_pontes_rede_com_redundancia():
    """Na rede padrão, as arestas ES–FR e US–PT criam ciclos, reduzindo pontes."""
    g = _criar_rede_padrao()
    p = g.pontes()
    # FR–IT continua sendo ponte (único caminho para IT)
    assert ("FR", "IT") in p
    # BR–AR é ponte (AR só se liga a BR)
    assert ("AR", "BR") in p or ("BR", "AR") in p
    # PT–FR NÃO é ponte (ES–FR cria alternativa)
    assert ("FR", "PT") not in p and ("PT", "FR") not in p


# ========== Grafo desconexo ==========
def test_grafo_desconexo():
    g = Grafo()
    g.adicionar_vertice("A")
    g.adicionar_vertice("B")
    g.adicionar_vertice("C")
    g.adicionar_aresta("A", "B", 10)
    # C é isolado
    assert not g.esta_conectado("A", "C")
    assert g.dijkstra("A", "C") is None
    comp = g.componente_alcancavel("A")
    assert "C" not in comp
    assert "A" in comp and "B" in comp


# ========== Métricas ==========
def test_metricas():
    g = _criar_rede_padrao()
    m = g.metricas()
    assert m["vertices"] == 9
    assert m["arestas_total"] == 10
    assert m["arestas_ativas"] == 10
    assert m["arestas_inativas"] == 0
