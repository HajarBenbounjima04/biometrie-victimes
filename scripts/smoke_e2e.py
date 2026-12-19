#!/usr/bin/env python3
"""Run the authenticated end-to-end API smoke flow against a configured stack."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import pyotp
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils


@dataclass(frozen=True)
class Credentials:
    username: str
    password: str
    totp_secret: str


@dataclass(frozen=True)
class OperatorSession:
    username: str
    operator_id: str
    access_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


class SmokeFailure(Exception):
    """A smoke-flow assertion failed."""


def build_challenge_message(nonce: str, timestamp: str, method: str, path: str) -> str:
    normalized_path = path if path.startswith("/") else f"/{path}"
    return f"{nonce}|{timestamp}|{method.upper()}|{normalized_path}"


def encode_base64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def sign_challenge(
    private_key: ec.EllipticCurvePrivateKey,
    nonce: str,
    timestamp: str,
    method: str,
    path: str,
) -> str:
    message = build_challenge_message(nonce, timestamp, method, path)
    der_signature = private_key.sign(message.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_signature)
    raw_signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return encode_base64url(raw_signature)


def public_key_spki_b64(private_key: ec.EllipticCurvePrivateKey) -> str:
    der_public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return base64.b64encode(der_public_key).decode("ascii")


def expect_status(response: httpx.Response, expected: int, operation: str) -> None:
    if response.status_code != expected:
        raise SmokeFailure(
            f"{operation}: attendu HTTP {expected}, reçu HTTP {response.status_code}"
        )


def token_subject(access_token: str) -> str:
    try:
        encoded_payload = access_token.split(".")[1]
        payload = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        subject = json.loads(payload)["sub"]
    except (IndexError, KeyError, json.JSONDecodeError, ValueError) as exc:
        raise SmokeFailure("Le jeton d'accès ne contient pas de sujet exploitable.") from exc
    if not isinstance(subject, str) or not subject:
        raise SmokeFailure("Le sujet du jeton d'accès est vide.")
    return subject


def authenticate(
    client: httpx.Client, credentials: Credentials, role_name: str
) -> OperatorSession:
    login_response = client.post(
        "auth/login",
        json={"username": credentials.username, "password": credentials.password},
    )
    expect_status(login_response, 200, f"login {role_name}")
    pre_token = login_response.json().get("pre_token")
    if not pre_token:
        raise SmokeFailure(f"login {role_name}: pre_token absent.")

    totp_response = client.post(
        "auth/totp",
        json={
            "pre_token": pre_token,
            "code": pyotp.TOTP(credentials.totp_secret).now(),
        },
    )
    expect_status(totp_response, 200, f"TOTP {role_name}")
    access_token = totp_response.json().get("access_token")
    if not access_token:
        raise SmokeFailure(f"TOTP {role_name}: access_token absent.")
    return OperatorSession(
        username=credentials.username,
        operator_id=token_subject(access_token),
        access_token=access_token,
    )


def signed_headers(
    client: httpx.Client,
    session: OperatorSession,
    private_key: ec.EllipticCurvePrivateKey,
    method: str,
    path: str,
) -> dict[str, str]:
    challenge_response = client.get("auth/challenge", headers=session.headers)
    expect_status(challenge_response, 200, "obtention du défi")
    nonce = challenge_response.json().get("nonce")
    if not nonce:
        raise SmokeFailure("Le serveur n'a pas renvoyé de nonce.")
    timestamp = str(int(time.time()))
    return {
        **session.headers,
        "X-Challenge-Nonce": nonce,
        "X-Challenge-Timestamp": timestamp,
        "X-Challenge-Signature": sign_challenge(
            private_key, nonce, timestamp, method, path
        ),
    }


def request_signed(
    client: httpx.Client,
    session: OperatorSession,
    private_key: ec.EllipticCurvePrivateKey,
    method: str,
    path: str,
    **request_kwargs: Any,
) -> tuple[httpx.Response, dict[str, str]]:
    headers = signed_headers(client, session, private_key, method, path)
    response = client.request(
        method,
        path.lstrip("/"),
        headers=headers,
        **request_kwargs,
    )
    return response, headers


def required_env(name: str, *fallbacks: str) -> str:
    for candidate in (name, *fallbacks):
        value = os.environ.get(candidate)
        if value:
            return value
    raise ValueError(f"variable d'environnement requise : {name}")


def load_credentials() -> dict[str, Credentials]:
    return {
        "ADMIN": Credentials(
            username=required_env("SMOKE_ADMIN_USERNAME", "SMOKE_USERNAME"),
            password=required_env("SMOKE_ADMIN_PASSWORD", "SMOKE_PASSWORD"),
            totp_secret=required_env("SMOKE_ADMIN_TOTP_SECRET", "SMOKE_TOTP_SECRET"),
        ),
        "ENROLLER": Credentials(
            username=required_env("SMOKE_ENROLLER_USERNAME"),
            password=required_env("SMOKE_ENROLLER_PASSWORD"),
            totp_secret=required_env("SMOKE_ENROLLER_TOTP_SECRET"),
        ),
        "IDENTIFIER": Credentials(
            username=required_env("SMOKE_IDENTIFIER_USERNAME"),
            password=required_env("SMOKE_IDENTIFIER_PASSWORD"),
            totp_secret=required_env("SMOKE_IDENTIFIER_TOTP_SECRET"),
        ),
        "AUDITOR": Credentials(
            username=required_env("SMOKE_AUDITOR_USERNAME"),
            password=required_env("SMOKE_AUDITOR_PASSWORD"),
            totp_secret=required_env("SMOKE_AUDITOR_TOTP_SECRET"),
        ),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.environ.get("SMOKE_BASE_URL", "https://localhost:8443/api/"),
        help="URL de base de l'API (défaut: SMOKE_BASE_URL ou https://localhost:8443/api/)",
    )
    parser.add_argument(
        "--face-image",
        type=Path,
        default=os.environ.get("SMOKE_FACE_IMAGE"),
        help="JPEG/PNG de test; défaut: variable SMOKE_FACE_IMAGE",
    )
    parser.add_argument(
        "--ca-bundle",
        default=os.environ.get("SMOKE_CA_BUNDLE"),
        help="certificat CA à utiliser pour TLS (défaut: variable SMOKE_CA_BUNDLE)",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="désactive la validation TLS (réservé aux environnements locaux)",
    )
    parser.add_argument(
        "--confirm-test-data-changes",
        action="store_true",
        help="confirme l'écriture de clés publiques et d'un sujet révoqué en base",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="délai HTTP maximal en secondes (défaut: 20)",
    )
    return parser.parse_args(argv)


def report(results: list[CheckResult]) -> None:
    name_width = max((len(result.name) for result in results), default=4)
    detail_width = max((len(result.detail) for result in results), default=6)
    print(f"{'VÉRIFICATION':<{name_width}} | {'RÉSULTAT':<8} | DÉTAIL")
    print(f"{'-' * name_width}-+-{'-' * 8}-+-{'-' * detail_width}")
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        print(f"{result.name:<{name_width}} | {status:<8} | {result.detail}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    results: list[CheckResult] = []
    try:
        credentials = load_credentials()
        parsed_base_url = urlsplit(args.base_url)
        if (
            parsed_base_url.scheme not in {"http", "https"}
            or not parsed_base_url.netloc
            or parsed_base_url.username is not None
            or parsed_base_url.password is not None
            or parsed_base_url.query
            or parsed_base_url.fragment
        ):
            raise ValueError("--base-url doit être une URL http(s) sans identifiants ni query.")
        if args.face_image is None:
            raise ValueError("fournir --face-image ou SMOKE_FACE_IMAGE")
        image_path = Path(args.face_image)
        if not image_path.is_file():
            raise ValueError(f"image de test introuvable : {image_path}")
        mime_type = mimetypes.guess_type(image_path.name)[0]
        if mime_type not in {"image/jpeg", "image/png"}:
            raise ValueError("l'image de test doit être au format JPEG ou PNG")
        image_bytes = image_path.read_bytes()
        if not image_bytes:
            raise ValueError("l'image de test est vide")
        if args.insecure and args.ca_bundle:
            raise ValueError("--insecure et --ca-bundle ne peuvent pas être utilisés ensemble")
        if not args.confirm_test_data_changes and os.environ.get(
            "SMOKE_CONFIRM_DATA_CHANGES"
        ) != "1":
            raise ValueError(
                "confirmer les écritures persistantes avec --confirm-test-data-changes"
            )
        if args.ca_bundle and not Path(args.ca_bundle).is_file():
            raise ValueError(f"certificat CA introuvable : {args.ca_bundle}")
        if args.timeout <= 0:
            raise ValueError("--timeout doit être supérieur à zéro")
    except (OSError, ValueError) as exc:
        report([CheckResult("Configuration", False, str(exc))])
        return 1

    tls_verify: bool | str = False if args.insecure else args.ca_bundle or True
    base_url = args.base_url.rstrip("/") + "/"
    sessions: dict[str, OperatorSession] = {}
    signed_roles = ("ADMIN", "ENROLLER", "IDENTIFIER")
    keys = {role: ec.generate_private_key(ec.SECP256R1()) for role in signed_roles}
    registered_roles: set[str] = set()
    flow_state: dict[str, Any] = {}

    print(
        "AVERTISSEMENT: les clés publiques ADMIN/ENROLLER/IDENTIFIER sont remplacées "
        "et restent stockées; utilisez des comptes smoke dédiés."
    )

    def check(name: str, action) -> Any:
        try:
            value = action()
        except (
            SmokeFailure,
            httpx.HTTPError,
            httpx.InvalidURL,
            OSError,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:
            results.append(CheckResult(name, False, str(exc) or type(exc).__name__))
            return None
        results.append(CheckResult(name, True, "attendu"))
        return value

    try:
        with httpx.Client(
            base_url=base_url,
            verify=tls_verify,
            timeout=args.timeout,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            for role, role_credentials in credentials.items():
                session = check(
                    f"Login + TOTP {role}",
                    lambda c=role_credentials, r=role: authenticate(client, c, r),
                )
                if session is not None:
                    sessions[role] = session

            def register_role_key(role: str) -> None:
                admin = sessions.get("ADMIN")
                operator = sessions.get(role)
                if admin is None or operator is None:
                    raise SmokeFailure("session ADMIN ou opérateur manquante.")
                response = client.post(
                    f"operators/{operator.operator_id}/pubkey",
                    json={"pubkey_spki_b64": public_key_spki_b64(keys[role])},
                    headers=admin.headers,
                )
                expect_status(response, 200, f"enregistrement de clé {role}")
                registered_roles.add(role)

            for role in signed_roles:
                check(f"Clé publique {role}", lambda r=role: register_role_key(r))

            def require_actor(role: str) -> tuple[OperatorSession, ec.EllipticCurvePrivateKey]:
                session = sessions.get(role)
                if session is None or role not in registered_roles:
                    raise SmokeFailure(f"session ou clé {role} indisponible.")
                return session, keys[role]

            def check_unsigned_request() -> None:
                enroller, _ = require_actor("ENROLLER")
                response = client.post(
                    "subjects/",
                    headers=enroller.headers,
                    data={"label": "smoke-unsigned"},
                    files={
                        "image": (
                            image_path.name,
                            image_bytes,
                            mime_type,
                        )
                    },
                )
                expect_status(response, 401, "requête sans signature")

            check("Sans signature → 401", check_unsigned_request)

            def enroll() -> None:
                enroller, private_key = require_actor("ENROLLER")
                response, _ = request_signed(
                    client,
                    enroller,
                    private_key,
                    "POST",
                    "/subjects/",
                    data={"label": "smoke-e2e"},
                    files={"image": (image_path.name, image_bytes, mime_type)},
                )
                expect_status(response, 201, "enrôlement")
                pseudonym = response.json().get("pseudonym")
                if not pseudonym:
                    raise SmokeFailure("enrôlement: pseudonym absent.")
                flow_state["pseudonym"] = pseudonym

            check("Enrôlement signé", enroll)

            def verify_subject() -> None:
                identifier, private_key = require_actor("IDENTIFIER")
                pseudonym = flow_state.get("pseudonym")
                if not pseudonym:
                    raise SmokeFailure("aucun sujet enrôlé.")
                response, _ = request_signed(
                    client,
                    identifier,
                    private_key,
                    "POST",
                    "/verify",
                    data={"pseudonym": pseudonym},
                    files={"face": (image_path.name, image_bytes, mime_type)},
                )
                expect_status(response, 200, "vérification 1:1")
                decision_id = response.json().get("decision_id")
                if not decision_id:
                    raise SmokeFailure("vérification: decision_id absent.")
                flow_state["verify_decision_id"] = decision_id

            check("Vérification 1:1 signée", verify_subject)

            def identify_subject() -> None:
                identifier, private_key = require_actor("IDENTIFIER")
                response, _ = request_signed(
                    client,
                    identifier,
                    private_key,
                    "POST",
                    "/identify",
                    files={"face": (image_path.name, image_bytes, mime_type)},
                )
                expect_status(response, 200, "identification 1:N")
                body = response.json()
                candidates = body.get("candidates")
                if (
                    not body.get("query_id")
                    or not body.get("zone")
                    or not isinstance(candidates, list)
                    or any(
                        not isinstance(c, dict) or not c.get("decision_id")
                        for c in candidates
                    )
                ):
                    raise SmokeFailure("identification: schéma IdentifyResponse invalide.")

            check("Identification 1:N signée", identify_subject)

            def validate_decision() -> None:
                identifier, private_key = require_actor("IDENTIFIER")
                decision_id = flow_state.get("verify_decision_id")
                if not decision_id:
                    raise SmokeFailure("aucune décision de vérification à valider.")
                response, _ = request_signed(
                    client,
                    identifier,
                    private_key,
                    "POST",
                    f"/decisions/{decision_id}/validate",
                    json={"outcome": "CONFIRMED"},
                )
                expect_status(response, 200, "validation humaine")
                if response.json().get("outcome") != "CONFIRMED":
                    raise SmokeFailure("validation: outcome inattendu.")

            check("Validation humaine signée", validate_decision)

            def wrong_role_request() -> None:
                enroller = sessions.get("ENROLLER")
                if enroller is None:
                    raise SmokeFailure("session ENROLLER indisponible.")
                response = client.get("audit/verify", headers=enroller.headers)
                expect_status(response, 403, "accès AUDITOR avec rôle ENROLLER")

            check("Rôle insuffisant → 403", wrong_role_request)

            def revoke_subject() -> None:
                admin, private_key = require_actor("ADMIN")
                pseudonym = flow_state.get("pseudonym")
                if not pseudonym:
                    raise SmokeFailure("aucun sujet enrôlé.")
                route = f"/subjects/{pseudonym}/revoke"
                headers = signed_headers(client, admin, private_key, "POST", route)
                response = client.post(route.lstrip("/"), headers=headers)
                expect_status(response, 200, "révocation")
                flow_state["revoke_route"] = route
                flow_state["revoke_headers"] = headers

            check("Révocation signée", revoke_subject)

            def replay_request() -> None:
                route = flow_state.get("revoke_route")
                headers = flow_state.get("revoke_headers")
                if not route or not headers:
                    raise SmokeFailure("la requête signée de révocation est indisponible.")
                response = client.post(route.lstrip("/"), headers=headers)
                expect_status(response, 409, "rejeu du nonce")

            check("Rejeu → 409", replay_request)

            def verify_audit() -> None:
                auditor = sessions.get("AUDITOR")
                if auditor is None:
                    raise SmokeFailure("session AUDITOR indisponible.")
                response = client.get("audit/verify", headers=auditor.headers)
                expect_status(response, 200, "vérification de la chaîne d'audit")
                if response.json().get("ok") is not True:
                    raise SmokeFailure("la chaîne d'audit est signalée comme invalide.")

            check("GET /audit/verify", verify_audit)
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError) as exc:
        results.append(CheckResult("Connexion API", False, str(exc) or type(exc).__name__))

    report(results)
    return 0 if all(result.passed for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
