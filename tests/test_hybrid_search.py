import asyncio
import sys
import os

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

from core.browser.hybrid_search import (
    hybrid_search_engine,
    is_content_safe,
    SearchCache,
    BrowserRouter
)

async def test_router():
    print("=== 1. Testing BrowserRouter Classification ===")
    router = BrowserRouter()

    q1 = "Permendagri 41 tahun 2012 tentang pedoman penataan dan pemberdayaan PKL"
    res1 = router.classify_task(q1)
    print(f"Query 1: '{q1[:40]}...' -> Engine: {res1['engine']}, Intent: {res1['intent']}")
    assert res1['engine'] == "jdih_direct", f"Expected jdih_direct, got {res1['engine']}"

    q2 = "Login ke portal SP4N-LAPOR dan unduh tiket pengaduan"
    res2 = router.classify_task(q2)
    print(f"Query 2: '{q2[:40]}...' -> Engine: {res2['engine']}, Intent: {res2['intent']}")
    assert res2['engine'] == "browser_use", f"Expected browser_use, got {res2['engine']}"

    q3 = "Berita terkini cuaca Jakarta hari ini"
    res3 = router.classify_task(q3)
    print(f"Query 3: '{q3[:40]}...' -> Engine: {res3['engine']}, Intent: {res3['intent']}")
    assert res3['engine'] == "playwright", f"Expected playwright, got {res3['engine']}"
    print("✅ BrowserRouter Test PASSED!\n")

def test_safety_filter():
    print("=== 2. Testing Content Safety Guard ===")
    safe_url = "https://jdih.kemendagri.go.id/peraturan/permendagri-41-2012"
    unsafe_url = "https://www.kaskus.co.id/thread/bokep-jepang-random-spam"

    assert is_content_safe(safe_url, "Permendagri 41 Tahun 2012", "Peraturan Mendagri"), "Safe URL misclassified"
    assert not is_content_safe(unsafe_url, "Spam Title", "Spam content"), "Unsafe URL was not caught"
    print("✅ Content Safety Guard Test PASSED!\n")

async def test_cache():
    print("=== 3. Testing SearchCache (Dual Layer) ===")
    cache = SearchCache(ttl_seconds=60)
    test_query = "Uji coba query caching 2026"
    test_data = {"success": True, "results": [{"title": "Cached Result"}]}

    await cache.set(test_query, test_data, user_id="user_123")
    retrieved = await cache.get(test_query, user_id="user_123")
    assert retrieved is not None, "Cache retrieval failed"
    assert retrieved.get("results")[0]["title"] == "Cached Result", "Cached data mismatch"
    print("✅ SearchCache Test PASSED!\n")

async def main():
    await test_router()
    test_safety_filter()
    await test_cache()
    print("🎉 ALL TESTS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    asyncio.run(main())
