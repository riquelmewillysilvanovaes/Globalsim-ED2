"""
Heap binário de mínimo implementado à mão (Etapa 3).

Usado pelo Dijkstra no lugar de heapq (que é proibido como mecanismo principal).
Cada elemento é um par (prioridade, dado); a prioridade mais baixa sai primeiro.

O heap é armazenado num vetor (lista Python) onde, para o índice i:
  - pai:         (i - 1) // 2
  - filho esq.:  2 * i + 1
  - filho dir.:  2 * i + 2

Operações:
  inserir(prioridade, dado)  — O(log n): coloca no fim e sobe
  extrair_minimo()           — O(log n): troca raiz com o último, remove, desce
  vazio()                    — O(1)
  __len__                    — O(1)
"""


class HeapMin:
    """Fila de prioridade mínima sobre uma lista interna."""

    def __init__(self):
        self._dados = []  # lista de (prioridade, dado)

    # ---------- consultas ----------
    def vazio(self) -> bool:
        """True se o heap não contém elementos."""
        return len(self._dados) == 0

    def __len__(self) -> int:
        return len(self._dados)

    # ---------- inserção ----------
    def inserir(self, prioridade: float, dado) -> None:
        """Insere o par (prioridade, dado) e restaura a propriedade do heap subindo."""
        self._dados.append((prioridade, dado))
        self._subir(len(self._dados) - 1)

    def _subir(self, i: int) -> None:
        """Sobe o elemento no índice i enquanto ele for menor que o pai.

        'Menor' compara primeiro pela prioridade (float); em caso de empate,
        a comparação do dado pode lançar TypeError se ele não for comparável,
        mas no Dijkstra a prioridade (distância) é suficiente.
        """
        while i > 0:
            pai = (i - 1) // 2
            if self._dados[i][0] < self._dados[pai][0]:
                self._dados[i], self._dados[pai] = self._dados[pai], self._dados[i]
                i = pai
            else:
                break

    # ---------- extração ----------
    def extrair_minimo(self):
        """Remove e devolve o par (prioridade, dado) com menor prioridade.

        Troca a raiz com o último elemento, remove o último e desce a nova raiz
        até a posição correta. Levanta IndexError se o heap estiver vazio.
        """
        if self.vazio():
            raise IndexError("extrair_minimo de heap vazio")
        # troca raiz com o último
        self._dados[0], self._dados[-1] = self._dados[-1], self._dados[0]
        minimo = self._dados.pop()
        if not self.vazio():
            self._descer(0)
        return minimo

    def _descer(self, i: int) -> None:
        """Desce o elemento no índice i, trocando com o menor filho enquanto necessário."""
        tamanho = len(self._dados)
        while True:
            menor = i
            esq = 2 * i + 1
            dir_ = 2 * i + 2
            if esq < tamanho and self._dados[esq][0] < self._dados[menor][0]:
                menor = esq
            if dir_ < tamanho and self._dados[dir_][0] < self._dados[menor][0]:
                menor = dir_
            if menor == i:
                break
            self._dados[i], self._dados[menor] = self._dados[menor], self._dados[i]
            i = menor
