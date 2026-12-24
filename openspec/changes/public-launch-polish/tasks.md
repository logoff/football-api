## 1. HTTP caching

- [ ] 1.1 Middleware: ETag and `Cache-Control` on `/v1` GET `200`s, `304` on a matching `If-None-Match`
- [ ] 1.2 `HEAD` answered as `GET` without the body
- [ ] 1.3 Tests: tag, 304, weak and `*`, errors untouched, HEAD of API, site and unknown paths

## 2. Site and docs

- [ ] 2.1 `robots.txt`, `favicon.svg`, Open Graph and Twitter tags on every page
- [ ] 2.2 "Limits and caching" on `api.html`; README Security posture
- [ ] 2.3 Site tests: robots, favicon linked, tags match title and description, no absolute deployment address
