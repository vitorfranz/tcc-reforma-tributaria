import os
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analise_comparativa import AUT_2026, QUALIDADE, conectar  # noqa: E402

BANCO = os.getenv("DB_FALHAS", "fiscal_falhas")
TAXA = 0.05          # 5% dos registros elegíveis por tipo de falha
SEMENTE = 2028       # fixa: a mesma execução gera as mesmas falhas
PASTA = Path(__file__).resolve().parent / "resultados"

# Chave primária de cada tabela, com o mesmo apelido usado em QUALIDADE
PK = {
    "item_nota_fiscal": "i.id_item",
    "nota_fiscal": "n.id_nota_fiscal",
    "cliente": "c.id_cliente",
}

# Verificação NOVA, sugerida pelo próprio experimento (ver falha F4).
# Fica separada para o texto poder comparar a detecção antes e depois dela.
NOVAS = [
    ("Cliente com UF diferente da UF do município", "Consistência", "pos",
     "cliente c", "",
     "EXISTS (SELECT 1 FROM municipio m WHERE m.codigo_ibge = c.codigo_ibge AND m.uf <> c.uf)"),
]


def ids(cur, sql):
    cur.execute(sql)
    return [r[0] for r in cur.fetchall()]


def lista(v):
    return ",".join(str(int(x)) for x in v)


def injetar(conn, rnd):
    """Planta as falhas e devolve [(codigo, descricao, dimensao_esperada, tabela, ids)]."""
    cur = conn.cursor()
    itens = ids(cur, f"SELECT i.id_item FROM item_nota_fiscal i {AUT_2026} "
                     "WHERE i.id_produto IS NOT NULL ORDER BY i.id_item")
    notas = ids(cur, "SELECT id_nota_fiscal FROM nota_fiscal WHERE YEAR(data_emissao) = 2026 "
                     "AND status = 'AUTORIZADA' ORDER BY id_nota_fiscal")
    clientes = ids(cur, "SELECT id_cliente FROM cliente ORDER BY id_cliente")
    rnd.shuffle(itens)
    rnd.shuffle(notas)
    rnd.shuffle(clientes)

    n_item = max(1, round(len(itens) * TAXA))
    # Amostras de itens disjuntas: cada item recebe uma única falha
    f1, f2, f5, f6 = (itens[k * n_item:(k + 1) * n_item] for k in range(4))
    f3 = notas[:max(1, round(len(notas) * TAXA))]
    f4 = clientes[:max(1, round(len(clientes) * TAXA))]

    # F1: cClassTrib trocado por outro código válido (passa pela FK)
    codigos = ids(cur, "SELECT codigo FROM classificacao_tributaria ORDER BY codigo")
    for i in f1:
        cur.execute("SELECT codigo_class_trib FROM item_nota_fiscal WHERE id_item = %s", (i,))
        atual = cur.fetchone()[0]
        novo = rnd.choice([c for c in codigos if c != atual])
        cur.execute("UPDATE item_nota_fiscal SET codigo_class_trib = %s WHERE id_item = %s", (novo, i))

    # F2: CBS calculada com alíquota fora da vigência (8,8%), valor coerente com ela
    cur.execute("UPDATE item_nota_fiscal SET aliquota_cbs = 8.8000, "
                "valor_cbs = ROUND(base_calculo_cbs * 8.8 / 100, 2) "
                f"WHERE id_item IN ({lista(f2)})")

    # F3: IBS do cabeçalho diferente da soma dos itens
    cur.execute(f"UPDATE nota_fiscal SET valor_ibs = valor_ibs + 0.50 "
                f"WHERE id_nota_fiscal IN ({lista(f3)})")

    # F4: cliente apontando para um município existente, mas de outra UF
    for c in f4:
        cur.execute("SELECT uf FROM cliente WHERE id_cliente = %s", (c,))
        uf = cur.fetchone()[0]
        cur.execute("SELECT codigo_ibge FROM municipio WHERE uf <> %s "
                    "ORDER BY codigo_ibge LIMIT 1 OFFSET %s", (uf, rnd.randrange(0, 4000)))
        cur.execute("UPDATE cliente SET codigo_ibge = %s WHERE id_cliente = %s",
                    (cur.fetchone()[0], c))

    # F5: valor da CBS do item com erro de cálculo (R$ 0,37)
    cur.execute(f"UPDATE item_nota_fiscal SET valor_cbs = valor_cbs + 0.37 "
                f"WHERE id_item IN ({lista(f5)})")

    # F6: item de 2026 sem município de destino
    cur.execute(f"UPDATE item_nota_fiscal SET codigo_ibge_destino = NULL "
                f"WHERE id_item IN ({lista(f6)})")

    conn.commit()
    cur.close()
    return [
        ("F1", "Item com cClassTrib errado", "Consistência", "item_nota_fiscal", f1),
        ("F2", "Alíquota de CBS fora da vigência", "Atualidade", "item_nota_fiscal", f2),
        ("F3", "IBS do cabeçalho diferente da soma dos itens", "Consistência", "nota_fiscal", f3),
        ("F4", "Cliente com município de outra UF", "Consistência", "cliente", f4),
        ("F5", "Valor da CBS do item com erro de cálculo", "Precisão", "item_nota_fiscal", f5),
        ("F6", "Item de 2026 sem município de destino", "Completude", "item_nota_fiscal", f6),
    ]


def detectar(conn, falhas):
    """Para cada falha, roda as verificações da mesma tabela só sobre os registros injetados."""
    cur = conn.cursor()
    linhas = []
    for origem, verificacoes in (("Quadro 20", QUALIDADE), ("nova", NOVAS)):
        for nome, dimensao, alcance, tabela, juncao, condicao in verificacoes:
            if alcance == "pre":
                continue
            nome_tabela = tabela.split()[0]
            for cod, desc, dim_esp, tab_falha, alvo in falhas:
                if nome_tabela != tab_falha:
                    continue
                pk = PK[tab_falha]
                pegos = ids(cur, f"SELECT DISTINCT {pk} FROM {tabela} {juncao} "
                                 f"WHERE ({condicao}) AND {pk} IN ({lista(alvo)})")
                linhas.append({"falha": cod, "descricao": desc, "verificacao": nome,
                               "origem": origem, "dimensao_verificacao": dimensao,
                               "injetadas": len(alvo), "detectadas": len(pegos),
                               "_ids": set(pegos)})
    cur.close()
    return linhas


def resumir(falhas, linhas):
    res = []
    for cod, desc, dim_esp, _, alvo in falhas:
        doq = [l for l in linhas if l["falha"] == cod and l["origem"] == "Quadro 20"]
        com_nova = [l for l in linhas if l["falha"] == cod]
        antes = set().union(*(l["_ids"] for l in doq)) if doq else set()
        depois = set().union(*(l["_ids"] for l in com_nova)) if com_nova else set()
        quem = sorted({l["verificacao"] for l in doq if l["detectadas"]})
        res.append({
            "falha": cod, "descricao": desc, "dimensao_esperada": dim_esp,
            "injetadas": len(alvo),
            "detectadas_quadro20": len(antes),
            "taxa_quadro20_%": round(100 * len(antes) / len(alvo), 1),
            "detectadas_com_nova": len(depois),
            "taxa_com_nova_%": round(100 * len(depois) / len(alvo), 1),
            "verificacoes_que_detectaram": "; ".join(quem) or "nenhuma",
        })
    return pd.DataFrame(res)


def main():
    if BANCO in ("fiscal_pre_reforma", "fiscal_pos_reforma"):
        sys.exit("Use uma CÓPIA da base (fiscal_falhas), nunca a original.")
    conn = conectar(BANCO)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = %s AND table_name = 'item_nota_fiscal'", (BANCO,))
        if not cur.fetchone()[0]:
            sys.exit(f"A base {BANCO} não existe ou está vazia: crie a cópia primeiro.")
        cur.close()
        falhas = injetar(conn, random.Random(SEMENTE))
        linhas = detectar(conn, falhas)
    finally:
        conn.close()

    det = pd.DataFrame([{k: v for k, v in l.items() if k != "_ids"} for l in linhas])
    resumo = resumir(falhas, linhas)
    PASTA.mkdir(exist_ok=True)
    det.to_csv(PASTA / "deteccao_falhas.csv", index=False, encoding="utf-8-sig")
    resumo.to_csv(PASTA / "deteccao_resumo.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)
    print(resumo.drop(columns=["verificacoes_que_detectaram"]).to_string(index=False))
    print("\nVerificações que detectaram cada falha:")
    for _, r in resumo.iterrows():
        print(f"  {r['falha']}: {r['verificacoes_que_detectaram']}")
    print(f"\nArquivos em {PASTA}")


if __name__ == "__main__":
    main()
