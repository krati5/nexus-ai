# Understanding `app/services/embedding_service.py`

[`app/services/embedding_service.py`](../../app/services/embedding_service.py) turns input strings into embedding vectors. It checks the embedding cache first and sends only uncached strings to the OpenAI embeddings API.

## Shared OpenAI client

The module creates one `OpenAI` client using `settings.openai_api_key` when it is imported. `embed_texts()` reuses this client for API requests.

## `embed_texts(texts, model=None)`

The function accepts a list of strings and an optional model name. It returns a list of vectors, where each vector is a list of floating-point numbers.

### Processing steps

1. If `texts` is empty, return an empty list without checking the cache or calling OpenAI.
2. If `model` is not provided, use `settings.embedding_model`.
3. Allocate a result slot for each input so that original ordering can be preserved.
4. Look up every string with `query_cache.get_embedding(text)`.
5. Put cache hits directly into their result slots. Collect cache misses and their original indices.
6. If there are misses, send them together in one embeddings API request.
7. Put each returned vector into the slot for the corresponding missed input, then save it with `query_cache.set_embedding()`.
8. Return the non-empty result slots in input order.

If every input is already cached, no embeddings API request is made. If any inputs are uncached, one batch request is made for those misses rather than one request per string.

## Cache dependency

This module uses `query_cache` from `app.services.query_cache_service`; it relies on that object to provide `get_embedding()` and `set_embedding()`. This module does not implement cache storage or expiration itself.

## Example

```python
vectors = embed_texts(["first sentence", "second sentence"])
```

`vectors[0]` corresponds to `"first sentence"` and `vectors[1]` to `"second sentence"` when the cache and API return a vector for each input.

## Errors and response handling

The function does not catch cache or OpenAI API exceptions, retry failed requests, or validate vector dimensions. Such errors propagate to the caller. It also removes unfilled `None` result slots before returning, so callers should expect one vector per input when the cache and API provide a vector for every requested text.
