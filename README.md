# Custom Connectors for Gemini Agent

A simple, forkable reference repo showing what a **Custom Connector** is, how to deploy one to **Google Cloud Run**, and how to connect it to **Gemini Agent**.

Both folders wrap the public [PokéAPI](https://pokeapi.co/) with the **exact same 2 tools** (`get_pokemon` and `list_pokemon_by_type`) so you can deploy immediately without any API keys, point Gemini Agent at it, and compare the two setups side by side:

| Folder | Auth | Purpose |
| :--- | :--- | :--- |
| [`no-oauth/`](./no-oauth) | None | Bare-minimum connector (~45 lines) to understand the core pieces |
| [`with-oauth/`](./with-oauth) | Google OAuth + Email Allowlist | The exact same connector, locked down for personal/private data |

---

## What Is a Custom Connector?

A **Custom Connector** is a small web service that speaks **MCP (Model Context Protocol)** over HTTP.

It lets Gemini Agent call your own Python functions—whether that's querying a public API like PokéAPI, reading a private database, or wrapping Google Drive or a personal CRM:

```text
Gemini Agent  ──(HTTPS /mcp/)──▶  FastAPI + FastMCP on Cloud Run  ──▶  PokéAPI (or your data/API)
```

### Quick tl;dr of the terms

- **MCP (Model Context Protocol):** The standard protocol AI agents use to discover and call external tools over HTTP.
- **FastMCP:** A Python library that turns `@mcp.tool()` functions into an MCP server and handles Google OAuth.
- **Cloud Run:** Google Cloud's serverless container host. It scales to zero when idle and wipes local memory/disk on restarts.
- **GCS (Google Cloud Storage) bucket:** Persistent cloud file storage. Not needed for `no-oauth` (there's no login state to remember), but needed for `with-oauth` (and useful for any files/data you want to persist across restarts).
- **OAuth (Client ID & Secret):** The "Sign in with Google" flow that lets Gemini Agent prove which Google account is calling your connector.
- **OAuth discovery (`/.well-known/oauth-protected-resource`):** A small JSON route at the root of your domain that tells Gemini Agent where to start the sign-in flow.

---

## Part 1: Starting Without OAuth ([`no-oauth/`](./no-oauth))

The simplest connector is a single file: [`no-oauth/src/no_oauth_connector/server.py`](./no-oauth/src/no_oauth_connector/server.py).

1. Define tools with `@mcp.tool()` (`get_pokemon`, `list_pokemon_by_type`).
2. Mount FastMCP onto FastAPI at `/mcp` with **`stateless_http=True`**:
   ```python
   mcp_app = mcp.http_app(path="/", stateless_http=True)
   app = FastAPI(lifespan=mcp_app.lifespan)
   app.mount("/mcp", mcp_app)
   ```
   **Why `stateless_http=True`?** Cloud Run scales containers to zero and can spin up multiple instances. Without stateless HTTP, MCP clients hit random session errors whenever a request lands on a fresh container.
3. Deploy to Cloud Run with **`--allow-unauthenticated`**:
   ```bash
   cd no-oauth
   GCP_PROJECT_ID=your-project ./deploy.sh
   ```
   **Why `--allow-unauthenticated`?** Cloud Run's IAM gate sits in front of your app. If it's locked down at the IAM layer, Gemini Agent gets a `403` before it can reach `/mcp/` (or even start an OAuth handshake in Part 2).
4. **Connect to Gemini Agent:**
   - Open **Connectors** in Gemini and click **`+ Custom`** in the top right.

![Gemini Connectors tab with + Custom button](./assets/connectors-tab.png)

   - Paste `https://<YOUR_CLOUD_RUN_URL>/mcp/` into **Connect to an MCP server** and click **Next**.

![Connect to an MCP server modal](./assets/connect-mcp-modal.png)

   - Once connected, both tools appear under your connector's settings and can be called in chat:

![Pokemon Connector synced in Gemini Connectors settings](./assets/connector-settings.png)

![Gemini calling get_pokemon and list_pokemon_by_type live](./assets/gemini-live-test.jpg)

> **Security note:** Because Cloud Run is publicly reachable, anyone with the URL can call a `no-oauth` connector. Use Part 2 for anything personal or private.

---

## Part 2: Adding Google OAuth ([`with-oauth/`](./with-oauth))

[`with-oauth/src/oauth_connector/server.py`](./with-oauth/src/oauth_connector/server.py) keeps the exact same `get_pokemon` and `list_pokemon_by_type` tools and adds four things so authentication works reliably on Cloud Run:

### 1. Google OAuth + `/mcp/auth/callback`
Follow Google's [Configure OAuth consent](https://developers.google.com/workspace/guides/configure-oauth-consent) and [Create OAuth client ID](https://developers.google.com/workspace/guides/create-credentials#oauth-client-id) guides to create a **Web application** OAuth client, with two connector-specific details:
- Under **Audience → Test users**, add your Gmail address (required while the app is in Testing mode), and include `openid` and `userinfo.email` under scopes.
- Under **Authorized redirect URIs**, add:
  ```text
  https://<YOUR_CLOUD_RUN_URL>/mcp/auth/callback
  ```
  **Why `/mcp/auth/callback`?** Because FastMCP is mounted under `/mcp` on FastAPI (`base_url=f"{BASE_URL}/mcp"`). Omitting `/mcp` causes a `redirect_uri_mismatch` error from Google.

![Google Auth Platform OAuth Web client configuration](./assets/google-oauth-client.png)

### 2. App-Layer Auth (`EmailAllowlistMiddleware`)
Since Cloud Run itself is deployed with `--allow-unauthenticated`, auth happens inside the app: `GoogleProvider` verifies the OAuth token, and `EmailAllowlistMiddleware` checks `get_access_token().claims["email"]` on every request so only emails in `ALLOWED_EMAILS` can call your tools.

> **Tip (Calling Google APIs vs. Your Own Backend):**
> - If you're protecting **your own backend/database**, `openid` + `userinfo.email` is all you need.
> - If your tools also **call Google APIs** (like Google Drive), add the Google API scope to `SCOPES` and pass `get_access_token().token` as your `Authorization: Bearer ...` header.

### 3. Attach a GCS Bucket for Persistent Storage
Cloud Run containers wipe their memory and local disk whenever they restart or redeploy. A good pattern for any Cloud Run connector is to attach a private **GCS bucket** so you have a place to store app data, random files, and OAuth state across restarts.

For Google OAuth, FastMCP needs to remember that Gemini Agent has already logged in, plus a fixed `SESSION_SECRET` (`openssl rand -hex 32`) to verify tokens. Pointing `client_storage` at your GCS bucket ([`oauth_store.py`](./with-oauth/src/oauth_connector/oauth_store.py)) and setting `jwt_signing_key=SESSION_SECRET` keeps your connection working across cold starts and redeploys.

Create a private bucket once and grant your Cloud Run service account **Storage Object Admin** on `GCS_BUCKET`:

```bash
gcloud storage buckets create gs://<YOUR_GCS_BUCKET> \
  --project="<YOUR_PROJECT_ID>" \
  --location="us-west1" \
  --uniform-bucket-level-access

PROJECT_NUMBER=$(gcloud projects describe "<YOUR_PROJECT_ID>" --format="value(projectNumber)")
gcloud storage buckets add-iam-policy-binding gs://<YOUR_GCS_BUCKET> \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role="roles/storage.objectAdmin"
```

### 4. Root Login Discovery (`/.well-known/oauth-protected-resource`)
When you connect Gemini Agent to `https://<YOUR_CLOUD_RUN_URL>/mcp/`, it checks `/.well-known/oauth-protected-resource` at the root of your domain to find the login URL. Since FastMCP is mounted under `/mcp`, we add that small route on the root FastAPI app so Gemini Agent finds `/mcp` instead of getting a `404`.

### Deploy & Connect

```bash
cd with-oauth
GCP_PROJECT_ID=your-project \
BASE_URL=https://<YOUR_CLOUD_RUN_URL> \
GOOGLE_CLIENT_ID=... \
GOOGLE_CLIENT_SECRET=... \
SESSION_SECRET=$(openssl rand -hex 32) \
GCS_BUCKET=your-bucket \
ALLOWED_EMAILS=you@gmail.com \
./deploy.sh
```

Then in Gemini, open **Connectors → `+ Custom`**, paste `https://<YOUR_CLOUD_RUN_URL>/mcp/` into **Connect to an MCP server**, and click **Next**. Gemini automatically detects OAuth via `/.well-known/oauth-protected-resource` and walks you through the sign-in flow:

1. Accept the custom connector prompt and click **Connect**:

![Gemini Connect this MCP server consent modal](./assets/oauth-1-connect-modal.png)

2. Approve FastMCP's **Application Access Request** (**Allow Access**):

![FastMCP Application Access Request screen](./assets/oauth-2-fastmcp-consent.png)

3. Sign in with an account listed in `ALLOWED_EMAILS`:

![Google Choose an account screen](./assets/oauth-3-google-signin.png)

![Google Sign in confirmation screen](./assets/oauth-4-google-confirm.png)

4. Once connected, your custom connectors appear at the bottom of the **Connectors** page under **Custom apps**, and Gemini will ask permission before running your first tool call (**Allow once** or **Always allow**):

![Custom apps section at the bottom of the Gemini Connectors page](./assets/custom-apps-list.png)

![Gemini OAuth tool call permission prompt](./assets/oauth-5-gemini-allow-tool.png)

#### Checking the registered OAuth `client_id`
To see the `client_id` Gemini registered with your connector (useful for debugging):

```bash
# From Cloud Run logs:
gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="pokemon-oauth" AND httpRequest.requestUrl:"authorize"' \
  --project="<YOUR_PROJECT_ID>" --limit=5 --format="value(httpRequest.requestUrl)"

# Or inspect persisted registrations in GCS (when GCS_BUCKET is set):
gcloud storage ls -r "gs://<YOUR_GCS_BUCKET>/pokemon-oauth/**"
```
