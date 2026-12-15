import pytest
from django.conf import settings

from rag.services.providers import get_provider


@pytest.fixture(autouse=True)
def demo_provider(tmp_path):
    """Run every test with the offline demo provider and a throwaway media folder."""
    old_provider, old_media = settings.RAG["PROVIDER"], settings.MEDIA_ROOT
    settings.RAG["PROVIDER"] = "demo"
    settings.MEDIA_ROOT = tmp_path
    get_provider.cache_clear()
    yield
    settings.RAG["PROVIDER"], settings.MEDIA_ROOT = old_provider, old_media
    get_provider.cache_clear()
