import uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.aead import aead_encrypt
from app.core.keys import get_keys
from app.storage.crypto import EncryptedBlob, decrypt_template, encrypt_template
from app.storage.models import (
    IdentityMap,
    Modality,
    Subject,
    SubjectStatus,
    Template,
    TemplateStatus,
)
from app.storage.pseudonym import make_pseudonym


def _derive_identity_key() -> bytes:
    """Dérive une clé pour chiffrer les identités (labels)."""
    kek = get_keys().kek
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"identity",
    )
    return hkdf.derive(kek)

def create_subject(session: Session, created_by: str, label: str = None) -> Subject:
    """Crée un nouveau sujet (victime) avec un pseudonyme unique."""
    # On génère un UUID aléatoire pour créer le pseudonyme
    internal_uuid = uuid.uuid4()
    pseudonym = make_pseudonym(internal_uuid)
    
    # Détection de collision (très improbable mais on vérifie)
    existing = session.query(Subject).filter(Subject.pseudonym == pseudonym).first()
    if existing:
        raise ValueError("Collision de pseudonyme détectée (réessayez).")

    subject = Subject(
        pseudonym=pseudonym,
        status=SubjectStatus.ACTIVE,
        created_by=created_by
    )
    session.add(subject)
    
    # ⚠️ Force l'insertion du sujet avant d'insérer le label
    session.flush() 
    
    # Si un libellé (ex: "Victime séisme") est fourni, on le chiffre
    if label:
        key = _derive_identity_key()
        enc_label = aead_encrypt(key, label.encode("utf-8"))
        identity = IdentityMap(
            pseudonym=pseudonym,
            label_enc=enc_label.hex()
        )
        session.add(identity)
        
    session.commit()
    return subject

def add_template(session: Session, pseudonym: str, modality: Modality, plaintext: bytes) -> Template:
    """Ajoute un nouveau gabarit biométrique (chiffré) à un sujet."""
    subject = session.query(Subject).filter(Subject.pseudonym == pseudonym).first()
    if not subject or subject.status != SubjectStatus.ACTIVE:
        raise ValueError("Sujet introuvable ou inactif.")
        
    # Chercher la dernière version pour cette modalité
    last_template = session.query(Template).filter(
        Template.pseudonym == pseudonym,
        Template.modality == modality
    ).order_by(desc(Template.version)).first()
    
    new_version = 1 if not last_template else last_template.version + 1
    
    # Archiver l'ancienne version si elle existe
    if last_template and last_template.status == TemplateStatus.ACTIVE:
        last_template.status = TemplateStatus.ARCHIVED
        
    # Chiffrement
    aad = f"{pseudonym}|{modality.value}|{new_version}".encode("utf-8")
    blob = encrypt_template(plaintext, aad)
    
    template = Template(
        pseudonym=pseudonym,
        modality=modality,
        version=new_version,
        ciphertext=blob.ciphertext.hex(),
        wrapped_dek=blob.wrapped_dek.hex(),
        status=TemplateStatus.ACTIVE
    )
    session.add(template)
    session.commit()
    return template

def iter_active_templates(session: Session, modality: Modality = None, pseudonym: str = None):
    """
    Générateur qui parcourt tous les gabarits actifs.
    Déchiffre au fil de l'eau (pas de stockage en clair en mémoire).
    """
    query = session.query(Template).filter(Template.status == TemplateStatus.ACTIVE)
    if modality:
        query = query.filter(Template.modality == modality)
    if pseudonym:
        query = query.filter(Template.pseudonym == pseudonym)

    for tpl in query:
        aad = f"{tpl.pseudonym}|{tpl.modality.value}|{tpl.version}".encode("utf-8")
        blob = EncryptedBlob(ciphertext=bytes.fromhex(tpl.ciphertext), wrapped_dek=bytes.fromhex(tpl.wrapped_dek))
        
        try:
            plaintext = decrypt_template(blob, aad)
            yield tpl.pseudonym, tpl.modality, plaintext
        except Exception:
            # On ignore les gabarits corrompus
            continue

def revoke_subject(session: Session, pseudonym: str):
    """Révoque un sujet et tous ses gabarits (exclus des comparaisons)."""
    subject = session.query(Subject).filter(Subject.pseudonym == pseudonym).first()
    if not subject:
        raise ValueError("Sujet introuvable.")
        
    subject.status = SubjectStatus.REVOKED
    session.query(Template).filter(Template.pseudonym == pseudonym).update({
        Template.status: TemplateStatus.REVOKED
    })
    session.commit()

def delete_subject(session: Session, pseudonym: str):
    """
    Effacement cryptographique. Écrase les données et garde une pierre tombale.
    N'autorise la suppression que si le sujet est déjà révoqué.
    """
    subject = session.query(Subject).filter(Subject.pseudonym == pseudonym).first()
    if not subject:
        raise ValueError("Sujet introuvable.")
    if subject.status != SubjectStatus.REVOKED:
        raise ValueError("Le sujet doit être révoqué avant d'être supprimé.")
        
    # Écrasement des données sensibles (DEK et ciphertext)
    templates = session.query(Template).filter(Template.pseudonym == pseudonym).all()
    for tpl in templates:
        tpl.ciphertext = "DELETED"
        tpl.wrapped_dek = "DELETED"
        tpl.status = TemplateStatus.DELETED
        
    # Suppression du libellé d'identité
    session.query(IdentityMap).filter(IdentityMap.pseudonym == pseudonym).delete()
    
    # Le sujet reste en base avec le statut "deleted" (pierre tombale pour l'audit)
    subject.status = SubjectStatus.DELETED
    
    session.commit()
