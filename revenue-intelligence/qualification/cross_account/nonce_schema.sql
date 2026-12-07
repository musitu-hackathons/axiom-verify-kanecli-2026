CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL);
CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires);
