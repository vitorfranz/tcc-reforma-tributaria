CREATE TABLE aliquota_cbs (
    id_aliquota  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    descricao    VARCHAR(100) NOT NULL,
    aliquota     DECIMAL(7,4) NOT NULL,
    vigente_de   DATE         NOT NULL,
    vigente_ate  DATE         NULL COMMENT 'NULL = vigência indefinida',
    PRIMARY KEY (id_aliquota),
    UNIQUE KEY uk_aliquota_cbs_vigente_de (vigente_de),
    CONSTRAINT chk_aliquota_cbs_vigencia CHECK (vigente_ate IS NULL OR vigente_ate >= vigente_de)
) ENGINE = InnoDB;

-- Dado de referência: alíquota de teste da CBS em 2026 (0,9%, LC 214/2025).
INSERT INTO aliquota_cbs (descricao, aliquota, vigente_de, vigente_ate)
VALUES ('CBS - ano de teste 2026', 0.9000, '2026-01-01', '2026-12-31');
