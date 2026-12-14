CREATE TABLE IF NOT EXISTS eventos (
    id SERIAL PRIMARY KEY,
    garita_id VARCHAR(64) NOT NULL,
    zona CHAR(1) NOT NULL,
    tipo_evento VARCHAR(10) NOT NULL,   -- ENTRADA / SALIDA
    placa VARCHAR(15) NOT NULL,
    tipo_vehiculo VARCHAR(20) NOT NULL,
    estado VARCHAR(20) NOT NULL,        -- ACEPTADO / RECHAZADO
    motivo VARCHAR(100),                -- Ej: Zona llena, Zona bloqueada, OK
    timestamp_evento TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_eventos_zona ON eventos(zona);
CREATE INDEX idx_eventos_fecha ON eventos(timestamp_evento DESC);