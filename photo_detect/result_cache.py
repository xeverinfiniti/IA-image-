import hashlib
import json
import os


def file_hash(path, chunk_size=65536):
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            sha.update(chunk)
    return sha.hexdigest()


class ResultCache:
    """Cache disque des analyses : une même photo n'est jamais analysée deux fois.

    Chaque analyse économisée = énergie, eau (refroidissement des datacenters)
    et appels API évités. Utilise le hash du fichier, pas son nom.
    """

    def __init__(self, cache_dir=".photo_detect_cache", max_entries=100):
        self.cache_dir = cache_dir
        self.max_entries = max_entries
        os.makedirs(cache_dir, exist_ok=True)

    def get(self, path, key_extra=""):
        key = file_hash(path) + key_extra
        cache_file = os.path.join(self.cache_dir, key + ".json")
        if os.path.exists(cache_file):
            with open(cache_file, encoding="utf-8") as f:
                return json.load(f)
        return None

    def put(self, path, value, key_extra=""):
        key = file_hash(path) + key_extra
        cache_file = os.path.join(self.cache_dir, key + ".json")
        try:
            entries = sorted(
                (os.path.join(self.cache_dir, f) for f in os.listdir(self.cache_dir)),
                key=os.path.getmtime,
            )
            while len(entries) >= self.max_entries:
                os.remove(entries.pop(0))
        except OSError:
            pass
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, default=str)
