import os
import random
import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analise_comparativa import conectar  # noqa: E402

BANCO = os.getenv("DB_SUJEIRA", "fiscal_sujeira")
POR_VARIANTE = 25    # clientes alterados por tipo de sujeira
SEMENTE = 2029
PASTA = Path(__file__).resolve().parent / "resultados"


def sem_acento(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def abreviar(s):
    partes = s.split()
    return f"{partes[0][0]}. {' '.join(partes[1:])}" if len(partes) > 1 else None


def digitacao(s, rnd):
    if len(s) < 4:
        return None
    k = rnd.randrange(1, len(s) - 2)
    if s[k] == s[k + 1] or " " in s[k:k + 2]:
        return None
    return s[:k] + s[k + 1] + s[k] + s[k + 2:]


# (nome, função que recebe cidade e uf e devolve a grafia suja ou None se não se aplica)
VARIANTES = [
    ("Sem acento (Sao Paulo)", lambda c, uf, r: sem_acento(c) if sem_acento(c) != c else None),
    ("Caixa alta (SÃO PAULO)", lambda c, uf, r: c.upper()),
    ("Espaço no fim ('Recife ')", lambda c, uf, r: c + " "),
    ("Abreviação (S. Paulo)", lambda c, uf, r: abreviar(c)),
    ("Cidade com UF (Recife/PE)", lambda c, uf, r: f"{c}/{uf}"),
    ("Erro de digitação (Recfie)", lambda c, uf, r: digitacao(c, r)),
]


def main():
    if BANCO in ("fiscal_pre_reforma", "fiscal_pos_reforma"):
        sys.exit("Use uma CÓPIA da base (fiscal_sujeira), nunca a original.")
    rnd = random.Random(SEMENTE)
    conn = conectar(BANCO)
    cur = conn.cursor()
    cur.execute("SELECT id_cliente, cidade, uf FROM cliente ORDER BY id_cliente")
    clientes = cur.fetchall()
    rnd.shuffle(clientes)
    usados, linhas = set(), []

    for nome, f in VARIANTES:
        alvo = []
        for id_c, cidade, uf in clientes:
            if id_c in usados:
                continue
            sujo = f(cidade, uf, rnd)
            if sujo and sujo != cidade:
                cur.execute("UPDATE cliente SET cidade = %s WHERE id_cliente = %s", (sujo, id_c))
                alvo.append(id_c)
                usados.add(id_c)
            if len(alvo) == POR_VARIANTE:
                break
        if not alvo:
            continue
        # Mesma regra de casamento das migrações V5 e V7
        cur.execute(
            "SELECT COUNT(*) FROM cliente c WHERE c.id_cliente IN (%s) AND NOT EXISTS "
            "(SELECT 1 FROM municipio m WHERE m.nome = c.cidade AND m.uf = c.uf)"
            % ",".join(str(i) for i in alvo))
        nao = cur.fetchone()[0]
        linhas.append({"variante": nome, "alterados": len(alvo), "casaram": len(alvo) - nao,
                       "nao_casaram": nao, "taxa_nao_casamento_%": round(100 * nao / len(alvo), 1)})
    conn.commit()

    cur.execute("SELECT @@collation_database")
    collation = cur.fetchone()[0]
    cur.close()
    conn.close()

    df = pd.DataFrame(linhas)
    total = df["alterados"].sum()
    nao = df["nao_casaram"].sum()
    PASTA.mkdir(exist_ok=True)
    df.to_csv(PASTA / "casamento_municipios.csv", index=False, encoding="utf-8-sig")
    print(df.to_string(index=False))
    print(f"\nTotal: {nao} de {total} clientes sujos não casaram ({100 * nao / total:.1f}%).")
    print(f"Collation da base: {collation}  (as do tipo *_ai_ci ignoram acento e maiúsculas)")
    print("Na migração real, esses clientes ficariam com codigo_ibge NULL e o passo "
          "'restringir' (NOT NULL) falharia.")


if __name__ == "__main__":
    main()
