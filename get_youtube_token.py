"""Run ONCE on your own computer to get a YouTube refresh token.
Needs client_secret.json (OAuth client, type "Desktop app") in this folder."""
from google_auth_oauthlib.flow import InstalledAppFlow

from pipeline.youtube import SCOPES

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nAdd these as GitHub repository secrets:\n")
print("YT_CLIENT_ID     =", creds.client_id)
print("YT_CLIENT_SECRET =", creds.client_secret)
print("YT_REFRESH_TOKEN =", creds.refresh_token)
