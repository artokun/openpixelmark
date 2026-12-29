# BP1 reader service

This optional Python Worker provides the same portable still-image reader as the local codec. It accepts one image and returns a BP1 record or an inconclusive result. Its default configuration has no public URL. A separate gateway can route requests to it using a Cloudflare service binding. You can implement the same request and response with another service.

## Run a local reader

With Node.js, Wrangler and uv available, run the following inside the reader directory.

```sh
sh stage.sh
uvx --from workers-py pywrangler dev --port 8852
```

Staging copies only the local Python codec from this checkout. No ComfyUI clone, private submodule, native binary, account token or sign-in provider is needed for decoding. The worker uses NumPy. Run staging again when changing codec code. Generated copies stay out of Git.

From another terminal, send a local PNG.

```sh
curl --fail-with-body -H 'Content-Type: image/png' --data-binary @marked.png http://127.0.0.1:8852/verify
```

Deploying is optional. Choose a Worker name in `wrangler.jsonc`, check the account and run `uvx --from workers-py pywrangler deploy`. Bind a caller to that service. Keep the reader private and set access controls and limits on the gateway.

## Request and response

Send `POST /verify` with the raw image bytes in the body. The caller supplies only `Content-Type` as image/png, image/jpeg or image/webp. Do not forward user authorization, cookies or network identifiers. Require a single still image, up to 12 MiB and 8,000,000 pixels, with at least 320 pixels on each side. The caller must cap incoming streams before buffering them.

A successful response is HTTP 200 with JSON and no caching. The following is an illustrative response.

```json
{
  "record": {
    "uid": "95bd8a2c-865e-471d-b383-c9fd488f82bb",
    "provider": "Example",
    "system": "Studio",
    "version": "1",
    "model_id": "example/model",
    "action": "created",
    "timestamp": "2026-12-29T12:00:00Z",
    "assistive": false
  },
  "method": "direct_or_crop"
}
```

The record follows [payload.validate](../bp1/payload.py). Treat all labels as untrusted data. The method is a diagnostic string. An inconclusive read returns `{"record":null,"method":null}`. Do not infer source or authenticity from either outcome. Reject malformed or unsupported input with a 4xx status. Use a 5xx status for service failures. A failed request must never become an inconclusive or a positive result.

For a substitute reader, run the same marked and unmarked fixtures through both services, compare every returned field and check rejection paths. Keep private implementations independent and review the license of any shared code before distributing a product.
