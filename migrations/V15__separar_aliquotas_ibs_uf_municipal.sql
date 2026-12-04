CREATE TABLE aliquota_ibs_uf (
    uf           CHAR(2)      NOT NULL,
    vigente_de   DATE         NOT NULL,
    vigente_ate  DATE         NULL COMMENT 'NULL = vigência indefinida',
    aliquota     DECIMAL(7,4) NOT NULL COMMENT 'Percentual (0.1000 = 0,1%)',
    PRIMARY KEY (uf, vigente_de),
    CONSTRAINT chk_ibs_uf_vigencia CHECK (vigente_ate IS NULL OR vigente_ate >= vigente_de),
    CONSTRAINT chk_ibs_uf_aliquota CHECK (aliquota >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE aliquota_ibs_municipal (
    codigo_ibge  CHAR(7)      NOT NULL,
    vigente_de   DATE         NOT NULL,
    vigente_ate  DATE         NULL COMMENT 'NULL = vigência indefinida',
    aliquota     DECIMAL(7,4) NOT NULL COMMENT 'Percentual',
    PRIMARY KEY (codigo_ibge, vigente_de),
    CONSTRAINT chk_ibs_mun_vigencia CHECK (vigente_ate IS NULL OR vigente_ate >= vigente_de),
    CONSTRAINT chk_ibs_mun_aliquota CHECK (aliquota >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Preencher: em 2026 toda a referência atual é a parcela estadual
INSERT INTO aliquota_ibs_uf (uf, vigente_de, vigente_ate, aliquota)
SELECT uf, vigente_de, vigente_ate, MAX(aliquota_ibs_ref)
FROM municipio
GROUP BY uf, vigente_de, vigente_ate;

INSERT INTO aliquota_ibs_municipal (codigo_ibge, vigente_de, vigente_ate, aliquota)
SELECT codigo_ibge, vigente_de, vigente_ate, 0.0000
FROM municipio;

-- Conferência sugerida, fora do Flyway (deve retornar 0 linhas):
-- SELECT uf FROM municipio GROUP BY uf, vigente_de
-- HAVING COUNT(DISTINCT aliquota_ibs_ref) > 1;
