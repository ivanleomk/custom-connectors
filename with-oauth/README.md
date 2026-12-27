# Custom Connector (With Google OAuth)

Production-ready FastMCP + FastAPI connector on Google Cloud Run secured with Google OAuth, an email allowlist, and persistent GCS OAuth storage.

## 1. Google OAuth Setup

1. In **Google Cloud Console → Google Auth Platform (OAuth consent screen)**:
   - Choose **External** (or **Internal** for Workspace).
   - Add your Gmail under **Audience → Test users** while in Testing mode.
   - Include scopes `openid` and `userinfo.email`.
2. In **Credentials → Create Credentials → OAuth client ID (Web application)**:
   - Add **Authorized redirect URI**:
     ```text
     https://<YOUR_CLOUD_RUN_URL>/mcp/auth/callback
     ```
   - Copy the **Client ID** and **Client Secret**.

## 2. Deploy to Cloud Run

1. Grant your Cloud Run service account **Storage Object Admin** on `<YOUR_GCS_BUCKET>`.
2. Generate a signing secret once:
   ```bash
   openssl rand -hex 32
   ```
3. Deploy:
   ```bash
   GCP_PROJECT_ID=your-project \
   BASE_URL=https://my-connector-oauth-xxxx.us-west1.run.app \
   GOOGLE_CLIENT_ID=... \
   GOOGLE_CLIENT_SECRET=... \
   SESSION_SECRET=... \
   GCS_BUCKET=your-bucket \
   ALLOWED_EMAILS=you@gmail.com \
   ./deploy.sh
   ```

## 3. Connect to Gemini Agent

1. Open **Gemini Agent → Connectors / Integrations → Add Custom Connector**.
2. Enter `https://<YOUR_CLOUD_RUN_URL>/mcp/`.
3. Complete the Google sign-in prompt with an email in `ALLOWED_EMAILS`.
