ALTER TABLE item_nota_fiscal
    ADD COLUMN codigo_class_trib      VARCHAR(10)   NULL,
    ADD COLUMN cst_ibs                CHAR(3)       NULL,
    ADD COLUMN aliquota_ibs_estado    DECIMAL(7,4)  NULL,
    ADD COLUMN aliquota_ibs_municipio DECIMAL(7,4)  NULL,
    ADD COLUMN aliquota_ibs_total     DECIMAL(7,4)  NOT NULL DEFAULT 0,
    ADD COLUMN valor_ibs              DECIMAL(15,2) NOT NULL DEFAULT 0,
    ADD COLUMN base_calculo_ibs       DECIMAL(15,2) NOT NULL DEFAULT 0,
    ADD COLUMN codigo_ibge_destino    CHAR(7)       NULL,
    ADD COLUMN aliquota_cbs           DECIMAL(7,4)  NOT NULL DEFAULT 0,
    ADD COLUMN valor_cbs              DECIMAL(15,2) NOT NULL DEFAULT 0,
    ADD COLUMN base_calculo_cbs       DECIMAL(15,2) NOT NULL DEFAULT 0,
    ADD COLUMN sujeito_is             TINYINT(1)    NOT NULL DEFAULT 0,
    ADD COLUMN aliquota_is            DECIMAL(7,4)  NOT NULL DEFAULT 0,
    ADD COLUMN valor_is               DECIMAL(15,2) NOT NULL DEFAULT 0,
    ADD INDEX idx_item_ibge_destino (codigo_ibge_destino),
    ADD CONSTRAINT fk_item_classificacao_tributaria
        FOREIGN KEY (codigo_class_trib) REFERENCES classificacao_tributaria (codigo);
