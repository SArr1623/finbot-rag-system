from qdrant_client.models import Filter, FieldCondition, MatchAny

def get_rbac_filter(allowed_collections: list[str]) -> Filter:
    """
    Build a Qdrant metadata filter so restricted chunks are NEVER returned.
    Ensures that the 'collection' field of the point is in the user's allowed list.
    """
    return Filter(
        must=[
            FieldCondition(
                key="collection",
                match=MatchAny(any=allowed_collections),
            )
        ]
    )
