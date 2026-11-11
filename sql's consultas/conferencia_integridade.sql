-- 1) Histórico do Flyway: todas as versões devem ter success = 1
SELECT installed_rank, version, description, execution_time AS tempo_ms, success
  FROM fiscal_pos_reforma.flyway_schema_history
 ORDER BY installed_rank;

-- 2) Quantidade de registros: as tabelas antigas devem ter o mesmo total
SELECT 'empresa' AS tabela,
       (SELECT COUNT(*) FROM fiscal_pre_reforma.empresa) AS pre,
       (SELECT COUNT(*) FROM fiscal_pos_reforma.empresa) AS pos
UNION ALL SELECT 'produto',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.produto),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.produto)
UNION ALL SELECT 'servico',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.servico),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.servico)
UNION ALL SELECT 'cliente',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.cliente),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.cliente)
UNION ALL SELECT 'nota_fiscal',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.nota_fiscal),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.nota_fiscal)
UNION ALL SELECT 'item_nota_fiscal',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.item_nota_fiscal),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.item_nota_fiscal)
UNION ALL SELECT 'apuracao_icms',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.apuracao_icms),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.apuracao_icms)
UNION ALL SELECT 'apuracao_pis_cofins',
       (SELECT COUNT(*) FROM fiscal_pre_reforma.apuracao_pis_cofins),
       (SELECT COUNT(*) FROM fiscal_pos_reforma.apuracao_pis_cofins);

-- 3) Totais em dinheiro: devem ser idênticos nas duas bases
SELECT 'pre' AS base, SUM(valor_total) AS total, SUM(valor_icms) AS icms,
       SUM(valor_ipi) AS ipi, SUM(valor_pis) AS pis, SUM(valor_cofins) AS cofins,
       SUM(valor_iss) AS iss
  FROM fiscal_pre_reforma.nota_fiscal
UNION ALL
SELECT 'pos', SUM(valor_total), SUM(valor_icms), SUM(valor_ipi), SUM(valor_pis),
       SUM(valor_cofins), SUM(valor_iss)
  FROM fiscal_pos_reforma.nota_fiscal;

-- 4) Notas alteradas pela migração (esperado: 0)
SELECT COUNT(*) AS notas_divergentes
  FROM fiscal_pre_reforma.nota_fiscal a
  JOIN fiscal_pos_reforma.nota_fiscal b USING (id_nota_fiscal)
 WHERE NOT (a.chave_acesso <=> b.chave_acesso
        AND a.data_emissao <=> b.data_emissao
        AND a.id_cliente   <=> b.id_cliente
        AND a.valor_total  <=> b.valor_total
        AND a.valor_icms   <=> b.valor_icms
        AND a.valor_pis    <=> b.valor_pis
        AND a.valor_cofins <=> b.valor_cofins
        AND a.status       <=> b.status);

-- 5) Itens alterados pela migração (esperado: 0)
SELECT COUNT(*) AS itens_divergentes
  FROM fiscal_pre_reforma.item_nota_fiscal a
  JOIN fiscal_pos_reforma.item_nota_fiscal b USING (id_item)
 WHERE NOT (a.id_nota_fiscal    <=> b.id_nota_fiscal
        AND a.valor_total       <=> b.valor_total
        AND a.base_calculo_icms <=> b.base_calculo_icms
        AND a.valor_icms        <=> b.valor_icms
        AND a.cst_icms          <=> b.cst_icms);

-- 6) Completude dos campos novos obrigatórios (esperado: 0 em todas)
SELECT
  (SELECT COUNT(*) FROM fiscal_pos_reforma.empresa
    WHERE codigo_ibge IS NULL OR codigo_ibge = '')            AS empresa_sem_ibge,
  (SELECT COUNT(*) FROM fiscal_pos_reforma.cliente
    WHERE codigo_ibge IS NULL OR codigo_ibge = '')            AS cliente_sem_ibge,
  (SELECT COUNT(*) FROM fiscal_pos_reforma.nota_fiscal
    WHERE regime_aplicado IS NULL OR ano_competencia IS NULL) AS nota_sem_regime;

-- 7) Distribuição do regime aplicado (notas de 2025 = PRE_REFORMA)
SELECT regime_aplicado, ano_competencia, COUNT(*) AS notas
  FROM fiscal_pos_reforma.nota_fiscal
 GROUP BY regime_aplicado, ano_competencia;
