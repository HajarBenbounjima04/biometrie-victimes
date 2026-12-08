#!/bin/bash
echo "=== Vérification TLS et en-têtes de sécurité ==="

echo -e "\n[1] Redirection HTTP -> HTTPS :"
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" http://localhost:8080/api/health

echo -e "\n[2] En-têtes de sécurité (HTTPS) :"
curl -k -s -I https://localhost:8443/api/health | grep -iE "strict-transport-security|content-security-policy|x-content-type-options|referrer-policy|permissions-policy"

echo -e "\n[3] TLS 1.1 refusé :"
if curl -k -s --tls-max 1.1 https://localhost:8443/api/health > /dev/null; then
    echo "❌ TLS 1.1 accepté (problème)"
else
    echo "✅ TLS 1.1 refusé (sécurisé)"
fi

echo -e "\n[4] En-tête Server absent :"
if curl -k -s -I https://localhost:8443/api/health | grep -i "^server:" > /dev/null; then
    echo "❌ En-tête Server présent (fuite d'information)"
else
    echo "✅ En-tête Server absent (sécurisé)"
fi
