from fastapi import APIRouter

from ..family_memory import search

router = APIRouter()


@router.get("/api/family/memory")
def memory_search(query: str):
    return search(query)
