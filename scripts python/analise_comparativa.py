import os
import sys
from pathlib import Path

import mysql.connector
import pandas as pd

PRE = os.getenv("DB_PRE", "fiscal_pre_reforma")
POS = os.getenv("DB_POS", "fiscal_pos_reforma")  # ex.: set DB_POS=fiscal_teste_v16
ANO_TRANSICAO = 2026
TOL = 0.01  # tolerância de arredondamento em R$
PASTA = Path(__file__).resolve().parent / "resultados"


# =========================================================================== #
# Conexão
# =========================================================================== #
def conectar(banco: str):
    for v in ("DB_USER", "DB_PASSWORD"):
        if not os.getenv(v):
            sys.exit(f"Defina a variável de ambiente {v}.")
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"], database=banco)


def _txt(v):
    return v.decode() if isinstance(v, (bytes, bytearray)) else v


def df(conn, sql: str, params=None) -> pd.DataFrame:
    cur = conn.cursor()
    cur.execute(sql, params)
    linhas = [[_txt(v) for v in l] for l in cur.fetchall()]
    return pd.DataFrame(linhas, columns=[c[0] for c in cur.description])


def escalar(conn, sql: str, params=None):
    cur = conn.cursor()
    cur.execute(sql, params)
    return _txt(cur.fetchone()[0])


def existe_tabela(conn, banco: str, tabela: str) -> bool:
    return bool(escalar(conn, "SELECT COUNT(*) FROM information_schema.TABLES "
                              "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", (banco, tabela)))


# =========================================================================== #
# 1–2. Estrutura
# =========================================================================== #
def colunas(conn, banco):
    return df(conn, """
        SELECT TABLE_NAME AS tabela, COLUMN_NAME AS atributo, COLUMN_TYPE AS tipo,
               IS_NULLABLE AS nulo, ORDINAL_POSITION AS posicao
          FROM information_schema.COLUMNS
         WHERE TABLE_SCHEMA = %s AND TABLE_NAME <> 'flyway_schema_history'""", (banco,))


def restricoes(conn, banco):
    return df(conn, """
        SELECT TABLE_NAME AS tabela, CONSTRAINT_NAME AS restricao, CONSTRAINT_TYPE AS tipo
          FROM information_schema.TABLE_CONSTRAINTS
         WHERE TABLE_SCHEMA = %s AND TABLE_NAME <> 'flyway_schema_history'""", (banco,))


def metricas_estruturais(cols, rests) -> pd.DataFrame:
    linhas = []
    for banco, rotulo in ((PRE, "Versão 1 (pré-reforma)"), (POS, "Versão 2 (pós-reforma)")):
        c, r = cols[banco], rests[banco]
        linhas.append({
            "versao": rotulo,
            "entidades": c["tabela"].nunique(),
            "atributos": len(c),
            "atributos_obrigatorios": int((c["nulo"] == "NO").sum()),
            "chaves_primarias": int((r["tipo"] == "PRIMARY KEY").sum()),
            "chaves_estrangeiras": int((r["tipo"] == "FOREIGN KEY").sum()),
            "restricoes_unique": int((r["tipo"] == "UNIQUE").sum()),
            "restricoes_check": int((r["tipo"] == "CHECK").sum()),
        })
    t = pd.DataFrame(linhas)
    num = t.columns[1:]
    var = {"versao": "Variação absoluta"}
    pct = {"versao": "Variação (%)"}
    for c in num:
        var[c] = int(t.loc[1, c] - t.loc[0, c])
        pct[c] = f"{100 * var[c] / t.loc[0, c]:+.1f}%" if t.loc[0, c] else "-"
    return pd.concat([t, pd.DataFrame([var, pct])], ignore_index=True)


def catalogo_operacoes(cols, rests) -> pd.DataFrame:
    pre, pos = cols[PRE], cols[POS]
    t_pre, t_pos = set(pre["tabela"]), set(pos["tabela"])
    ops = []
    for t in sorted(t_pos - t_pre):
        n = int((pos["tabela"] == t).sum())
        ops.append((t.upper(), f"(entidade nova, {n} atributos)", "Aditiva", "Nova tabela"))
    for t in sorted(t_pre - t_pos):
        ops.append((t.upper(), "(entidade removida)", "Destrutiva", "Tabela removida"))

    comuns = t_pre & t_pos
    m = pre[pre["tabela"].isin(comuns)].merge(
        pos[pos["tabela"].isin(comuns)], on=["tabela", "atributo"], how="outer",
        suffixes=("_v1", "_v2"), indicator=True)
    for _, r in m.sort_values(["tabela", "posicao_v2"]).iterrows():
        ent = r["tabela"].upper()
        if r["_merge"] == "right_only":
            obrig = "obrigatório" if r["nulo_v2"] == "NO" else "opcional"
            ops.append((ent, r["atributo"], "Aditiva", f"Novo atributo {r['tipo_v2']} ({obrig})"))
        elif r["_merge"] == "left_only":
            ops.append((ent, r["atributo"], "Destrutiva", "Atributo removido"))
        else:
            mud = []
            if r["tipo_v1"] != r["tipo_v2"]:
                mud.append(f"tipo {r['tipo_v1']} -> {r['tipo_v2']}")
            if r["nulo_v1"] != r["nulo_v2"]:
                mud.append("obrigatório -> opcional" if r["nulo_v2"] == "YES"
                           else "opcional -> obrigatório")
            if mud:
                ops.append((ent, r["atributo"], "Modificação", "; ".join(mud)))

    rp = rests[PRE][rests[PRE]["tabela"].isin(comuns)]
    rq = rests[POS][rests[POS]["tabela"].isin(comuns)]
    mr = rp.merge(rq, on=["tabela", "restricao", "tipo"], how="outer", indicator=True)
    for _, r in mr.sort_values(["tabela", "restricao"]).iterrows():
        if r["_merge"] == "right_only":
            ops.append((r["tabela"].upper(), r["restricao"], "Aditiva", f"Nova restrição {r['tipo']}"))
        elif r["_merge"] == "left_only":
            ops.append((r["tabela"].upper(), r["restricao"], "Destrutiva",
                        f"Restrição {r['tipo']} removida"))
    return pd.DataFrame(ops, columns=["entidade", "atributo_ou_elemento", "categoria", "detalhe"])


def historico_flyway(conns) -> pd.DataFrame:
    partes = []
    for banco, conn in conns.items():
        if existe_tabela(conn, banco, "flyway_schema_history"):
            h = df(conn, "SELECT installed_rank AS ordem, version AS versao, description AS descricao, "
                         "script, installed_on AS aplicada_em, execution_time AS tempo_ms, success "
                         "FROM flyway_schema_history ORDER BY installed_rank")
            h.insert(0, "base", banco)
            partes.append(h)
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


# =========================================================================== #
# 4. Equivalência dos dados antigos (integridade pós-migração)
# =========================================================================== #
AUDITORIA = {"atualizado_em"}  # colunas preenchidas automaticamente pelo MySQL


def equivalencia_dados(conn, cols) -> pd.DataFrame:
    """Compara, coluna a coluna, os registros das tabelas que existem nas duas versões."""
    linhas = []
    pks = df(conn, """
        SELECT TABLE_NAME AS tabela, COLUMN_NAME AS coluna FROM information_schema.KEY_COLUMN_USAGE
         WHERE TABLE_SCHEMA = %s AND CONSTRAINT_NAME = 'PRIMARY'
         ORDER BY TABLE_NAME, ORDINAL_POSITION""", (PRE,))
    for tabela in sorted(cols[PRE]["tabela"].unique()):
        pk = list(pks.loc[pks["tabela"] == tabela, "coluna"])
        comuns = sorted(set(cols[PRE].loc[cols[PRE]["tabela"] == tabela, "atributo"]) &
                        set(cols[POS].loc[cols[POS]["tabela"] == tabela, "atributo"]))
        on = " AND ".join(f"a.`{c}` = b.`{c}`" for c in pk)
        a, b = f"`{PRE}`.`{tabela}`", f"`{POS}`.`{tabela}`"
        somas = ", ".join(f"SUM(NOT (a.`{c}` <=> b.`{c}`)) AS `{c}`" for c in comuns)
        por_coluna = df(conn, f"SELECT {somas} FROM {a} a JOIN {b} b ON {on}").iloc[0]
        divergentes = {c: int(v or 0) for c, v in por_coluna.items() if v}
        linhas_div = escalar(conn, f"SELECT COUNT(*) FROM {a} a JOIN {b} b ON {on} WHERE NOT ("
                                   + " AND ".join(f"a.`{c}` <=> b.`{c}`" for c in comuns) + ")")
        so_pre = escalar(conn, f"SELECT COUNT(*) FROM {a} a LEFT JOIN {b} b ON {on} "
                               f"WHERE b.`{pk[0]}` IS NULL")
        so_pos = escalar(conn, f"SELECT COUNT(*) FROM {b} b LEFT JOIN {a} a ON {on} "
                               f"WHERE a.`{pk[0]}` IS NULL")
        if not divergentes and so_pre == so_pos == 0:
            status = "preservada"
        elif set(divergentes) <= AUDITORIA and so_pre == so_pos == 0:
            status = "preservada (só coluna de auditoria alterada)"
        else:
            status = "VIOLADA"
        linhas.append({
            "tabela": tabela,
            "registros_pre": escalar(conn, f"SELECT COUNT(*) FROM {a}"),
            "registros_pos": escalar(conn, f"SELECT COUNT(*) FROM {b}"),
            "atributos_comparados": len(comuns), "registros_divergentes": linhas_div,
            "colunas_divergentes": ", ".join(f"{c} ({n})" for c, n in divergentes.items()) or "-",
            "so_na_pre": so_pre, "so_na_pos": so_pos, "integridade": status})
    return pd.DataFrame(linhas)


# =========================================================================== #
# 5. Cobertura: o que cada versão consegue registrar das operações de 2026
# =========================================================================== #
COBERTURA = [
    ("Itens de 2026 com CBS calculada", "item_nota_fiscal", "aliquota_cbs",
     "i.aliquota_cbs > 0"),
    ("Itens de 2026 com IBS calculado", "item_nota_fiscal", "aliquota_ibs_total",
     "i.aliquota_ibs_total > 0"),
    ("Itens de 2026 com município de destino (princípio do destino)", "item_nota_fiscal",
     "codigo_ibge_destino", "i.codigo_ibge_destino IS NOT NULL"),
    ("Itens de 2026 com cClassTrib", "item_nota_fiscal", "codigo_class_trib",
     "i.codigo_class_trib IS NOT NULL"),
    ("Notas de 2026 identificadas como regime de transição", "nota_fiscal", "regime_aplicado",
     "n.regime_aplicado = 'TRANSICAO'"),
]


def cobertura_reforma(conns, cols) -> pd.DataFrame:
    linhas = []
    for descricao, tabela, coluna, condicao in COBERTURA:
        linha = {"informacao": descricao}
        for banco, rotulo in ((PRE, "versao_1"), (POS, "versao_2")):
            c = cols[banco]
            if not ((c["tabela"] == tabela) & (c["atributo"] == coluna)).any():
                linha[rotulo] = "não representável (atributo inexistente)"
                continue
            if tabela == "item_nota_fiscal":
                base = ("FROM item_nota_fiscal i JOIN nota_fiscal n USING (id_nota_fiscal) "
                        f"WHERE YEAR(n.data_emissao) = {ANO_TRANSICAO} AND n.status = 'AUTORIZADA'")
            else:
                base = (f"FROM nota_fiscal n WHERE YEAR(n.data_emissao) = {ANO_TRANSICAO}")
            total = escalar(conns[banco], f"SELECT COUNT(*) {base}")
            ok = escalar(conns[banco], f"SELECT COUNT(*) {base} AND {condicao}")
            linha[rotulo] = f"{ok}/{total} ({100 * ok / total:.1f}%)" if total else "sem dados"
        linhas.append(linha)
    for tabela, descricao in (("credito_fiscal_ibs", "Créditos de IBS rastreados por item"),
                              ("split_payment", "Retenções de split payment"),
                              ("apuracao_ibs_cbs", "Apurações mensais de IBS/CBS")):
        linha = {"informacao": descricao}
        for banco, rotulo in ((PRE, "versao_1"), (POS, "versao_2")):
            linha[rotulo] = (f"{escalar(conns[banco], f'SELECT COUNT(*) FROM {tabela}')} registros"
                             if existe_tabela(conns[banco], banco, tabela)
                             else "não representável (entidade inexistente)")
        linhas.append(linha)
    return pd.DataFrame(linhas)


# =========================================================================== #
# 6. Qualidade dos dados: (verificação, dimensão, alcance, tabela, violação)
# =========================================================================== #
AUT_2026 = (f"JOIN nota_fiscal n ON n.id_nota_fiscal = i.id_nota_fiscal "
            f"AND YEAR(n.data_emissao) = {ANO_TRANSICAO} AND n.status = 'AUTORIZADA'")

QUALIDADE = [
    # ---------------- Regras do modelo antigo (avaliadas nas duas versões)
    ("Item sem produto e sem serviço", "Completude", "ambas",
     "item_nota_fiscal i", "", "i.id_produto IS NULL AND i.id_servico IS NULL"),
    ("Item com produto e serviço ao mesmo tempo", "Consistência", "ambas",
     "item_nota_fiscal i", "", "i.id_produto IS NOT NULL AND i.id_servico IS NOT NULL"),
    ("Chave de acesso fora do padrão de 44 dígitos", "Precisão", "ambas",
     "nota_fiscal n", "", "n.chave_acesso NOT REGEXP '^[0-9]{44}$'"),
    ("ICMS do item diferente de base x alíquota", "Precisão", "ambas",
     "item_nota_fiscal i", "",
     f"ABS(i.valor_icms - ROUND(i.base_calculo_icms * i.aliquota_icms / 100, 2)) > {TOL}"),
    ("PIS do item diferente de (valor - ICMS) x alíquota", "Precisão", "ambas",
     "item_nota_fiscal i", "",
     f"ABS(i.valor_pis - ROUND((i.valor_total - i.valor_icms) * i.aliquota_pis / 100, 2)) > {TOL}"),
    ("ICMS da nota diferente da soma dos itens", "Consistência", "ambas",
     "nota_fiscal n", "",
     "ABS(n.valor_icms - (SELECT COALESCE(SUM(i.valor_icms), 0) FROM item_nota_fiscal i "
     f"WHERE i.id_nota_fiscal = n.id_nota_fiscal)) > {TOL}"),
    ("Débitos da apuração do ICMS diferentes das saídas do mês", "Consistência", "ambas",
     "apuracao_icms a", "",
     "ABS(a.debitos - (SELECT COALESCE(SUM(n.valor_icms), 0) FROM nota_fiscal n "
     "WHERE n.id_empresa = a.id_empresa AND n.status = 'AUTORIZADA' AND n.tipo_operacao = 'SAIDA' "
     f"AND DATE_FORMAT(n.data_emissao, '%Y%m') = a.competencia)) > {TOL}"),

    # ---------------- Completude dos dados novos (Versão 2)
    ("Empresa sem código IBGE", "Completude", "pos",
     "empresa e", "", "e.codigo_ibge IS NULL OR e.codigo_ibge = ''"),
    ("Cliente sem código IBGE", "Completude", "pos",
     "cliente c", "", "c.codigo_ibge IS NULL OR c.codigo_ibge = ''"),
    ("Nota sem regime aplicado ou ano de competência", "Completude", "pos",
     "nota_fiscal n", "", "n.regime_aplicado IS NULL OR n.ano_competencia IS NULL"),
    ("Item de 2026 sem cClassTrib", "Completude", "pos",
     "item_nota_fiscal i", AUT_2026, "i.codigo_class_trib IS NULL"),
    ("Item de 2026 sem município de destino", "Completude", "pos",
     "item_nota_fiscal i", AUT_2026, "i.codigo_ibge_destino IS NULL"),
    ("cClassTrib sem artigo da LC 214/2025 informado", "Completude", "pos",
     "classificacao_tributaria t", "", "t.artigo_lc214 = 'Não informado'"),
    ("Crédito utilizado sem data de utilização", "Completude", "pos",
     "credito_fiscal_ibs c", "", "c.status = 'UTILIZADO' AND c.data_utilizacao IS NULL"),

    # ---------------- Consistência
    ("Cliente com município inexistente", "Consistência", "pos",
     "cliente c", "",
     "NOT EXISTS (SELECT 1 FROM municipio m WHERE m.codigo_ibge = c.codigo_ibge)"),
    ("Item com município de destino inexistente", "Consistência", "pos",
     "item_nota_fiscal i", "",
     "i.codigo_ibge_destino IS NOT NULL AND NOT EXISTS "
     "(SELECT 1 FROM municipio m WHERE m.codigo_ibge = i.codigo_ibge_destino)"),
    ("Crédito com município de origem inexistente", "Consistência", "pos",
     "credito_fiscal_ibs c", "",
     "NOT EXISTS (SELECT 1 FROM municipio m WHERE m.codigo_ibge = c.codigo_ibge_origem)"),
    ("Alíquota IBS total diferente de estadual + municipal", "Consistência", "pos",
     "item_nota_fiscal i", "",
     "ABS(i.aliquota_ibs_total - (COALESCE(i.aliquota_ibs_estado, 0) + "
     "COALESCE(i.aliquota_ibs_municipio, 0))) > 0.0001"),
    ("IBS da nota diferente da soma dos itens", "Consistência", "pos",
     "nota_fiscal n", "",
     "ABS(n.valor_ibs - (SELECT COALESCE(SUM(i.valor_ibs), 0) FROM item_nota_fiscal i "
     f"WHERE i.id_nota_fiscal = n.id_nota_fiscal)) > {TOL}"),
    ("CBS da nota diferente da soma dos itens", "Consistência", "pos",
     "nota_fiscal n", "",
     "ABS(n.valor_cbs - (SELECT COALESCE(SUM(i.valor_cbs), 0) FROM item_nota_fiscal i "
     f"WHERE i.id_nota_fiscal = n.id_nota_fiscal)) > {TOL}"),
    ("Imposto Seletivo cobrado em item não sujeito", "Consistência", "pos",
     "item_nota_fiscal i", "", "i.sujeito_is = 0 AND i.valor_is > 0"),
    ("Item de 2026 com cClassTrib diferente do produto", "Consistência", "pos",
     "item_nota_fiscal i", AUT_2026,
     "i.id_produto IS NOT NULL AND EXISTS (SELECT 1 FROM produto p WHERE p.id_produto = i.id_produto "
     "AND NOT (p.codigo_class_trib <=> i.codigo_class_trib))"),
    ("Crédito de IBS originado de nota de saída", "Consistência", "pos",
     "credito_fiscal_ibs c", "",
     "EXISTS (SELECT 1 FROM nota_fiscal n WHERE n.id_nota_fiscal = c.id_nota_fiscal "
     "AND n.tipo_operacao <> 'ENTRADA')"),
    ("Split payment de nota não autorizada", "Consistência", "pos",
     "split_payment s", "",
     "EXISTS (SELECT 1 FROM nota_fiscal n WHERE n.id_nota_fiscal = s.id_nota_fiscal "
     "AND n.status <> 'AUTORIZADA')"),
    ("Débitos de IBS da apuração diferentes das saídas do mês", "Consistência", "pos",
     "apuracao_ibs_cbs a", "",
     "ABS(a.debitos_ibs - (SELECT COALESCE(SUM(n.valor_ibs), 0) FROM nota_fiscal n "
     "WHERE n.id_empresa = a.id_empresa AND n.status = 'AUTORIZADA' AND n.tipo_operacao = 'SAIDA' "
     f"AND DATE_FORMAT(n.data_emissao, '%Y%m') = a.competencia)) > {TOL}"),
    ("Créditos de IBS da apuração diferentes dos créditos registrados", "Consistência", "pos",
     "apuracao_ibs_cbs a", "",
     "ABS(a.creditos_ibs - (SELECT COALESCE(SUM(c.valor_credito), 0) FROM credito_fiscal_ibs c "
     f"WHERE c.id_empresa = a.id_empresa AND c.competencia = a.competencia)) > {TOL}"),

    # ---------------- Precisão
    ("IBS do item diferente de base x alíquota", "Precisão", "pos",
     "item_nota_fiscal i", "",
     f"ABS(i.valor_ibs - ROUND(i.base_calculo_ibs * i.aliquota_ibs_total / 100, 2)) > {TOL}"),
    ("CBS do item diferente de base x alíquota", "Precisão", "pos",
     "item_nota_fiscal i", "",
     f"ABS(i.valor_cbs - ROUND(i.base_calculo_cbs * i.aliquota_cbs / 100, 2)) > {TOL}"),
    ("Crédito diferente do IBS do item de origem", "Precisão", "pos",
     "credito_fiscal_ibs c", "",
     "ABS(c.valor_credito - (SELECT i.valor_ibs FROM item_nota_fiscal i "
     f"WHERE i.id_item = c.id_item)) > {TOL}"),
    ("Retenção do split acima do IBS/CBS da nota", "Precisão", "pos",
     "split_payment s", "",
     "EXISTS (SELECT 1 FROM nota_fiscal n WHERE n.id_nota_fiscal = s.id_nota_fiscal "
     f"AND (s.valor_ibs_retido - n.valor_ibs > {TOL} OR s.valor_cbs_retido - n.valor_cbs > {TOL}))"),

    # ---------------- Atualidade
    ("Regime aplicado incompatível com o ano de competência", "Atualidade", "pos",
     "nota_fiscal n", "",
     "n.regime_aplicado <> CASE WHEN n.ano_competencia < 2026 THEN 'PRE_REFORMA' "
     "WHEN n.ano_competencia < 2033 THEN 'TRANSICAO' ELSE 'POS_REFORMA' END"),
    ("Alíquota de CBS diferente da vigente na data da nota", "Atualidade", "pos",
     "item_nota_fiscal i", AUT_2026,
     "NOT (i.aliquota_cbs <=> (SELECT a.aliquota FROM aliquota_cbs a "
     "WHERE DATE(n.data_emissao) BETWEEN a.vigente_de AND COALESCE(a.vigente_ate, '9999-12-31') "
     "LIMIT 1))"),
    # V15/V16: alíquota do IBS separada em estadual (aliquota_ibs_uf) e municipal
    # (aliquota_ibs_municipal), cada uma com vigência própria
    ("Alíquota estadual do IBS diferente da vigente na UF de destino", "Atualidade", "pos",
     "item_nota_fiscal i", AUT_2026,
     "NOT (i.aliquota_ibs_estado <=> (SELECT a.aliquota FROM aliquota_ibs_uf a "
     "JOIN municipio m ON m.uf = a.uf WHERE m.codigo_ibge = i.codigo_ibge_destino "
     "AND DATE(n.data_emissao) BETWEEN a.vigente_de AND COALESCE(a.vigente_ate, '9999-12-31') "
     "LIMIT 1))"),
    ("Alíquota municipal do IBS diferente da vigente no município de destino", "Atualidade", "pos",
     "item_nota_fiscal i", AUT_2026,
     "NOT (i.aliquota_ibs_municipio <=> (SELECT a.aliquota FROM aliquota_ibs_municipal a "
     "WHERE a.codigo_ibge = i.codigo_ibge_destino "
     "AND DATE(n.data_emissao) BETWEEN a.vigente_de AND COALESCE(a.vigente_ate, '9999-12-31') "
     "LIMIT 1))"),
    ("Alíquota estadual do IBS com vigências sobrepostas", "Atualidade", "pos",
     "aliquota_ibs_uf a", "",
     "EXISTS (SELECT 1 FROM aliquota_ibs_uf a2 WHERE a2.uf = a.uf "
     "AND a2.vigente_de > a.vigente_de "
     "AND a2.vigente_de <= COALESCE(a.vigente_ate, '9999-12-31'))"),
    ("Alíquota municipal do IBS com vigências sobrepostas", "Atualidade", "pos",
     "aliquota_ibs_municipal a", "",
     "EXISTS (SELECT 1 FROM aliquota_ibs_municipal a2 WHERE a2.codigo_ibge = a.codigo_ibge "
     "AND a2.vigente_de > a.vigente_de "
     "AND a2.vigente_de <= COALESCE(a.vigente_ate, '9999-12-31'))"),
]


def qualidade_dados(conns) -> tuple[pd.DataFrame, pd.DataFrame]:
    linhas = []
    for nome, dimensao, alcance, tabela, juncao, condicao in QUALIDADE:
        for banco in ((PRE, POS) if alcance == "ambas" else (POS,)):
            conn = conns[banco]
            origem = f"FROM {tabela} {juncao}"
            total = escalar(conn, f"SELECT COUNT(*) {origem}")
            viol = escalar(conn, f"SELECT COUNT(*) {origem} WHERE {condicao}")
            linhas.append({
                "versao": "V1" if banco == PRE else "V2", "dimensao": dimensao,
                "verificacao": nome, "registros_avaliados": total, "violacoes": viol,
                "conformidade_%": 100.0 if not total else round(100 * (1 - viol / total), 2),
                "situacao": "sem dados" if not total else ("OK" if viol == 0 else "FALHA")})
    det = pd.DataFrame(linhas)
    resumo = (det[det["registros_avaliados"] > 0]
              .groupby(["versao", "dimensao"])
              .agg(verificacoes=("verificacao", "count"),
                   registros_avaliados=("registros_avaliados", "sum"),
                   violacoes=("violacoes", "sum"))
              .reset_index())
    resumo["conformidade_%"] = (100 * (1 - resumo["violacoes"] / resumo["registros_avaliados"])).round(2)
    return det, resumo


# =========================================================================== #
# 7. Testes de restrição (ACID): tenta gravar dados inválidos e desfaz tudo
# =========================================================================== #
def clonar(conn, banco, tabela, onde, alteracoes: dict) -> str:
    """INSERT que copia um registro existente trocando alguns campos."""
    cols = df(conn, "SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
                    "AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION", (banco, tabela))["COLUMN_NAME"]
    sel = ", ".join(alteracoes.get(c, f"`{c}`") for c in cols)
    return (f"INSERT INTO {tabela} ({', '.join(f'`{c}`' for c in cols)}) "
            f"SELECT {sel} FROM {tabela} WHERE {onde} LIMIT 1")


TESTES = [
    # (descrição, propriedade, alcance, tabela, filtro do registro modelo, alterações)
    ("Item com produto e serviço ao mesmo tempo", "Consistência (CHECK)", "ambas",
     "item_nota_fiscal", "id_produto IS NOT NULL",
     {"id_item": "999001", "numero_item": "99", "id_servico": "1"}),
    ("Item ligado a nota fiscal inexistente", "Consistência (FK)", "ambas",
     "item_nota_fiscal", "id_produto IS NOT NULL",
     {"id_item": "999002", "id_nota_fiscal": "999999"}),
    ("Nota com chave de acesso duplicada", "Consistência (UNIQUE)", "ambas",
     "nota_fiscal", "1=1", {"id_nota_fiscal": "999003", "numero_nfe": "999003"}),
    ("Cliente sem município (código IBGE nulo)", "Consistência (NOT NULL)", "pos",
     "cliente", "1=1",
     {"id_cliente": "999004", "cpf_cnpj": "'99999999999'", "codigo_ibge": "NULL"}),
    ("Cliente com município inexistente", "Consistência (FK)", "pos",
     "cliente", "1=1",
     {"id_cliente": "999005", "cpf_cnpj": "'99999999998'", "codigo_ibge": "'0000000'"}),
    ("Produto com cClassTrib inexistente", "Consistência (FK)", "pos",
     "produto", "1=1",
     {"id_produto": "999006", "codigo_interno": "'TESTE-999006'", "codigo_class_trib": "'999999'"}),
    ("Split com retenção maior que o valor pago", "Consistência (CHECK)", "pos",
     "split_payment", "1=1",
     {"id_split": "999007", "valor_ibs_retido": "valor_pago", "valor_cbs_retido": "1"}),
    ("Crédito de IBS com valor negativo", "Consistência (CHECK)", "pos",
     "credito_fiscal_ibs", "1=1", {"id_credito": "999008", "valor_credito": "-1"}),
    ("Alíquota estadual do IBS com fim de vigência antes do início", "Consistência (CHECK)", "pos",
     "aliquota_ibs_uf", "1=1", {"vigente_de": "'2030-01-01'", "vigente_ate": "'2029-12-31'"}),
    ("Alíquota municipal do IBS com município inexistente", "Consistência (FK)", "pos",
     "aliquota_ibs_municipal", "1=1", {"codigo_ibge": "'0000000'"}),
    ("Item com município de destino inexistente", "Consistência (FK)", "pos",
     "item_nota_fiscal", "id_produto IS NOT NULL AND codigo_ibge_destino IS NOT NULL",
     {"id_item": "999009", "numero_item": "98", "codigo_ibge_destino": "'0000000'"}),
]


def testes_restricoes(conns) -> pd.DataFrame:
    linhas = []
    for desc, prop, alcance, tabela, onde, alt in TESTES:
        for banco in ((PRE, POS) if alcance == "ambas" else (POS,)):
            conn = conns[banco]
            try:
                conn.cursor().execute(clonar(conn, banco, tabela, onde, alt))
                resultado, detalhe = "ACEITO (dado inválido gravado)", ""
            except mysql.connector.Error as e:
                resultado, detalhe = "rejeitado", f"{e.errno}: {e.msg}"
            finally:
                conn.rollback()
            linhas.append({"versao": "V1" if banco == PRE else "V2", "teste": desc,
                           "propriedade": prop, "resultado": resultado, "mensagem_mysql": detalhe})

    # Atomicidade: nota válida + item inválido na mesma transação; após a falha,
    # ROLLBACK desfaz também a nota, que não deve existir no banco.
    for banco, conn in conns.items():
        antes = escalar(conn, "SELECT COUNT(*) FROM nota_fiscal")
        cur = conn.cursor()
        try:
            cur.execute(clonar(conn, banco, "nota_fiscal", "1=1",
                               {"id_nota_fiscal": "999100", "numero_nfe": "999100",
                                "chave_acesso": "LPAD('999100', 44, '0')"}))
            cur.execute(clonar(conn, banco, "item_nota_fiscal", "1=1",
                               {"id_item": "999101", "id_nota_fiscal": "888888"}))
            conn.commit()
            res = "FALHOU (transação parcial gravada)"
        except mysql.connector.Error:
            conn.rollback()
            depois = escalar(conn, "SELECT COUNT(*) FROM nota_fiscal")
            res = "preservada (nada gravado)" if depois == antes else "FALHOU"
        linhas.append({"versao": "V1" if banco == PRE else "V2",
                       "teste": "Nota válida + item inválido na mesma transação",
                       "propriedade": "Atomicidade (ROLLBACK)", "resultado": res,
                       "mensagem_mysql": ""})
    return pd.DataFrame(linhas)


# =========================================================================== #
def main() -> int:
    conns = {PRE: conectar(PRE), POS: conectar(POS)}
    try:
        cols = {b: colunas(c, b) for b, c in conns.items()}
        rests = {b: restricoes(c, b) for b, c in conns.items()}
        print("Calculando métricas estruturais e catálogo de operações...")
        res = {
            "metricas_estruturais": metricas_estruturais(cols, rests),
            "catalogo_operacoes": catalogo_operacoes(cols, rests),
            "historico_flyway": historico_flyway(conns),
        }
        print("Comparando os dados das duas bases...")
        res["equivalencia_dados"] = equivalencia_dados(conns[POS], cols)
        res["cobertura_reforma"] = cobertura_reforma(conns, cols)
        print("Avaliando a qualidade dos dados...")
        res["qualidade_dados"], res["qualidade_resumo"] = qualidade_dados(conns)
        print("Executando testes de restrição (com ROLLBACK)...")
        res["testes_restricoes"] = testes_restricoes(conns)
    finally:
        for c in conns.values():
            c.rollback()
            c.close()

    cat = res["catalogo_operacoes"]
    res["catalogo_resumo"] = (cat.groupby("categoria").size().rename("operacoes").reset_index())

    PASTA.mkdir(exist_ok=True)
    with pd.ExcelWriter(PASTA / "resultados_etapa8.xlsx") as xls:
        for nome, tabela in res.items():
            tabela.to_excel(xls, sheet_name=nome[:31], index=False)
            tabela.to_csv(PASTA / f"{nome}.csv", index=False, encoding="utf-8-sig", sep=";")

    pd.set_option("display.width", 220, "display.max_columns", 20,
                  "display.max_colwidth", 70, "display.max_rows", 300)
    for nome in ("metricas_estruturais", "catalogo_resumo", "equivalencia_dados",
                 "cobertura_reforma", "qualidade_resumo", "testes_restricoes"):
        t = res[nome]
        if nome == "testes_restricoes":
            t = t.drop(columns="mensagem_mysql")
        print(f"\n### {nome.replace('_', ' ').upper()}\n{t.to_string(index=False)}")

    falhas = res["qualidade_dados"].query("situacao == 'FALHA'")
    print(f"\n### VERIFICAÇÕES COM FALHA ({len(falhas)})")
    if not falhas.empty:
        print(falhas[["versao", "dimensao", "verificacao", "violacoes", "conformidade_%"]]
              .to_string(index=False))
    print(f"\nResultados salvos em {PASTA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
