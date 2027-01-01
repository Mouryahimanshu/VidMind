# Save API keys with Google sign-in

[VidMind](https://vidmind-ai.streamlit.app/) · [Project overview](README.md) · [Streamlit authentication](https://docs.streamlit.io/develop/tutorials/authentication/google) · [Drive app data](https://developers.google.com/workspace/drive/api/guides/appdata)

**For the app owner.** Configure this once per deployment to offer **Save to Google account**. Without these settings, visitors can use a temporary key or study without one. A Streamlit Cloud viewer login alone does not grant VidMind access to Google Drive.

## 1. Create a Google web client

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project for VidMind. Enable the [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) in that project.
2. Open [Google Auth Platform](https://console.cloud.google.com/auth/overview). Under **Branding**, configure the app name and support contact. For a personal Gmail account, choose **External** under **Audience**. While testing, add your own Google email under **Test users**. Only allow users you intend to invite.
3. In **Data Access**, configure `openid`, `email` and `https://www.googleapis.com/auth/drive.appdata`. These let VidMind verify the account, show its email and store app-specific files. No Gmail inbox access is requested.
4. Under **Clients**, create an OAuth client of type **Web application**. For this deployment, add exactly the following **Authorized redirect URI**.

```text
https://vidmind-ai.streamlit.app/oauth2callback
```

For a fork, substitute your deployed hostname. For local testing, add `http://localhost:8501/oauth2callback` as a second URI. Keep the client ID and secret available privately.

## 2. Set the deployment secrets

Generate two independent random values on your own computer. Run this command once in PowerShell. On macOS or Linux use `python3` in place of `py -3.12`.

```powershell
py -3.12 -c "import secrets; print(secrets.token_hex(32)); print(secrets.token_hex(32))"
```

In [Streamlit Community Cloud](https://share.streamlit.io/), open **VidMind → Settings → Secrets**. Keep existing top-level settings such as `SUPADATA_API_KEY` above the sections below. Replace all placeholders. If a section exists, edit that section in place.

```toml
[auth]
redirect_uri = "https://vidmind-ai.streamlit.app/oauth2callback"
cookie_secret = "<first random value>"
client_id = "<your Google web client ID>"
client_secret = "<your Google web client secret>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
expose_tokens = ["access"]
client_kwargs = {scope = "openid email https://www.googleapis.com/auth/drive.appdata", prompt = "select_account"}

[vidmind]
encryption_key = "<second random value>"
```

Save and restart the app. For a local test, use the ignored `.streamlit/secrets.toml` file with the localhost redirect URI instead. Start the app at the same hostname and port.

> [!IMPORTANT]
> Keep both random values and the OAuth client secret private. Back up `encryption_key` in a password manager. Losing or replacing it makes existing saved keys unreadable. Never put credentials in GitHub, screenshots, logs or a support message.

## 3. Verify persistence

1. Open the app and select **Sign in with Google** before loading a lecture. Allow access to the app data. Signing in starts a new Streamlit session.
2. Check the displayed email. Choose **Groq** or another provider, enter a key in the masked field and click **Save to Google account**. For a storage-only test, use a disposable dummy string and leave AI off.
3. Refresh the page. Sign in again if prompted and select the same provider. The sidebar should confirm it is using the saved key. The password field stays empty. **Test connection** is optional and sends a request to the provider, so use it only with a real key.
4. Sign out and check that guests cannot see the saved status. If testing another Google account, add it as a test user first. Return to the original account and use **Manage saved key → Forget saved key** to delete the test entry. Refresh to verify removal.

Use **Update Google account key** to replace a saved key. **Use for this session** temporarily overrides it. **Clear session key** restores the saved one. Deleting a stored key leaves the provider credential active. Revoke it at the provider if needed.

## What VidMind stores

- Each provider gets a separate encrypted file in the signed-in user's private Drive app-data area. The app uses AES-256-GCM with a fresh nonce and binds each record to Google's verified account identifier and the provider.
- The Streamlit server decrypts keys to make requests. Only use a deployment whose operator you trust. A session can cache a loaded key for up to 60 seconds. Sign out of other tabs on a shared computer.
- This feature saves provider keys only. It does not sync lectures, notes, progress or chat history. When account storage is configured, shared server-side AI provider keys are disabled as a fallback.
- Google sign-in may expire. Sign out and sign in again to regain access. Before inviting a public audience, review Google's audience, branding, verification and publishing requirements for your project.

## If the save option is missing

| What you see | What to check |
| --- | --- |
| Only **Use for this session** | Verify the updated `app.py`, `account_keys.py` and `requirements.txt` are deployed together. Check the two secrets sections, restart and sign in inside VidMind. |
| `redirect_uri_mismatch` | Match the scheme, hostname, port and `/oauth2callback` exactly in Google and Streamlit. Avoid a trailing slash. |
| Google blocks sign-in | Check the project's audience, test users and any organization restrictions. |
| Drive access denied | Enable Drive API in the OAuth project's console, confirm the app-data scope and grant access on the next sign-in. |
| Saved key cannot be decrypted | Restore the original encryption key. If it is lost, delete the unreadable entry through **Manage saved key** and save a fresh credential. |
