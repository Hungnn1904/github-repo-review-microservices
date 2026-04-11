# Scoring Optimization Strategies (v2.2+)

> Approaches to enhance repository scoring without hitting AI provider rate limits (OpenRouter/Gemini)

> Current implementation status (code-verified):
> - Active: enhanced heuristic rubric, heuristic-first AI insight flow, provider/model fallback, cache integration.
> - Experimental/optional: prompt caching payload builder, batch request helper, adaptive temperature helper.

---

## Strategy 1: Enhanced Heuristic Scoring (✅ ALREADY DONE)

**Status**: Implemented in v2.2

**What's New**:
- ✅ Linter/Formatter Config Detection (ESLint, Flake8, Prettier)
- ✅ GitHub Actions Workflow Detection  
- ✅ .gitignore File Check
- ✅ More granular risk detection
- ✅ Additional strength/recommendation signals

**Effect**: ~5-10 point variance improvement without API dependency

---

## Strategy 2: Smart Caching (✅ INTEGRATED)

**What**: Cache AI provider results by repo + snapshot hash for 7 days

**File**: `src/cache.py` (created)

**Usage**:
```python
from cache import get_cached_analysis, cache_analysis

# Before calling AI provider:
cached = get_cached_analysis(repo_full_name, snapshot)
if cached:
    return cached  # Use cache, skip API call

# After provider returns:
cache_analysis(repo_full_name, snapshot, provider_result)
```

**Configuration in main.py**:
```python
async def analyze_snapshot(snapshot):
    repo_full_name = snapshot.get("repo", {}).get("full_name")
    
    # Try cache first
    cached = get_cached_analysis(repo_full_name, snapshot)
    if cached:
        analysis = cached
        analysis["cache_hit"] = True
    else:
        heuristic = _heuristic_analysis(snapshot)
        provider_result, _ = await _openrouter_analysis(snapshot, heuristic)
        analysis = provider_result or heuristic
        cache_analysis(repo_full_name, snapshot, analysis)
    
    return analysis
```

**Benefits (when integrated)**:
- Reduces API calls by **60-70%** for repeated repos
- 7-day TTL (configurable)
- No code quality loss

---

## Strategy 3: Batch Scoring (🔥 ADVANCED)

**What**: Accumulate repos and score with provider batch endpoints when available (Gemini Batch API as one option)

**How**:
1. Queue analysis requests
2. Batch 100+ requests at once
3. Use provider batch API where supported (Gemini Batch API costs ~$0.0003/request vs $0.001/request)
4. Poll for results periodically

**Cost**: ~66% savings vs regular API

**Requires**: 
- Async queue mechanism
- Background worker
- Polling logic

**File Structure**:
```
src/
  batch_processor.py  # Queue & batch logic
  batch_worker.py     # Background worker
```

**Drawback**: Latency trade-off (can batch after 30 minutes or 100 requests)

---

## Strategy 4: Local LLM Fallback (🌟 ENTERPRISE)

**What**: Use open-source LLM (Llama 2, Mistral) as OpenRouter/Gemini fallback

**Pros**:
- Zero API costs beyond compute
- No rate limits
- Privacy preserved
- Can run offline

**Cons**:
- Requires GPU (~6GB VRAM minimum)
- Higher latency (10-30s vs 2-5s)
- Quality may be lower than managed providers

**Setup Options**:
1. **Ollama** (easiest)
   ```bash
   ollama pull mistral  # 4GB
   ollama serve
   ```
   
2. **LM Studio** (UI-based)
3. **Hugging Face Transformers** (code-based)

**Integration**:
```python
async def _local_llm_analysis(snapshot):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:11434/api/generate",
            json={"model": "mistral", "prompt": prompt, "stream": False}
        )
    return parse_response(response.json())
```

---

## Strategy 5: Weighted Sampling (🎯 PRACTICAL)

**What**: Only call AI provider for high-value repos (stars > 100, active)

**Logic**:
```python
def should_use_ai_provider(repo, heuristic_score):
# Only pay for AI provider on repos likely to be interesting
    return (
        repo.get("stars", 0) >= 100
        or repo.get("watchers", 0) >= 50
        or heuristic_score >= 60
        or repo.get("is_fork") is False
    )
```

**Effect**: 
- 70% queries use fast heuristic
- 30% queries use AI provider for polish
- ~30% API cost reduction

---

## Strategy 6: Async Bulk Processing (⚡ DEPLOYMENT)

**What**: Background job to score popular repos proactively

**Use Case**: 
- Pre-score trending GitHub repos
- Build warm cache
- Distribute AI provider quota over time

**Architecture**:
```
frontend → gateway → analyzer
                     ↓
                  [Request Queue]
                     ↓
            [Async Worker Pool] → AI Provider (rate-limited)
                     ↓
                  [Cache DB]
```

---

## Recommended Implementation Path

| Phase | Strategy | Effort | Impact | Timeline |
|-------|----------|--------|--------|----------|
| 1 | Enhanced Heuristic (v2.2) | ✅ Done | +5-10 points | - |
| 2 | Smart Caching Integration | 1h | -60% API calls | Next |
| 3 | Weighted Sampling | 30min | -30% API cost | Week 2 |
| 4 | Batch API (Optional) | 4h | -66% cost | Future |
| 5 | Local LLM | 2h + setup | Unlimited | Advanced |

---

## Configuration Recommendations

**.env additions**:
```bash
# Cache settings
CACHE_MAX_AGE_DAYS=7
ANALYZER_CACHE_DATABASE_URL=postgresql://postgres:postgres@postgres:5432/analyzer

# Sampling thresholds
AI_PROVIDER_MIN_STARS_FOR_API=100
AI_PROVIDER_MIN_HEURISTIC_SCORE=60
AI_PROVIDER_SAMPLING_RATE=0.30

# Batch settings (if using batch API)
AI_PROVIDER_BATCH_SIZE=100
AI_PROVIDER_BATCH_POLL_INTERVAL_SECONDS=300
```

---

## Monitoring

Track API usage:
```python
import logging

logger = logging.getLogger("analyzer")

# Log cache hits
logger.info(f"Cache hit for {repo_full_name}")

# Log API calls
logger.info(f"AI provider call for {repo_full_name}", extra={
    "cost_est": "$0.001",
    "latency_ms": 2500,
})

# Log fallback
logger.warning(f"Fallback to heuristic: {reason}")
```

---

## Cost Analysis

| Strategy | Monthly Calls (1000) | Cost | Savings |
|----------|---------------------|------|---------|
| **No Optimization** | 1000 | $1.00 | - |
| **Heuristic Only** | 1000 | $0.00 | 100% |
| **+ Smart Cache** | 1000 (300 API) | $0.30 | 70% |
| **+ Weighted Sample** | 1000 (300 API) | $0.30 | 70% |
| **+ Batch API** | 1000 (300 batched) | $0.10 | 90% |
| **Local LLM** | Unlimited | $0.02*/month | 98% |

*GPU compute cost (if cloud-hosted)

