CREATE TABLE apuracao_ibs_cbs (
    id_apuracao         INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    id_empresa          INT UNSIGNED  NOT NULL,
    competencia         CHAR(6)       NOT NULL COMMENT 'Formato AAAAMM',
    debitos_ibs         DECIMAL(15,2) NOT NULL DEFAULT 0,
    creditos_ibs        DECIMAL(15,2) NOT NULL DEFAULT 0,
    saldo_ibs           DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_recolher_ibs  DECIMAL(15,2) NOT NULL DEFAULT 0,
    debitos_cbs         DECIMAL(15,2) NOT NULL DEFAULT 0,
    creditos_cbs        DECIMAL(15,2) NOT NULL DEFAULT 0,
    saldo_cbs           DECIMAL(15,2) NOT NULL DEFAULT 0,
    valor_recolher_cbs  DECIMAL(15,2) NOT NULL DEFAULT 0,
    status              ENUM('ABERTA','FECHADA','TRANSMITIDA') NOT NULL DEFAULT 'ABERTA',
    criado_em           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_apuracao),
    UNIQUE KEY uk_apuracao_ibs_cbs_competencia (id_empresa, competencia),
    CONSTRAINT fk_apuracao_ibs_cbs_empresa
        FOREIGN KEY (id_empresa) REFERENCES empresa (id_empresa)
) ENGINE = InnoDB;
