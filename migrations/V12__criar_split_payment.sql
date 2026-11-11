CREATE TABLE split_payment (
    id_split          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    id_nota_fiscal    INT UNSIGNED  NOT NULL,
    data_pagamento    DATETIME      NOT NULL,
    valor_pago        DECIMAL(15,2) NOT NULL,
    valor_ibs_retido  DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_cbs_retido  DECIMAL(15,2) NOT NULL DEFAULT 0,
    instituicao       VARCHAR(100)  NULL,
    protocolo         VARCHAR(100)  NULL,
    criado_em         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_split),
    KEY idx_split_nota_fiscal (id_nota_fiscal),
    CONSTRAINT fk_split_nota_fiscal
        FOREIGN KEY (id_nota_fiscal) REFERENCES nota_fiscal (id_nota_fiscal),
    CONSTRAINT chk_split_retencao CHECK (valor_ibs_retido + valor_cbs_retido <= valor_pago)
) ENGINE = InnoDB;
