ALTER TABLE produto
    ADD COLUMN codigo_class_trib VARCHAR(10)  NULL               AFTER preco_venda,
    ADD COLUMN sujeito_is        TINYINT(1)   NOT NULL DEFAULT 0 AFTER codigo_class_trib,
    ADD COLUMN aliquota_is       DECIMAL(7,4) NOT NULL DEFAULT 0 AFTER sujeito_is,
    ADD CONSTRAINT fk_produto_classificacao_tributaria
        FOREIGN KEY (codigo_class_trib) REFERENCES classificacao_tributaria (codigo);

ALTER TABLE servico
    ADD COLUMN codigo_class_trib VARCHAR(10) NULL AFTER codigo_lc116,
    ADD CONSTRAINT fk_servico_classificacao_tributaria
        FOREIGN KEY (codigo_class_trib) REFERENCES classificacao_tributaria (codigo);
