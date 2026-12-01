"""
Consulta integrada cliente × destino (Etapas 2 e 3).

Junta as estruturas na ordem do enunciado:
  1. Árvore B   -> buscar(id) do cliente (nome, eSIM, status, pacote)
  2. Tabela Hash -> buscar(código) do destino (cobertura, tecnologia)
  3. Pacotes     -> dados, validade e se o pacote cobre a região do destino
  4. Grafo       -> localiza origem (padrão BR) e destino
  5. Dijkstra    -> melhor rota e latência (estado atual da rede)
  6. Resultado   -> rota com nomes dos países e latência estimada

Cada passo guarda a instrumentação da estrutura que respondeu para a tela
mostrar o "custo" de cada busca.
"""


class ConsultaIntegrada:
    def __init__(self, clientes, paises, pacotes, rede=None):
        self.clientes = clientes
        self.paises = paises
        self.pacotes = pacotes
        self.rede = rede  # RedeService (pode ser None na Etapa 2)

    def executar(self, cliente_id_texto, destino_texto, origem_texto=None):
        """Retorna um dict com o resultado de cada passo, avisos e o veredito final."""
        destino = (destino_texto or "").strip().upper()
        origem = (origem_texto or "BR").strip().upper() if origem_texto else "BR"
        if self.rede:
            origem = origem or self.rede.origem_padrao

        resultado = {
            "entrada": {"cliente": (cliente_id_texto or "").strip(), "destino": destino, "origem": origem},
            "erros": [],
            "avisos": [],
            "cliente": None,
            "busca_arvore": None,
            "pais": None,
            "busca_hash": None,
            "pacote": None,
            "pacote_cobre_destino": None,
            "rota": None,
            "rota_ideal": None,
            "rota_alternativa": False,
            "latencia_extra": 0,
            "falhas_na_rota_ideal": [],
            "pode_conectar": False,
        }

        cliente_id = self.clientes.converter_id(cliente_id_texto)
        if cliente_id is None:
            resultado["erros"].append("O ID do cliente deve ser um número inteiro positivo.")
        if len(destino) != 2 or not destino.isalpha():
            resultado["erros"].append("O destino deve ser um código de 2 letras (ex.: IT).")
        if resultado["erros"]:
            return resultado

        # 1. Árvore B
        cliente = self.clientes.consultar(cliente_id)
        metricas_arvore = self.clientes.metricas()
        resultado["cliente"] = cliente
        resultado["busca_arvore"] = {
            "chave": cliente_id,
            "nos_visitados": metricas_arvore["nos_visitados_ultima_busca"],
            "comparacoes": metricas_arvore["comparacoes_ultima_busca"],
            "altura": metricas_arvore["altura"],
        }

        # 2. Tabela Hash
        pais = self.paises.consultar(destino)
        resultado["pais"] = pais
        resultado["busca_hash"] = {
            "chave": destino,
            "comparacoes": self.paises.metricas()["comparacoes_ultima_busca"],
        }

        if cliente is None:
            resultado["erros"].append(f"Cliente {cliente_id} não encontrado.")
        if pais is None:
            resultado["erros"].append(f"Destino {destino} não é atendido pela GlobalSIM.")

        # 3. Pacote
        if cliente is not None:
            if cliente.get("status") != "ativo":
                resultado["avisos"].append(
                    f"Cliente está {cliente.get('status')}: o serviço não pode ser usado."
                )
            if not cliente.get("esim"):
                resultado["avisos"].append("Cliente ainda não tem eSIM associado.")

            if cliente.get("pacote") is None:
                resultado["avisos"].append("Cliente não tem pacote associado.")
            else:
                pacote = self.pacotes.buscar(cliente["pacote"])
                resultado["pacote"] = pacote
                if pacote is not None and pais is not None:
                    cobre = self.pacotes.cobre(pacote, pais)
                    resultado["pacote_cobre_destino"] = cobre
                    if not cobre:
                        resultado["avisos"].append(
                            f"O pacote {pacote['nome']} não cobre a região {pais['regiao']}."
                        )

        # 4–6. Grafo + Dijkstra (Etapa 3)
        if self.rede and pais is not None and cliente is not None:
            grafo = self.rede.grafo

            # Verifica se a origem existe no grafo
            if not grafo.tem_vertice(origem):
                resultado["avisos"].append(f"Origem {origem} não está na rede.")
            elif not grafo.tem_vertice(destino):
                resultado["avisos"].append(f"Destino {destino} não está na rede.")
            else:
                # Rota atual (respeitando falhas)
                rota_atual = grafo.dijkstra(origem, destino, ignorar_falhas=False)
                metricas_dij = grafo.metricas()["ultima_dijkstra"]

                # Rota ideal (ignorando falhas)
                rota_ideal = grafo.dijkstra(origem, destino, ignorar_falhas=True)

                if rota_atual is not None:
                    caminho, latencia = rota_atual
                    # Traduz códigos para nomes dos países
                    nomes = []
                    for cod in caminho:
                        pais_info = self.paises.consultar(cod)
                        nomes.append(pais_info["pais"] if pais_info else cod)

                    resultado["rota"] = {
                        "codigos": caminho,
                        "nomes": nomes,
                        "latencia": latencia,
                        "metricas_dijkstra": metricas_dij,
                    }

                    # Compara com a rota ideal
                    if rota_ideal is not None:
                        caminho_ideal, lat_ideal = rota_ideal
                        nomes_ideal = []
                        for cod in caminho_ideal:
                            pais_info = self.paises.consultar(cod)
                            nomes_ideal.append(pais_info["pais"] if pais_info else cod)

                        resultado["rota_ideal"] = {
                            "codigos": caminho_ideal,
                            "nomes": nomes_ideal,
                            "latencia": lat_ideal,
                        }

                        if caminho != caminho_ideal:
                            resultado["rota_alternativa"] = True
                            resultado["latencia_extra"] = latencia - lat_ideal
                            # Identifica quais conexões da rota ideal estão inativas
                            falhas = []
                            for i in range(len(caminho_ideal) - 1):
                                aresta = grafo.obter_aresta(caminho_ideal[i], caminho_ideal[i + 1])
                                if aresta and not aresta[1]:
                                    falhas.append(f"{caminho_ideal[i]}–{caminho_ideal[i+1]}")
                            resultado["falhas_na_rota_ideal"] = falhas
                else:
                    # Destino inalcançável por falha
                    resultado["avisos"].append("Destino temporariamente inalcançável.")
                    comp = grafo.componente_alcancavel(origem)
                    resultado["rota"] = {
                        "inalcancavel": True,
                        "componente_alcancavel": comp,
                        "metricas_dijkstra": metricas_dij,
                    }

        # Veredito: pode_conectar se não há erros nem avisos e há rota
        tem_rota = (
            resultado["rota"] is not None
            and not resultado["rota"].get("inalcancavel")
        ) if resultado["rota"] else (self.rede is None)

        resultado["pode_conectar"] = (
            not resultado["erros"]
            and not resultado["avisos"]
            and tem_rota
        )
        return resultado
