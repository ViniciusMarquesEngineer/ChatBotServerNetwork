-- Esquema do banco do servidor. Executado automaticamente na inicializacao
-- (todos os comandos usam IF NOT EXISTS, entao pode rodar varias vezes).

-- Contas de usuario. A senha nunca e guardada em texto puro:
-- guardamos o sal e o hash PBKDF2 dela.
CREATE TABLE IF NOT EXISTS usuarios (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    nome_usuario VARCHAR(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL UNIQUE,
    sal          CHAR(32) NOT NULL,
    senha_hash   CHAR(64) NOT NULL,
    criado_em    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Fila offline: mensagens cujo destinatario nao estava conectado.
-- Cada linha e apagada assim que entregue.
CREATE TABLE IF NOT EXISTS mensagens_pendentes (
    id           BIGINT AUTO_INCREMENT PRIMARY KEY,
    remetente    VARCHAR(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    destinatario VARCHAR(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    enviado_em   BIGINT NOT NULL,
    texto        TEXT NOT NULL,
    INDEX idx_destinatario (destinatario),
    FOREIGN KEY (remetente)    REFERENCES usuarios (nome_usuario),
    FOREIGN KEY (destinatario) REFERENCES usuarios (nome_usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
