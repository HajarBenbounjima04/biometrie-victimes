#!/bin/bash
# Génère les certificats locaux avec mkcert
# Nécessite : brew install mkcert && mkcert -install

mkdir -p certs
mkcert -cert-file certs/localhost.pem -key-file certs/localhost-key.pem localhost 127.0.0.1 ::1
echo "✅ Certificats générés dans certs/"
