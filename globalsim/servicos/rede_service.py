"""
Camada de serviço da rede de conexões (Etapa 3).

Administra o grafo de conexões entre países: carrega e salva o estado em
rede.json, valida vértices com a Tabela Hash (PaisesService), gerencia
falhas e restaurações, e dispara o recálculo automático de rotas.

Segue o padrão de PaisesService/ClientesService: métodos retornam (ok, msg).
"""
import math
from datetime import datetime

from estruturas.grafo import Grafo
from servicos.persistencia import carregar_json, salvar_json


class RedeService:
    def __init__(self, caminho_json: str, paises_service, origem_padrao: str = "BR"):
        self.caminho_json = caminho_json
        self.paises = paises_service
        self.origem_padrao = origem_padrao
        self.grafo = Grafo()
        self._posicoes = {}       # codigo -> [x, y]
        self._historico = []      # lista de eventos (últimos 20 mostrados)
        # contadores acumulados
        self._total_recalculos = 0
        self._total_rotas_desviadas = 0
        self._total_rotas_inalcancaveis = 0
        self._ultimo_impacto = []  # resultado do último recálculo
        self.carregar()

    # ---------- persistência ----------
    def carregar(self):
        """Lê rede.json e popula o grafo. Vértices = países da Hash."""
        dados = carregar_json(self.caminho_json, padrao={"posicoes": {}, "conexoes": []})
        self._posicoes = dados.get("posicoes", {})

        # Adiciona como vértices todos os países que estão na Tabela Hash
        for pais in self.paises.listar():
            self.grafo.adicionar_vertice(pais["codigo"])

        # Adiciona conexões do JSON (ignora se algum país não está na Hash)
        for con in dados.get("conexoes", []):
            orig = con["origem"].strip().upper()
            dest = con["destino"].strip().upper()
            lat = con.get("latencia", 0)
            ativa = con.get("ativa", True)
            if self.paises.consultar(orig) is None or self.paises.consultar(dest) is None:
                continue  # ignora conexão com país fora da Hash (aviso silencioso)
            self.grafo.adicionar_aresta(orig, dest, lat, ativa)

    def salvar(self):
        """Grava o estado atual (posições + conexões com ativa) em rede.json."""
        conexoes = []
        for a, b, lat, ativa in self.grafo.arestas():
            conexoes.append({
                "origem": a, "destino": b,
                "latencia": lat, "ativa": ativa,
            })
        # Garante que todos os vértices tenham posição
        self._atribuir_posicoes_faltantes()
        dados = {"posicoes": dict(self._posicoes), "conexoes": conexoes}
        salvar_json(self.caminho_json, dados)

    def _atribuir_posicoes_faltantes(self):
        """Países sem posição no JSON recebem posição automática em círculo."""
        vertices = self.grafo.vertices()
        faltantes = [v for v in vertices if v not in self._posicoes]
        if not faltantes:
            return
        # Distribui em círculo ao redor do centro do SVG (475, 260)
        cx, cy, raio = 475, 260, 200
        for i, v in enumerate(faltantes):
            angulo = 2 * math.pi * i / max(len(faltantes), 1)
            x = int(cx + raio * math.cos(angulo))
            y = int(cy + raio * math.sin(angulo))
            self._posicoes[v] = [x, y]

    # ---------- operações que retornam (ok, mensagem) ----------
    def adicionar_conexao(self, form) -> tuple:
        """Adiciona uma conexão a partir de dados do formulário."""
        origem = (form.get("origem") or "").strip().upper()
        destino = (form.get("destino") or "").strip().upper()
        latencia_texto = (form.get("latencia") or "").strip()

        if not origem or not destino:
            return False, "Informe a origem e o destino."
        if self.paises.consultar(origem) is None:
            return False, f"País {origem} não existe na base."
        if self.paises.consultar(destino) is None:
            return False, f"País {destino} não existe na base."
        if origem == destino:
            return False, "Origem e destino devem ser diferentes."

        if not latencia_texto.isdigit() or int(latencia_texto) <= 0:
            return False, "A latência deve ser um número inteiro maior que zero."
        latencia = int(latencia_texto)

        if not self.grafo.adicionar_aresta(origem, destino, latencia):
            return False, f"Conexão {origem}–{destino} já existe ou dados inválidos."
        self.salvar()
        return True, f"Conexão {origem}–{destino} ({latencia} ms) adicionada."

    def remover_conexao(self, a: str, b: str) -> tuple:
        a = a.strip().upper()
        b = b.strip().upper()
        if not self.grafo.remover_aresta(a, b):
            return False, f"Conexão {a}–{b} não encontrada."
        self.salvar()
        return True, f"Conexão {a}–{b} removida."

    def falhar(self, a: str, b: str) -> tuple:
        a = a.strip().upper()
        b = b.strip().upper()
        aresta = self.grafo.obter_aresta(a, b)
        if aresta is None:
            return False, f"Conexão {a}–{b} não encontrada."
        if not aresta[1]:  # já inativa
            return False, f"Conexão {a}–{b} já está em falha."
        self.grafo.falhar_conexao(a, b)
        self.salvar()
        impacto = self.recalcular()
        self._registrar_evento("falha", f"{a}–{b}", impacto)
        return True, f"Conexão {a}–{b} marcada como em falha."

    def restaurar(self, a: str, b: str) -> tuple:
        a = a.strip().upper()
        b = b.strip().upper()
        aresta = self.grafo.obter_aresta(a, b)
        if aresta is None:
            return False, f"Conexão {a}–{b} não encontrada."
        if aresta[1]:  # já ativa
            return False, f"Conexão {a}–{b} já está ativa."
        self.grafo.restaurar_conexao(a, b)
        self.salvar()
        impacto = self.recalcular()
        self._registrar_evento("restauracao", f"{a}–{b}", impacto)
        return True, f"Conexão {a}–{b} restaurada."

    def falha_aleatoria(self, n_texto: str) -> tuple:
        texto = (n_texto or "").strip()
        if not texto.isdigit() or int(texto) <= 0:
            return False, "Informe um número inteiro maior que zero."
        n = int(texto)
        falhadas = self.grafo.falhar_aleatoria(n)
        if not falhadas:
            return False, "Não há conexões ativas para falhar."
        self.salvar()
        nomes = ", ".join(f"{a}–{b}" for a, b in falhadas)
        impacto = self.recalcular()
        self._registrar_evento("falha_aleatoria", nomes, impacto)
        return True, f"{len(falhadas)} conexão(ões) falhada(s): {nomes}."

    def restaurar_tudo(self) -> tuple:
        qtd = self.grafo.restaurar_todas()
        if qtd == 0:
            return False, "Nenhuma conexão em falha para restaurar."
        self.salvar()
        impacto = self.recalcular()
        self._registrar_evento("restaurar_tudo", f"{qtd} conexões", impacto)
        return True, f"{qtd} conexão(ões) restaurada(s)."

    # ---------- coerência com a Hash ----------
    def ao_cadastrar_pais(self, codigo: str):
        """Chamado após cadastrar um país: adiciona como vértice isolado."""
        codigo = codigo.strip().upper()
        self.grafo.adicionar_vertice(codigo)
        self.salvar()

    def ao_remover_pais(self, codigo: str):
        """Chamado após remover um país: remove vértice e arestas."""
        codigo = codigo.strip().upper()
        self.grafo.remover_vertice(codigo)
        # Remove posição se existir
        if codigo in self._posicoes:
            del self._posicoes[codigo]
        self.salvar()

    # ---------- recálculo automático (diferencial) ----------
    def recalcular(self) -> list:
        """Recalcula rotas de origem_padrao para cada destino e compara com a rota ideal.

        Para cada destino atendido, calcula:
        - rota ideal (ignorando falhas)
        - rota atual (respeitando falhas)
        - delta, status
        """
        self._total_recalculos += 1
        origem = self.origem_padrao
        impacto = []

        for v in sorted(self.grafo.vertices()):
            if v == origem:
                continue
            # Rota ideal (sem falhas)
            ideal = self.grafo.dijkstra(origem, v, ignorar_falhas=True)
            # Rota atual (com falhas)
            atual = self.grafo.dijkstra(origem, v, ignorar_falhas=False)

            rota_ideal = ideal[0] if ideal else None
            lat_ideal = ideal[1] if ideal else None
            rota_atual = atual[0] if atual else None
            lat_atual = atual[1] if atual else None

            if rota_ideal == rota_atual:
                status = "inalterada"
                delta = 0
            elif rota_atual is None:
                status = "inalcancavel"
                delta = None
                self._total_rotas_inalcancaveis += 1
            else:
                status = "desviada"
                delta = lat_atual - (lat_ideal or 0)
                self._total_rotas_desviadas += 1

            registro = {
                "destino": v,
                "rota_anterior": rota_ideal,
                "latencia_anterior": lat_ideal,
                "rota_nova": rota_atual,
                "latencia_nova": lat_atual,
                "delta_ms": delta,
                "status": status,
            }
            if status == "inalcancavel":
                registro["componente_alcancavel"] = self.grafo.componente_alcancavel(origem)
            impacto.append(registro)

        self._ultimo_impacto = impacto
        return impacto

    # ---------- histórico ----------
    def _registrar_evento(self, tipo: str, conexao: str, impacto: list):
        desviadas = sum(1 for r in impacto if r["status"] == "desviada")
        inalcancaveis = sum(1 for r in impacto if r["status"] == "inalcancavel")
        self._historico.append({
            "horario": datetime.now().strftime("%H:%M:%S"),
            "tipo": tipo,
            "conexao": conexao,
            "desviadas": desviadas,
            "inalcancaveis": inalcancaveis,
        })
        # Mantém só os últimos 20
        if len(self._historico) > 20:
            self._historico = self._historico[-20:]

    def historico(self) -> list:
        return list(self._historico)

    # ---------- consultas ----------
    def pontes(self) -> list:
        return self.grafo.pontes()

    def posicoes(self) -> dict:
        self._atribuir_posicoes_faltantes()
        return dict(self._posicoes)

    def ultimo_impacto(self) -> list:
        return list(self._ultimo_impacto)

    def metricas(self) -> dict:
        m = self.grafo.metricas()
        m["total_recalculos"] = self._total_recalculos
        m["total_rotas_desviadas"] = self._total_rotas_desviadas
        m["total_rotas_inalcancaveis"] = self._total_rotas_inalcancaveis
        m["pontes"] = self.grafo.pontes()
        return m
