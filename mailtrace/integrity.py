"""Integritet dokaza – heš (SHA-256) arhive.

Heš se računa pre i posle analize. Ako je isti, dokaz nije promenjen.
"""

import hashlib
from pathlib import Path


def hash_file(path):
    path = Path(path)
    files = sorted(path.glob("*.eml")) if path.is_dir() else [path]
    sha = hashlib.sha256()
    for file in files:
        with open(file, "rb") as f:
            while chunk := f.read(1024 * 1024):      # čitamo po 1 MB da ne zauzmemo memoriju
                sha.update(chunk)
    return sha.hexdigest()


def is_unchanged(path, hash_before):
    return hash_file(path) == hash_before