CREATE TABLE credito_fiscal_ibs (
    id_credito          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    id_empresa          INT UNSIGNED  NOT NULL,
    id_nota_fiscal      INT UNSIGNED  NOT NULL,
    id_item             INT UNSIGNED  NOT NULL,
    competencia         CHAR(6)       NOT NULL COMMENT 'Formato AAAAMM',
    valor_credito       DECIMAL(15,2) NOT NULL,
    codigo_ibge_origem  CHAR(7)       NOT NULL,
    status              ENUM('DISPONIVEL','UTILIZADO','EXPIRADO') NOT NULL DEFAULT 'DISPONIVEL',
    data_utilizacao     DATE          NULL,
    criado_em           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_credito),
    KEY idx_credito_empresa_competencia (id_empresa, competencia),
    CONSTRAINT fk_credito_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa (id_empresa),
    CONSTRAINT fk_credito_nota_fiscal
        FOREIGN KEY (id_nota_fiscal) REFERENCES nota_fiscal (id_nota_fiscal),
    CONSTRAINT fk_credito_item
        FOREIGN KEY (id_item) REFERENCES item_nota_fiscal (id_item),
    CONSTRAINT chk_credito_valor CHECK (valor_credito >= 0)
) ENGINE = InnoDB;
