"""Pinned Government KV certificate acquisition with real crypto validation.

All keys/certificates are ephemeral synthetic transport credentials, not source
business facts. Only external identity/KV/network/OBO/ODBC boundaries are mocked.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ONTOLOGY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ONTOLOGY))
sys.path.insert(0, str(ONTOLOGY.parent / "foundry/service"))

from delegated_identity import ProbeError
from managed_bootstrap import BootstrapError
from managed_materials import GovernmentSecrets
from test_managed_acquisition import MI_CLIENT


REFERENCE = "https://test-only-vault.vault.usgovcloudapi.net/secrets/delegation/" + "a" * 32


def certificate_material(key, *, before, after):
    """Generate test-only material; returned pin is not a release approval pin."""
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "managed-test.invalid")])
    certificate = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(before).not_valid_after(after)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("managed-test.invalid")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    certificate_pem = certificate.public_bytes(serialization.Encoding.PEM).decode()
    key_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()).decode()
    return certificate_pem, key_pem, certificate


class ManagedCertificateAcquisitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        for boundary in (
            "socket.socket.connect", "socket.socket.connect_ex", "socket.create_connection",
            "socket.getaddrinfo", "pyodbc.connect", "msal.ConfidentialClientApplication",
        ):
            self.enterContext(patch(boundary, side_effect=AssertionError("external effect forbidden")))
        self.now = datetime.now(timezone.utc)
        self.certificate_pem, self.key_pem, self.certificate = certificate_material(
            self.key, before=self.now - timedelta(hours=1), after=self.now + timedelta(hours=2))
        self.pin = self.certificate.fingerprint(hashes.SHA256()).hex()
        self.identity, self.vault = MagicMock(), MagicMock()
        self.identity.__enter__.return_value = self.identity
        self.vault.__enter__.return_value = self.vault
        self.identity_factory = self.enterContext(patch(
            "azure.identity.ManagedIdentityCredential", return_value=self.identity))
        self.vault_factory = self.enterContext(patch(
            "azure.keyvault.secrets.SecretClient", return_value=self.vault))
        self.secret = SimpleNamespace(
            id=REFERENCE, value=self.certificate_pem + self.key_pem,
            properties=SimpleNamespace(
                version="a" * 32, enabled=True, not_before=self.now - timedelta(minutes=5),
                expires_on=self.now + timedelta(hours=1)))
        self.vault.get_secret.return_value = self.secret
        self.settings = SimpleNamespace(certificate_secret_url=REFERENCE, certificate_sha256=self.pin)
        self.secrets = GovernmentSecrets(
            client_id=MI_CLIENT, settings=self.settings, clock=lambda: (self.now, 0.1))

    def test_exact_pinned_version_returns_real_matching_credential_and_disposes_external_clients(self):
        credential, certificate, key, parsed = self.secrets.certificate_bundle(REFERENCE, self.pin)
        self.assertEqual(set(credential), {"private_key", "thumbprint"})
        self.assertEqual(credential["private_key"], key)
        self.assertEqual(credential["thumbprint"], parsed.fingerprint(hashes.SHA1()).hex())
        self.assertEqual(x509.load_pem_x509_certificate(certificate.encode()).fingerprint(
            hashes.SHA256()).hex(), self.pin)
        self.assertEqual(serialization.load_pem_private_key(key.encode(), password=None).public_key()
                         .public_numbers(), parsed.public_key().public_numbers())
        self.vault.get_secret.assert_called_once_with("delegation", "a" * 32)
        self.assertEqual(self.identity_factory.call_args.kwargs["client_id"], MI_CLIENT)
        self.assertEqual(self.identity_factory.call_args.kwargs["retry_total"], 0)
        self.assertEqual(self.vault_factory.call_args.kwargs["redirect_max"], 0)
        self.identity.__exit__.assert_called_once()
        self.vault.__exit__.assert_called_once()
        credential.clear()
        self.assertEqual(credential, {})

    def test_wrong_der_pin_duplicate_certificate_or_duplicate_private_key_is_never_adopted(self):
        for value, pin in (
            (self.secret.value, "0" * 64),
            (self.certificate_pem * 2 + self.key_pem, self.pin),
            (self.certificate_pem + self.key_pem * 2, self.pin),
        ):
            with self.subTest(pin_matches=pin == self.pin, bundle_length=len(value)):
                self.secret.value = value
                with self.assertRaises(BootstrapError) as caught:
                    self.secrets.certificate_bundle(REFERENCE, pin)
                self.assertEqual(str(caught.exception), "managed-certificate-unavailable")

    def test_matching_hash_does_not_admit_a_mismatched_private_key(self):
        _, wrong_key, _ = certificate_material(
            self.other_key, before=self.now - timedelta(hours=1), after=self.now + timedelta(hours=2))
        self.secret.value = self.certificate_pem + wrong_key
        with self.assertRaises(ProbeError):
            self.secrets.certificate_credential()
        self.vault.get_secret.assert_called_once_with("delegation", "a" * 32)

    def test_certificate_window_must_cover_full_qualified_interval_and_sixty_second_reserve(self):
        for before, after in (
            (self.now + timedelta(seconds=1), self.now + timedelta(hours=1)),
            (self.now - timedelta(hours=1), self.now + timedelta(seconds=60)),
            (self.now - timedelta(hours=2), self.now - timedelta(seconds=1)),
        ):
            with self.subTest(before=before, after=after):
                certificate, key, parsed = certificate_material(self.key, before=before, after=after)
                self.secret.value = certificate + key
                pin = parsed.fingerprint(hashes.SHA256()).hex()
                with self.assertRaises(BootstrapError) as caught:
                    self.secrets.certificate_bundle(REFERENCE, pin)
                self.assertEqual(str(caught.exception), "managed-certificate-unavailable")

    def test_renewed_acquisition_refetches_exact_version_and_never_uses_prior_plaintext_after_kv_denial(self):
        first = self.secrets.certificate_credential()
        first.clear()
        self.secret.properties.enabled = False
        with self.assertRaises(BootstrapError) as caught:
            self.secrets.certificate_credential()
        self.assertEqual(str(caught.exception), "managed-secret-unavailable")
        self.assertEqual(self.vault.get_secret.call_count, 2)
        self.assertTrue(all(call.args == ("delegation", "a" * 32)
                            for call in self.vault.get_secret.call_args_list))


if __name__ == "__main__":
    unittest.main()
