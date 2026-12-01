"""Testes do HeapMin (heap binário de mínimo implementado à mão)."""
import random

import pytest

from estruturas.heap_min import HeapMin


def test_heap_vazio():
    h = HeapMin()
    assert h.vazio()
    assert len(h) == 0


def test_heap_vazio_extrair_levanta_erro():
    h = HeapMin()
    with pytest.raises(IndexError):
        h.extrair_minimo()


def test_insercao_e_extracao_simples():
    h = HeapMin()
    h.inserir(5, "cinco")
    h.inserir(1, "um")
    h.inserir(3, "tres")
    assert not h.vazio()
    assert len(h) == 3
    assert h.extrair_minimo() == (1, "um")
    assert h.extrair_minimo() == (3, "tres")
    assert h.extrair_minimo() == (5, "cinco")
    assert h.vazio()


def test_duplicatas():
    h = HeapMin()
    h.inserir(2, "a")
    h.inserir(2, "b")
    h.inserir(2, "c")
    assert len(h) == 3
    p1, _ = h.extrair_minimo()
    p2, _ = h.extrair_minimo()
    p3, _ = h.extrair_minimo()
    assert p1 == p2 == p3 == 2


def test_mil_valores_aleatorios():
    """Insere 1.000 valores aleatórios e verifica que saem em ordem crescente."""
    rng = random.Random(42)
    h = HeapMin()
    valores = [rng.randint(0, 10000) for _ in range(1000)]
    for v in valores:
        h.inserir(v, v)
    assert len(h) == 1000

    anterior = -1
    for _ in range(1000):
        prio, dado = h.extrair_minimo()
        assert prio >= anterior
        anterior = prio
    assert h.vazio()


def test_insercao_decrescente():
    """Pior caso: inserção em ordem decrescente."""
    h = HeapMin()
    for i in range(100, 0, -1):
        h.inserir(i, i)
    assert h.extrair_minimo() == (1, 1)


def test_insercao_crescente():
    """Melhor caso: inserção em ordem crescente."""
    h = HeapMin()
    for i in range(1, 101):
        h.inserir(i, i)
    assert h.extrair_minimo() == (1, 1)
