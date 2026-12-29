"""Load approved public indexes in the worker before the first demo question."""

from concurrent.futures import ThreadPoolExecutor
import logging
import os

from app.agent.intent import reference_vectors
from app.knowledge.topics import examples
from app.agent.incidents import prototypes
from app.knowledge.catalog import public_articles, catalog
from app.knowledge.hybrid import search
from app.knowledge.retrieval import retrieve


def prepare_search():
    try:
        reference_vectors()
        prototypes()
        examples()
        public = public_articles(catalog())
        if public:
            retrieve(public, next(iter(public.values()))["question"])
        search("Product specifications")
    except (ImportError, OSError, RuntimeError, ValueError):
        logging.warning("Offline model warmup unavailable. Normal review gates still apply.")


def prepare():
    if os.getenv("MANUAL_REASONER") != "local":
        return prepare_search()
    import httpx
    from app.llm.local import server

    # The local selector and public retrieval indexes share no conversation state.
    with ThreadPoolExecutor(max_workers=1) as pool:
        loading = pool.submit(server.request, None)
        prepare_search()
        try:
            loading.result()
        except (OSError, httpx.HTTPError, ValueError):
            logging.warning("Local manual model unavailable. Unresolved questions stay with staff.")
