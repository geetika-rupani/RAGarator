"""RAGarator V2: full RAG pipeline evaluation.

Boundary rule: V2 may import V1 modules (app.services.*), V1 never imports V2.
Everything V2 exposes over HTTP lives under /api/v2.
"""

V2_VERSION = "2.0.0-dev"
