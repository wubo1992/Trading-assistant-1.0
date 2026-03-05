import asyncio
import os
from datetime import datetime, timezone
import pytest
from aioresponses import aioresponses
import aiohttp
from fetchers.seeking_alpha import fetch_sa_articles
import config

@pytest.mark.asyncio
async def test_fetch_sa_articles_real_api_mocked(monkeypatch):
    """Test that fetch_sa_articles calls the two Api Dojo endpoints correctly and parses the targets."""
    
    # 1. Setup mock environment
    monkeypatch.setattr(config, "SA_API_KEY", "real-key")
    monkeypatch.setattr(config, "SA_RAPIDAPI_HOST", "seeking-alpha.p.rapidapi.com")
    
    list_url = f"https://{config.SA_RAPIDAPI_HOST}/analysis/v2/list?id=aapl&number=1&size={config.SA_MAX_ARTICLES}"
    detail_url = f"https://{config.SA_RAPIDAPI_HOST}/articles/get-details?id=12345"
    
    # Use timezone-aware current UTC time
    now_str = datetime.now(timezone.utc).isoformat()
    
    mock_list_response = {
        "data": [
            {
                "id": "12345",
                "attributes": {
                    "publishOn": now_str,
                    "title": "Apple Is Doing Great"
                }
            }
        ]
    }
    
    mock_detail_response = {
        "data": {
            "attributes": {
                "content": "<p>Apple's new product cycle is strong. We set a target price of $250 going into next year.</p>"
            }
        }
    }
    
    with aioresponses() as m:
        m.get(list_url, payload=mock_list_response)
        m.get(detail_url, payload=mock_detail_response)
        
        async with aiohttp.ClientSession() as session:
            articles = await fetch_sa_articles(session, "AAPL", lookback_days=10, dry_run=False)
            
    assert len(articles) == 1
    a = articles[0]
    assert a.ticker == "AAPL"
    assert a.title == "Apple Is Doing Great"
    assert a.url == "https://seekingalpha.com/article/12345"
    assert len(a.target_prices) == 1
    assert a.target_prices[0].price_target == 250
    assert "Apple's new product cycle" in a.summary

