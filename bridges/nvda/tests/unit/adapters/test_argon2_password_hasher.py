# Unit tests for adapters/argon2_password_hasher.py, against the real cryptography.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from nvdaMcpBridge.adapters.argon2_password_hasher import Argon2PasswordHasher


@pytest.fixture(scope="module")
def hasher() -> Argon2PasswordHasher:
	return Argon2PasswordHasher()


@pytest.fixture(scope="module")
def stored(hasher: Argon2PasswordHasher) -> str:
	return hasher.hash("correct horse battery staple")


def test_argon2id_is_found_in_this_cryptography(hasher: Argon2PasswordHasher) -> None:
	assert hasher.available()


def test_the_hash_is_a_phc_string_carrying_its_parameters(stored: str) -> None:
	assert stored.startswith("$argon2id$v=19$m=19456,t=2,p=1$")


def test_the_password_is_not_in_the_hash(stored: str) -> None:
	assert "correct horse" not in stored


def test_two_hashes_of_one_password_differ_by_their_salt(hasher: Argon2PasswordHasher, stored: str) -> None:
	assert hasher.hash("correct horse battery staple") != stored


def test_the_right_password_verifies(hasher: Argon2PasswordHasher, stored: str) -> None:
	assert hasher.verify(stored, "correct horse battery staple")


@pytest.mark.parametrize("wrong", ["", "correct horse battery stapl", "Correct horse battery staple"])
def test_a_wrong_password_does_not(hasher: Argon2PasswordHasher, stored: str, wrong: str) -> None:
	assert not hasher.verify(stored, wrong)


@pytest.mark.parametrize("phc", ["", "garbage", "$argon2i$v=19$m=19456,t=2,p=1$c2FsdA$aGFzaA"])
def test_a_malformed_hash_verifies_nothing_and_does_not_raise(hasher: Argon2PasswordHasher, phc: str) -> None:
	assert not hasher.verify(phc, "anything")


def test_a_non_ascii_password_round_trips(hasher: Argon2PasswordHasher) -> None:
	assert hasher.verify(hasher.hash("senha çã 密码"), "senha çã 密码")
