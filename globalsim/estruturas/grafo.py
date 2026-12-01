"""
Grafo ponderado não direcionado por lista de adjacência (Etapa 3).

Representação com listas paralelas:
  _vertices:   list[str]           — códigos dos países (ex.: "BR", "IT")
  _adjacencia: list[list[tuple]]   — cada posição i guarda a lista de vizinhos
               do vértice _vertices[i], como tuplas (indice_vizinho, latencia, ativa).

A busca do índice de um código é uma varredura linear simples (self._indice).
Isso é aceitável porque o grafo é pequeno (< 30 vértices); com milhares de
vértices usaríamos um mapa, mas aqui a simplicidade é mais importante.

IMPORTANTE: este módulo NÃO importa Flask. Toda integração com a web fica
em servicos/rede_service.py e app.py.
"""
import random
import time

from estruturas.heap_min import HeapMin

# Valor "infinito" para o Dijkstra (qualquer soma de latências reais será menor)
_INFINITO = float("inf")


class Grafo:
    """Grafo ponderado, não direcionado, com suporte a falhas de conexão."""

    def __init__(self):
        self._vertices = []       # list[str] — códigos
        self._adjacencia = []     # list[list[tuple]] — vizinhos de cada vértice
        # Cada tupla na lista de adjacência: (indice_vizinho, latencia, ativa)
        # onde ativa é um bool que indica se a aresta está operacional.

        # contadores de instrumentação
        self._total_falhas = 0
        self._total_restauracoes = 0
        # métricas da última execução de cada algoritmo
        self._ultima_bfs = {}
        self._ultima_dfs = {}
        self._ultima_dijkstra = {}

    # ---------- índice do vértice (varredura linear) ----------
    def _indice(self, codigo: str) -> int:
        """Retorna o índice do código na lista de vértices, ou -1 se não existe.

        Varredura linear: O(V). É proposital — o grafo tem menos de 30 vértices,
        e uma estrutura de mapa seria mais complexa sem ganho visível.
        """
        for i in range(len(self._vertices)):
            if self._vertices[i] == codigo:
                return i
        return -1

    # ========== vértices ==========
    def adicionar_vertice(self, codigo: str) -> bool:
        """Adiciona um vértice. Retorna False se já existe."""
        if self._indice(codigo) != -1:
            return False
        self._vertices.append(codigo)
        self._adjacencia.append([])
        return True

    def remover_vertice(self, codigo: str) -> bool:
        """Remove o vértice e todas as suas arestas. False se não existe."""
        idx = self._indice(codigo)
        if idx == -1:
            return False
        # Remove todas as referências a esse vértice nas listas de adjacência
        # de outros vértices, e ajusta os índices que são maiores que idx.
        for i in range(len(self._adjacencia)):
            if i == idx:
                continue
            nova_lista = []
            for vizinho, lat, ativa in self._adjacencia[i]:
                if vizinho == idx:
                    continue  # remove aresta que aponta para o vértice removido
                # Se o vizinho tem índice maior que idx, seu índice diminui em 1
                novo_vizinho = vizinho if vizinho < idx else vizinho - 1
                nova_lista.append((novo_vizinho, lat, ativa))
            self._adjacencia[i] = nova_lista
        # Remove o vértice e sua lista de adjacência
        self._vertices.pop(idx)
        self._adjacencia.pop(idx)
        return True

    def tem_vertice(self, codigo: str) -> bool:
        return self._indice(codigo) != -1

    def vertices(self) -> list:
        """Lista de códigos dos vértices (cópia)."""
        return list(self._vertices)

    # ========== arestas ==========
    def adicionar_aresta(self, a: str, b: str, latencia: float, ativa: bool = True) -> bool:
        """Adiciona uma aresta não direcionada entre a e b.

        Rejeita: vértice inexistente, laço (a==b), latência <= 0, aresta duplicada.
        Retorna True se adicionou, False caso contrário.
        """
        if a == b:
            return False
        if latencia <= 0:
            return False
        idx_a = self._indice(a)
        idx_b = self._indice(b)
        if idx_a == -1 or idx_b == -1:
            return False
        # Verifica duplicada
        for vizinho, _, _ in self._adjacencia[idx_a]:
            if vizinho == idx_b:
                return False
        self._adjacencia[idx_a].append((idx_b, latencia, ativa))
        self._adjacencia[idx_b].append((idx_a, latencia, ativa))
        return True

    def remover_aresta(self, a: str, b: str) -> bool:
        """Remove a aresta entre a e b (nos dois sentidos). False se não existe."""
        idx_a = self._indice(a)
        idx_b = self._indice(b)
        if idx_a == -1 or idx_b == -1:
            return False
        removeu = False
        nova_a = []
        for vizinho, lat, ativa in self._adjacencia[idx_a]:
            if vizinho == idx_b:
                removeu = True
            else:
                nova_a.append((vizinho, lat, ativa))
        self._adjacencia[idx_a] = nova_a
        nova_b = []
        for vizinho, lat, ativa in self._adjacencia[idx_b]:
            if vizinho == idx_a:
                pass  # remove
            else:
                nova_b.append((vizinho, lat, ativa))
        self._adjacencia[idx_b] = nova_b
        return removeu

    def arestas(self) -> list:
        """Lista de arestas únicas: (codigo_a, codigo_b, latencia, ativa).

        Cada aresta aparece uma vez (a < b em termos de índice).
        """
        resultado = []
        for i in range(len(self._vertices)):
            for vizinho, lat, ativa in self._adjacencia[i]:
                if vizinho > i:  # cada aresta só uma vez
                    resultado.append((self._vertices[i], self._vertices[vizinho], lat, ativa))
        return resultado

    def obter_aresta(self, a: str, b: str):
        """Retorna (latencia, ativa) da aresta entre a e b, ou None se não existe."""
        idx_a = self._indice(a)
        idx_b = self._indice(b)
        if idx_a == -1 or idx_b == -1:
            return None
        for vizinho, lat, ativa in self._adjacencia[idx_a]:
            if vizinho == idx_b:
                return (lat, ativa)
        return None

    # ========== vizinhos ativos ==========
    def vizinhos_ativos(self, v: str, ignorar_falhas: bool = False) -> list:
        """Vizinhos do vértice v que têm aresta ativa (ou todas, se ignorar_falhas=True).

        Este é o ÚNICO iterador que BFS, DFS, Dijkstra e esta_conectado usam.
        Assim, basta alterar aqui para mudar o comportamento de todos os algoritmos
        em relação a falhas.

        Retorna lista de (codigo_vizinho, latencia), em ordem alfabética do código,
        para garantir determinismo nos percursos.
        """
        idx = self._indice(v)
        if idx == -1:
            return []
        resultado = []
        for vizinho, lat, ativa in self._adjacencia[idx]:
            if ignorar_falhas or ativa:
                resultado.append((self._vertices[vizinho], lat))
        # Ordena por código do vizinho para determinismo
        resultado.sort(key=lambda par: par[0])
        return resultado

    # ========== falhas e restaurações ==========
    def falhar_conexao(self, a: str, b: str) -> bool:
        """Marca a aresta a-b como inativa. Retorna False se não existe ou já inativa."""
        return self._definir_estado_aresta(a, b, False)

    def restaurar_conexao(self, a: str, b: str) -> bool:
        """Marca a aresta a-b como ativa. Retorna False se não existe ou já ativa."""
        return self._definir_estado_aresta(a, b, True)

    def _definir_estado_aresta(self, a: str, b: str, novo_estado: bool) -> bool:
        """Altera o estado (ativa/inativa) de uma aresta nos dois sentidos."""
        idx_a = self._indice(a)
        idx_b = self._indice(b)
        if idx_a == -1 or idx_b == -1:
            return False
        alterou = False
        # Atualiza em ambos os sentidos
        for lado, idx_este, idx_outro in [(self._adjacencia[idx_a], idx_a, idx_b),
                                           (self._adjacencia[idx_b], idx_b, idx_a)]:
            for pos in range(len(lado)):
                vizinho, lat, ativa = lado[pos]
                if vizinho == idx_outro and ativa != novo_estado:
                    lado[pos] = (vizinho, lat, novo_estado)
                    alterou = True
        if alterou:
            if novo_estado:
                self._total_restauracoes += 1
            else:
                self._total_falhas += 1
        return alterou

    def restaurar_todas(self) -> int:
        """Restaura todas as arestas inativas. Retorna a quantidade restaurada."""
        quantidade = 0
        for i in range(len(self._adjacencia)):
            for pos in range(len(self._adjacencia[i])):
                vizinho, lat, ativa = self._adjacencia[i][pos]
                if not ativa:
                    self._adjacencia[i][pos] = (vizinho, lat, True)
                    quantidade += 1
        # Cada aresta é contada nos dois sentidos, então divide por 2
        restauradas = quantidade // 2
        self._total_restauracoes += restauradas
        return restauradas

    def falhar_aleatoria(self, n: int, seed=None) -> list:
        """Desativa n conexões ativas aleatoriamente. Retorna lista de (a, b) falhadas.

        Usa random.Random(seed) para reprodutibilidade nos testes.
        """
        ativas = []
        for a, b, lat, ativa in self.arestas():
            if ativa:
                ativas.append((a, b))
        rng = random.Random(seed)
        n = min(n, len(ativas))
        rng.shuffle(ativas)
        selecionadas = ativas[:n]
        for a, b in selecionadas:
            self.falhar_conexao(a, b)
        return selecionadas

    def falhar_vertice(self, v: str) -> int:
        """Desativa todas as arestas do vértice v. Retorna quantas foram desativadas."""
        idx = self._indice(v)
        if idx == -1:
            return 0
        quantidade = 0
        for pos in range(len(self._adjacencia[idx])):
            vizinho, lat, ativa = self._adjacencia[idx][pos]
            if ativa:
                self._adjacencia[idx][pos] = (vizinho, lat, False)
                # Desativa no outro sentido também
                for pos2 in range(len(self._adjacencia[vizinho])):
                    v2, lat2, ativa2 = self._adjacencia[vizinho][pos2]
                    if v2 == idx and ativa2:
                        self._adjacencia[vizinho][pos2] = (v2, lat2, False)
                quantidade += 1
                self._total_falhas += 1
        return quantidade

    def restaurar_vertice(self, v: str) -> int:
        """Restaura todas as arestas do vértice v. Retorna quantas foram restauradas."""
        idx = self._indice(v)
        if idx == -1:
            return 0
        quantidade = 0
        for pos in range(len(self._adjacencia[idx])):
            vizinho, lat, ativa = self._adjacencia[idx][pos]
            if not ativa:
                self._adjacencia[idx][pos] = (vizinho, lat, True)
                # Restaura no outro sentido
                for pos2 in range(len(self._adjacencia[vizinho])):
                    v2, lat2, ativa2 = self._adjacencia[vizinho][pos2]
                    if v2 == idx and not ativa2:
                        self._adjacencia[vizinho][pos2] = (v2, lat2, True)
                quantidade += 1
                self._total_restauracoes += 1
        return quantidade

    # ========== BFS ==========
    def bfs(self, origem: str) -> list:
        """Busca em largura a partir de origem. Retorna lista de dicts com
        'vertice', 'nivel' e 'pai' para cada vértice visitado.

        Fila implementada com lista + índice de cabeça (sem deque, conforme exigido).
        Ordem determinística: vizinhos em ordem alfabética (via vizinhos_ativos).
        """
        if self._indice(origem) == -1:
            self._ultima_bfs = {"origem": origem, "visitados": 0}
            return []

        visitados_set = []  # lista de códigos já visitados (varredura linear, grafo pequeno)
        resultado = []
        # Fila: lista de (codigo, nivel, pai). Índice de cabeça para simular dequeue.
        fila = [(origem, 0, None)]
        cabeca = 0
        visitados_set.append(origem)

        while cabeca < len(fila):
            atual, nivel, pai = fila[cabeca]
            cabeca += 1
            resultado.append({"vertice": atual, "nivel": nivel, "pai": pai})
            for vizinho, _ in self.vizinhos_ativos(atual):
                if vizinho not in visitados_set:
                    visitados_set.append(vizinho)
                    fila.append((vizinho, nivel + 1, atual))

        self._ultima_bfs = {
            "origem": origem,
            "visitados": len(resultado),
        }
        return resultado

    # ========== DFS ==========
    def dfs(self, origem: str) -> list:
        """Busca em profundidade iterativa a partir de origem.

        Usa uma pilha (lista com append/pop — LIFO). Retorna lista de dicts
        com 'vertice' e 'pai'. Para manter a ordem determinística (vizinhos
        em ordem alfabética), os vizinhos são empilhados em ordem reversa.
        """
        if self._indice(origem) == -1:
            self._ultima_dfs = {"origem": origem, "visitados": 0}
            return []

        visitados_set = []
        resultado = []
        # Pilha: lista de (codigo, pai)
        pilha = [(origem, None)]

        while len(pilha) > 0:
            atual, pai = pilha.pop()
            if atual in visitados_set:
                continue
            visitados_set.append(atual)
            resultado.append({"vertice": atual, "pai": pai})
            # Empilha vizinhos em ordem reversa para que o menor saia primeiro
            vizinhos = self.vizinhos_ativos(atual)
            for i in range(len(vizinhos) - 1, -1, -1):
                vizinho, _ = vizinhos[i]
                if vizinho not in visitados_set:
                    pilha.append((vizinho, atual))

        self._ultima_dfs = {
            "origem": origem,
            "visitados": len(resultado),
        }
        return resultado

    # ========== Dijkstra ==========
    def dijkstra(self, origem: str, destino: str, ignorar_falhas: bool = False):
        """Menor caminho de origem a destino pelo algoritmo de Dijkstra.

        Usa a HeapMin própria (estruturas/heap_min.py) como fila de prioridade.

        Retorna (caminho, custo) onde caminho é uma lista de códigos e custo é
        a latência total, ou None se o destino é inalcançável.

        Caso especial: origem == destino retorna ([origem], 0).

        O algoritmo:
        1. Inicializa dist[v] = infinito para todos, exceto dist[origem] = 0.
        2. Insere (0, origem) no heap.
        3. Enquanto o heap não estiver vazio:
           a. Extrai o vértice u com menor distância.
           b. Se u é o destino, terminamos.
           c. Para cada vizinho v ativo de u:
              - RELAXAMENTO: se dist[u] + peso(u,v) < dist[v],
                atualiza dist[v] e insere (nova_dist, v) no heap.
                O predecessor de v passa a ser u.
                (Usamos inserção "lazy": o heap pode ter entradas obsoletas;
                 ao extrair, ignoramos vértices já processados.)
        4. Reconstrói o caminho a partir dos predecessores.
        """
        inicio = time.perf_counter()
        idx_orig = self._indice(origem)
        idx_dest = self._indice(destino)

        if idx_orig == -1 or idx_dest == -1:
            self._ultima_dijkstra = {
                "origem": origem, "destino": destino,
                "vertices_relaxados": 0, "arestas_relaxadas": 0,
                "tamanho_max_heap": 0, "tempo_ms": 0,
            }
            return None

        if origem == destino:
            self._ultima_dijkstra = {
                "origem": origem, "destino": destino,
                "vertices_relaxados": 0, "arestas_relaxadas": 0,
                "tamanho_max_heap": 0, "tempo_ms": 0,
            }
            return ([origem], 0)

        n = len(self._vertices)
        # Distâncias e predecessores — usam lista indexada pela posição do vértice
        dist = [_INFINITO] * n
        pred = [-1] * n
        dist[idx_orig] = 0

        heap = HeapMin()
        heap.inserir(0, idx_orig)
        tamanho_max_heap = 1

        processados = [False] * n
        vertices_relaxados = 0
        arestas_relaxadas = 0

        while not heap.vazio():
            dist_u, u = heap.extrair_minimo()
            if processados[u]:
                # Entrada obsoleta no heap (inserção lazy): ignorar.
                continue
            processados[u] = True
            vertices_relaxados += 1

            if u == idx_dest:
                break  # encontrou o destino

            # Examina vizinhos ativos de u
            for vizinho_cod, peso in self.vizinhos_ativos(self._vertices[u], ignorar_falhas):
                v = self._indice(vizinho_cod)
                if processados[v]:
                    continue
                nova_dist = dist_u + peso
                # RELAXAMENTO: se encontramos um caminho mais curto até v,
                # atualizamos a distância e o predecessor.
                if nova_dist < dist[v]:
                    dist[v] = nova_dist
                    pred[v] = u
                    heap.inserir(nova_dist, v)
                    arestas_relaxadas += 1
                    if len(heap) > tamanho_max_heap:
                        tamanho_max_heap = len(heap)

        fim = time.perf_counter()
        tempo_ms = round((fim - inicio) * 1000, 3)

        self._ultima_dijkstra = {
            "origem": origem,
            "destino": destino,
            "vertices_relaxados": vertices_relaxados,
            "arestas_relaxadas": arestas_relaxadas,
            "tamanho_max_heap": tamanho_max_heap,
            "tempo_ms": tempo_ms,
        }

        # Se o destino não foi alcançado
        if dist[idx_dest] == _INFINITO:
            return None

        # Reconstrói o caminho percorrendo os predecessores de trás para frente
        caminho_indices = []
        atual = idx_dest
        while atual != -1:
            caminho_indices.append(atual)
            atual = pred[atual]
        caminho_indices.reverse()
        caminho = [self._vertices[i] for i in caminho_indices]
        return (caminho, dist[idx_dest])

    # ========== conectividade ==========
    def esta_conectado(self, a: str, b: str) -> bool:
        """Verifica se existe caminho entre a e b (via BFS sobre arestas ativas)."""
        alcancaveis = self.componente_alcancavel(a)
        return b in alcancaveis

    def componente_alcancavel(self, origem: str) -> list:
        """Códigos dos vértices alcançáveis a partir de origem (BFS, arestas ativas).

        Resultado inclui a própria origem (se ela existir no grafo).
        """
        visitados = self.bfs(origem)
        return [v["vertice"] for v in visitados]

    # ========== pontes (conexões críticas) — Tarjan ==========
    def pontes(self) -> list:
        """Conexões críticas (pontes) no grafo, considerando apenas arestas ativas.

        Uma ponte é uma aresta cuja remoção desconecta o grafo (ou aumenta o
        número de componentes). Usamos o algoritmo baseado em DFS com os vetores
        disc[] (ordem de descoberta) e low[] (menor disc[] alcançável via
        subárvore + uma back edge).

        A aresta (u, v) é ponte quando low[v] > disc[u]: ou seja, nenhum vértice
        na subárvore de v consegue "voltar" a u ou a um ancestral de u.

        Implementação iterativa para evitar estouro de pilha em grafos maiores.
        Para tratar arestas paralelas corretamente, rastreamos a aresta pelo
        índice na lista de adjacência do pai, não apenas pelo vértice pai.
        """
        n = len(self._vertices)
        if n == 0:
            return []

        disc = [-1] * n
        low = [-1] * n
        resultado = []
        relogio = [0]  # lista para mutabilidade dentro da closure

        # Percorre todos os componentes (o grafo pode ser desconexo)
        for inicio in range(n):
            if disc[inicio] != -1:
                continue

            # Pilha: (vertice, indice_na_adj, pai_indice, aresta_pai_pos)
            # aresta_pai_pos é o índice na lista de adjacência do pai que levou a este vértice
            # (-1 para a raiz). Usamos para evitar confundir a aresta de ida com a de volta.
            disc[inicio] = relogio[0]
            low[inicio] = relogio[0]
            relogio[0] += 1
            pilha = [(inicio, 0, -1, -1)]

            while len(pilha) > 0:
                u, adj_idx, pai, aresta_pai = pilha[-1]

                # Filtra vizinhos ativos
                vizinhos_u = []
                for pos in range(len(self._adjacencia[u])):
                    vizinho, lat, ativa = self._adjacencia[u][pos]
                    if ativa:
                        vizinhos_u.append((vizinho, pos))

                if adj_idx < len(vizinhos_u):
                    v, pos_aresta = vizinhos_u[adj_idx]
                    # Avança o índice para a próxima chamada
                    pilha[-1] = (u, adj_idx + 1, pai, aresta_pai)

                    if disc[v] == -1:
                        # Árvore: v ainda não foi visitado
                        disc[v] = relogio[0]
                        low[v] = relogio[0]
                        relogio[0] += 1
                        pilha.append((v, 0, u, pos_aresta))
                    else:
                        # Back edge: v já foi visitado.
                        # Para não "voltar" pela mesma aresta de ida (que nos trouxe a u),
                        # verificamos se esta é a aresta do pai pelo índice na adjacência.
                        # Em grafo não direcionado, a aresta (pai -> u) está em adj[pai][aresta_pai]
                        # e a aresta (u -> pai) está em adj[u][pos_aresta]. Precisamos verificar
                        # se pos_aresta é a aresta recíproca de aresta_pai.
                        # Simplificação: se v == pai, checamos se pos_aresta corresponde à
                        # aresta pai. Mas como não há arestas paralelas (adicionar_aresta rejeita
                        # duplicatas), basta checar v != pai.
                        if v != pai:
                            if disc[v] < low[u]:
                                low[u] = disc[v]
                else:
                    # Todos os vizinhos de u foram processados; volta para o pai
                    pilha.pop()
                    if len(pilha) > 0:
                        pai_frame = pilha[-1]
                        p = pai_frame[0]
                        # Atualiza low do pai: low[p] = min(low[p], low[u])
                        if low[u] < low[p]:
                            low[p] = low[u]
                        # Verifica se a aresta (p, u) é ponte:
                        # low[u] > disc[p] significa que u e sua subárvore não conseguem
                        # alcançar p ou algo acima dele sem passar pela aresta (p, u).
                        if low[u] > disc[p]:
                            ca = self._vertices[p]
                            cb = self._vertices[u]
                            # Normaliza a ordem para consistência
                            if ca > cb:
                                ca, cb = cb, ca
                            resultado.append((ca, cb))

        # Ordena para consistência (testes e exibição)
        resultado.sort()
        return resultado

    # ========== instrumentação ==========
    def metricas(self) -> dict:
        """Métricas da estrutura para a página de instrumentação."""
        total_arestas = 0
        ativas = 0
        inativas = 0
        soma_graus = 0
        for i in range(len(self._adjacencia)):
            for vizinho, lat, ativa_flag in self._adjacencia[i]:
                total_arestas += 1
                if ativa_flag:
                    ativas += 1
                else:
                    inativas += 1
            soma_graus += len(self._adjacencia[i])

        # Cada aresta é contada duas vezes (uma em cada sentido)
        total_unicas = total_arestas // 2
        ativas_unicas = ativas // 2
        inativas_unicas = inativas // 2
        n = len(self._vertices)
        grau_medio = round(soma_graus / n, 2) if n > 0 else 0

        return {
            "vertices": n,
            "arestas_total": total_unicas,
            "arestas_ativas": ativas_unicas,
            "arestas_inativas": inativas_unicas,
            "grau_medio": grau_medio,
            "total_falhas": self._total_falhas,
            "total_restauracoes": self._total_restauracoes,
            "ultima_bfs": dict(self._ultima_bfs),
            "ultima_dfs": dict(self._ultima_dfs),
            "ultima_dijkstra": dict(self._ultima_dijkstra),
        }
